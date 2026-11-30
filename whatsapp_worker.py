"""
Worker em background do WhatsApp MCP (`asyncio` task iniciada no lifespan do proxy).

Executa continuamente:
1. Mensagens agendadas (`scheduled_messages`) cujo `send_at <= now`:
   - Envia via `EvolutionWhatsAppClient` (texto, mídia ou enquete).
   - Se tiver `recurrence` (daily/weekly/monthly/yearly), agenda automaticamente a próxima ocorrência.
2. Campanhas cadenciadas (`campaigns`):
   - Envia uma entrega pendente por vez respeitando intervalo aleatório (`min_delay_sec`..`max_delay_sec`)
     para proteger o número contra bloqueios.
   - Dispara eventos de webhook (`message.delivered`, `message.failed`, `campaign.completed`).
"""

import time
import random
import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from dateutil.relativedelta import relativedelta

from whatsapp_client import EvolutionWhatsAppClient
from whatsapp_database import WhatsAppDatabase
from whatsapp_webhook import dispatch_webhook_event

logger = logging.getLogger("mcp-proxy.whatsapp_worker")


def extract_wa_key(resp: Any) -> Optional[str]:
    if isinstance(resp, dict):
        key = resp.get("key")
        if isinstance(key, dict) and key.get("id"):
            return str(key["id"])
        if resp.get("id"):
            return str(resp["id"])
    return None


def compute_next_recurrence_ts(current_ts: int, recurrence: Dict[str, Any]) -> Optional[int]:
    """Calcula o próximo timestamp UTC para uma recorrência, ou None se encerrada."""
    freq = (recurrence.get("frequency") or "").lower()
    interval = max(1, int(recurrence.get("interval") or 1))
    ends_after = recurrence.get("ends_after")
    count_done = int(recurrence.get("_count_done") or 0) + 1
    if ends_after is not None and count_done >= int(ends_after):
        return None

    dt = datetime.fromtimestamp(current_ts, tz=timezone.utc)
    if freq == "daily":
        nxt = dt + relativedelta(days=interval)
    elif freq == "weekly":
        nxt = dt + relativedelta(weeks=interval)
    elif freq == "monthly":
        nxt = dt + relativedelta(months=interval)
    elif freq == "yearly":
        nxt = dt + relativedelta(years=interval)
    else:
        return None

    ends_on = recurrence.get("ends_on")
    if ends_on:
        try:
            end_dt = datetime.fromisoformat(str(ends_on).replace("Z", "+00:00"))
            if end_dt.tzinfo is None:
                end_dt = end_dt.replace(tzinfo=timezone.utc)
            if nxt > end_dt:
                return None
        except Exception:
            pass

    return int(nxt.timestamp())


async def send_content_via_client(
    client: EvolutionWhatsAppClient,
    tenant_id: str,
    recipient: str,
    content_type: str,
    payload: Dict[str, Any],
) -> Any:
    if content_type == "text":
        return await client.send_text(tenant_id, recipient, payload["text"])
    if content_type == "media":
        media_val = payload.get("media_url") or payload.get("media_base64") or ""
        return await client.send_media(
            tenant_id,
            recipient,
            media=media_val,
            mediatype=payload.get("media_kind") or "image",
            mimetype=payload.get("media_mime_type"),
            caption=payload.get("media_caption"),
            filename=payload.get("media_filename"),
        )
    if content_type == "poll":
        return await client.send_poll(
            tenant_id,
            recipient,
            question=payload["question"],
            options=payload["options"],
            selectable_count=len(payload["options"]) if payload.get("allow_multiple") else 1,
        )
    raise ValueError(f"content_type não suportado: '{content_type}'")


