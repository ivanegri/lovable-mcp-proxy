"""
Webhooks do WhatsApp MCP:
1. Ingestão de eventos da Evolution API em `POST /webhooks/whatsapp/{tenant}` (e `/webhooks/whatsapp`).
2. Atualização automática de ACKs (entrega/leitura) no SQLite.
3. Reenvio (fan-out) assinado com HMAC-SHA256 (`X-WhatsApp-Timestamp` e `X-WhatsApp-Signature`)
   para todos os webhooks cadastrados pelo tenant.
"""

import hmac
import json
import time
import hashlib
import logging
from typing import Any, Dict, Optional

import httpx
from fastapi import BackgroundTasks, Request
from fastapi.responses import JSONResponse

from whatsapp_database import WhatsAppDatabase

logger = logging.getLogger("mcp-proxy.whatsapp_webhook")


def sign_webhook_payload(secret: str, timestamp: int, raw_body: bytes) -> str:
    msg = f"{timestamp}.".encode("utf-8") + raw_body
    sig = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return f"v1={sig}"


async def dispatch_webhook_event(
    wa_db: WhatsAppDatabase,
    tenant_id: str,
    event_name: str,
    payload: Dict[str, Any],
    chat_id: Optional[str] = None,
) -> None:
    """Envia um evento para todos os webhooks ativos do tenant que escutam esse evento."""
    hooks = wa_db.list_webhooks(tenant_id, enabled_only=True, include_secret=True)
    if not hooks:
        return

    body_dict = {
        "event": event_name,
        "tenant_id": tenant_id,
        "timestamp": int(time.time()),
        "data": payload,
    }
    raw_body = json.dumps(body_dict, ensure_ascii=False).encode("utf-8")
    ts = int(time.time())

    is_status_or_channel = bool(chat_id and (chat_id.endswith("@broadcast") or chat_id.endswith("@newsletter")))

    async with httpx.AsyncClient(timeout=10.0) as http:
        for wh in hooks:
            events = wh.get("events") or []
            if events and "*" not in events and event_name not in events:
                continue
            if is_status_or_channel and not wh.get("include_status_and_channels"):
                continue
            chat_filter = wh.get("chat_ids") or []
            if chat_filter and chat_id and chat_id not in chat_filter:
                continue

            sig = sign_webhook_payload(wh["signing_secret"], ts, raw_body)
            headers = {
                "Content-Type": "application/json",
                "X-WhatsApp-Timestamp": str(ts),
                "X-WhatsApp-Signature": sig,
            }
            for k, v in (wh.get("headers") or {}).items():
                headers[str(k)] = str(v)

            try:
                await http.post(wh["url"], content=raw_body, headers=headers)
            except Exception as e:
                logger.warning(f"[WhatsApp Webhook] Falha ao entregar {event_name} para {wh['url']}: {e}")


async def send_test_webhook(wa_db: WhatsAppDatabase, tenant_id: str, webhook_id: str, event_name: str = "webhook.test") -> Dict[str, Any]:
    wh = wa_db.get_webhook(tenant_id, webhook_id, include_secret=True)
    if not wh:
        raise ValueError(f"Webhook '{webhook_id}' não encontrado.")
    ts = int(time.time())
    raw_body = json.dumps(
        {
            "event": event_name,
            "tenant_id": tenant_id,
            "timestamp": ts,
            "test": True,
            "data": {"message": "Evento de teste do WhatsApp MCP Gateway"},
        },
        ensure_ascii=False,
    ).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "X-WhatsApp-Timestamp": str(ts),
        "X-WhatsApp-Signature": sign_webhook_payload(wh["signing_secret"], ts, raw_body),
    }
    for k, v in (wh.get("headers") or {}).items():
        headers[str(k)] = str(v)

    t0 = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=10.0) as http:
            resp = await http.post(wh["url"], content=raw_body, headers=headers)
        latency_ms = int((time.monotonic() - t0) * 1000)
        return {"ok": 200 <= resp.status_code < 300, "status": resp.status_code, "latency_ms": latency_ms}
    except Exception as e:
        latency_ms = int((time.monotonic() - t0) * 1000)
        return {"ok": False, "status": 0, "latency_ms": latency_ms, "error": str(e)}


def _map_evolution_event(ev: str) -> str:
    low = (ev or "").lower().replace("_", ".")
    mapping = {
        "messages.upsert": "new_message_received_webhook",
        "messages.update": "ack_changed_webhook",
        "messages.delete": "message_deleted_revoked_webhook",
        "connection.update": "session.connected",
        "groups.upsert": "group_name_changed_webhook",
        "group.participants.update": "participant_added_by_admin_webhook",
    }
    return mapping.get(low, ev or "unknown")


def register_whatsapp_webhook_routes(app, wa_db: WhatsAppDatabase):
    """Registra rotas de recepção de webhooks vindos da Evolution API."""

    @app.post("/webhooks/whatsapp")
    @app.post("/webhooks/whatsapp/")
    @app.post("/webhooks/whatsapp/{tenant_id}")
    async def whatsapp_webhook_ingest(
        request: Request,
        background_tasks: BackgroundTasks,
        tenant_id: Optional[str] = None,
    ):
        try:
            body = await request.json()
        except Exception:
            return JSONResponse({"status": "ignored", "reason": "invalid json"}, status_code=400)

        target_tenant = (tenant_id or "default").lower()
        raw_event = str(body.get("event") or "")
        data = body.get("data") if isinstance(body.get("data"), dict) else body
        mapped_event = _map_evolution_event(raw_event)

        # Extrai chat_id e atualiza ACKs se for messages.update
        key = data.get("key") if isinstance(data, dict) and isinstance(data.get("key"), dict) else {}
        chat_id = key.get("remoteJid") or data.get("remoteJid") if isinstance(data, dict) else None
        msg_id = key.get("id")
        if raw_event.lower() in ("messages.update", "messages_update") and msg_id:
            ack_status = str(data.get("status") or data.get("update", {}).get("status") or "updated")
            wa_db.upsert_ack(target_tenant, msg_id, ack_status, chat_id=chat_id)

        if raw_event.lower() in ("connection.update", "connection_update"):
            state = str(data.get("state") or "")
            mapped_event = "session.connected" if state == "open" else "session.disconnected"

        background_tasks.add_task(dispatch_webhook_event, wa_db, target_tenant, mapped_event, data, chat_id)
        return JSONResponse({"status": "received", "tenant": target_tenant, "event": mapped_event})