class WhatsAppWorker:
    def __init__(self, wa_db: WhatsAppDatabase, client: EvolutionWhatsAppClient):
        self.wa_db = wa_db
        self.client = client
        self._task: Optional[asyncio.Task] = None
        self._next_campaign_at: Dict[str, float] = {}

    def start(self) -> asyncio.Task:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._loop())
        return self._task

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except BaseException:
                pass
            self._task = None

    async def _loop(self) -> None:
        logger.info("⏱️ Worker de agendamentos e campanhas WhatsApp iniciado.")
        while True:
            try:
                await self._process_scheduled_messages()
                await self._process_campaigns()
            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.error(f"[WhatsApp Worker] Erro no ciclo: {e}")
            await asyncio.sleep(2.0)

    async def _process_scheduled_messages(self) -> None:
        now_ts = int(time.time())
        due = self.wa_db.claim_due_scheduled_messages(now_ts, limit=10)
        for msg in due:
            tenant_id = msg["tenant_id"]
            try:
                resp = await send_content_via_client(
                    self.client, tenant_id, msg["to"], msg["content_type"], msg["payload"]
                )
                wa_key = extract_wa_key(resp)
                self.wa_db.mark_scheduled_result(msg["id"], "sent", wa_message_key=wa_key)
                if wa_key:
                    self.wa_db.upsert_ack(tenant_id, wa_key, "sent", chat_id=msg["to"])
                asyncio.create_task(
                    dispatch_webhook_event(
                        self.wa_db, tenant_id, "message.delivered",
                        {"id": msg["id"], "to": msg["to"], "wa_message_key": wa_key},
                        chat_id=msg["to"],
                    )
                )
                # Agenda próxima ocorrência se for recorrente
                rec = msg.get("recurrence")
                if isinstance(rec, dict) and rec.get("frequency"):
                    nxt_ts = compute_next_recurrence_ts(msg["send_at"], rec)
                    if nxt_ts:
                        nxt_rec = dict(rec)
                        nxt_rec["_count_done"] = int(rec.get("_count_done") or 0) + 1
                        self.wa_db.create_scheduled_message(
                            tenant_id=tenant_id,
                            recipient=msg["to"],
                            content_type=msg["content_type"],
                            payload=msg["payload"],
                            send_at_ts=nxt_ts,
                            recipient_name=msg.get("recipient_name"),
                            recurrence=nxt_rec,
                        )
            except Exception as e:
                logger.error(f"[WhatsApp Worker] Falha ao enviar agendada {msg['id']} ({tenant_id}): {e}")
                self.wa_db.mark_scheduled_result(msg["id"], "failed", error_message=str(e)[:500])
                asyncio.create_task(
                    dispatch_webhook_event(
                        self.wa_db, tenant_id, "message.failed",
                        {"id": msg["id"], "to": msg["to"], "error": str(e)},
                        chat_id=msg["to"],
                    )
                )

    async def _process_campaigns(self) -> None:
        now_ts = int(time.time())
        nxt = self.wa_db.fetch_next_campaign_delivery(now_ts)
        if not nxt:
            return
        camp, delivery = nxt
        cid = camp["id"]
        now_mono = time.monotonic()
        if self._next_campaign_at.get(cid, 0.0) > now_mono:
            return

        tenant_id = camp["tenant_id"]
        try:
            if camp.get("media_url"):
                resp = await self.client.send_media(
                    tenant_id,
                    delivery["recipient"],
                    media=camp["media_url"],
                    mediatype=camp.get("media_type") or "image",
                    caption=delivery.get("rendered_text") or camp.get("media_caption"),
                )
            else:
                resp = await self.client.send_text(
                    tenant_id,
                    delivery["recipient"],
                    delivery.get("rendered_text") or camp.get("text") or "",
                )
            wa_key = extract_wa_key(resp)
            self.wa_db.mark_campaign_delivery(cid, delivery["id"], "sent", wa_message_key=wa_key)
        except Exception as e:
            logger.error(f"[WhatsApp Worker] Falha na campanha {cid} ({delivery['recipient']}): {e}")
            self.wa_db.mark_campaign_delivery(cid, delivery["id"], "failed", error_message=str(e)[:500])

        delay = random.uniform(max(3, camp.get("min_delay_sec", 5)), max(5, camp.get("max_delay_sec", 15)))
        self._next_campaign_at[cid] = time.monotonic() + delay
