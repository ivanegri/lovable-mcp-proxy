"""
Banco SQLite dedicado para o WhatsApp MCP (`data/whatsapp.sqlite`).

Armazena, com isolamento estrito por `tenant_id`:
- Mensagens agendadas e recorrentes (`scheduled_messages`)
- Audiências e contatos com variáveis (`audiences`, `audience_contacts`)
- Campanhas cadenciadas e entregas individuais (`campaigns`, `campaign_deliveries`)
- Webhooks assinados com HMAC-SHA256 (`webhooks`)
- Confirmações de entrega/leitura recebidas via webhook (`message_acks`)
- Quadros de tarefas e tarefas ligadas a conversas (`task_boards`, `tasks`)
"""

import os
import json
import time
import uuid
import secrets
import sqlite3
import logging
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("mcp-proxy.whatsapp_db")


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class WhatsAppDatabase:
    def __init__(self, db_path: str):
        self.db_path = db_path
        os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_db(self) -> None:
        with self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS scheduled_messages (
                    id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    recipient TEXT NOT NULL,
                    recipient_name TEXT,
                    content_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    send_at INTEGER NOT NULL,
                    recurrence_json TEXT,
                    status TEXT NOT NULL DEFAULT 'pending',
                    wa_message_key TEXT,
                    error_message TEXT,
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL,
                    sent_at INTEGER
                );
                CREATE INDEX IF NOT EXISTS idx_sched_due ON scheduled_messages(status, send_at);
                CREATE INDEX IF NOT EXISTS idx_sched_tenant ON scheduled_messages(tenant_id, created_at DESC);

                CREATE TABLE IF NOT EXISTS audiences (
                    id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_aud_tenant ON audiences(tenant_id, created_at DESC);

                CREATE TABLE IF NOT EXISTS audience_contacts (
                    id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    audience_id TEXT NOT NULL,
                    recipient TEXT NOT NULL,
                    variables_json TEXT NOT NULL DEFAULT '{}',
                    created_at INTEGER NOT NULL,
                    FOREIGN KEY (audience_id) REFERENCES audiences(id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_aud_contacts ON audience_contacts(tenant_id, audience_id);

                CREATE TABLE IF NOT EXISTS campaigns (
                    id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    audience_id TEXT NOT NULL,
                    text TEXT,
                    media_url TEXT,
                    media_caption TEXT,
                    media_type TEXT DEFAULT 'image',
                    on_missing_variable TEXT NOT NULL DEFAULT 'fail',
                    send_at INTEGER NOT NULL,
                    status TEXT NOT NULL DEFAULT 'running',
                    min_delay_sec INTEGER NOT NULL DEFAULT 5,
                    max_delay_sec INTEGER NOT NULL DEFAULT 15,
                    total_count INTEGER NOT NULL DEFAULT 0,
                    sent_count INTEGER NOT NULL DEFAULT 0,
                    failed_count INTEGER NOT NULL DEFAULT 0,
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_camp_tenant ON campaigns(tenant_id, created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_camp_status ON campaigns(status, send_at);

                CREATE TABLE IF NOT EXISTS campaign_deliveries (
                    id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    campaign_id TEXT NOT NULL,
                    contact_id TEXT NOT NULL,
                    recipient TEXT NOT NULL,
                    rendered_text TEXT,
                    status TEXT NOT NULL DEFAULT 'pending',
                    wa_message_key TEXT,
                    error_message TEXT,
                    sent_at INTEGER,
                    FOREIGN KEY (campaign_id) REFERENCES campaigns(id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_camp_del ON campaign_deliveries(campaign_id, status);

                CREATE TABLE IF NOT EXISTS webhooks (
                    id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    url TEXT NOT NULL,
                    events_json TEXT NOT NULL,
                    chat_ids_json TEXT NOT NULL DEFAULT '[]',
                    headers_json TEXT NOT NULL DEFAULT '{}',
                    description TEXT DEFAULT '',
                    signing_secret TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'enabled',
                    include_status_and_channels INTEGER NOT NULL DEFAULT 0,
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_wh_tenant ON webhooks(tenant_id, status);

                CREATE TABLE IF NOT EXISTS message_acks (
                    tenant_id TEXT NOT NULL,
                    wa_message_key TEXT NOT NULL,
                    chat_id TEXT,
                    status TEXT NOT NULL,
                    updated_at INTEGER NOT NULL,
                    PRIMARY KEY (tenant_id, wa_message_key)
                );

                CREATE TABLE IF NOT EXISTS task_boards (
                    id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    columns_json TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_tb_tenant ON task_boards(tenant_id, created_at DESC);

                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    board_id TEXT NOT NULL,
                    text TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'A Fazer',
                    priority TEXT NOT NULL DEFAULT 'Média',
                    due_date TEXT,
                    cells_json TEXT NOT NULL DEFAULT '{}',
                    source_json TEXT NOT NULL DEFAULT '{}',
                    note TEXT DEFAULT '',
                    deleted INTEGER NOT NULL DEFAULT 0,
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL,
                    FOREIGN KEY (board_id) REFERENCES task_boards(id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_tasks_board ON tasks(tenant_id, board_id, deleted);
                """
            )

    # ==========================================================
    # Scheduled Messages
    # ==========================================================
    def create_scheduled_message(
        self,
        tenant_id: str,
        recipient: str,
        content_type: str,
        payload: Dict[str, Any],
        send_at_ts: int,
        recipient_name: Optional[str] = None,
        recurrence: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        now = int(time.time())
        msg_id = _new_id("msg")
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO scheduled_messages
                (id, tenant_id, recipient, recipient_name, content_type, payload_json, send_at, recurrence_json, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)
                """,
                (
                    msg_id,
                    tenant_id,
                    recipient,
                    recipient_name,
                    content_type,
                    json.dumps(payload, ensure_ascii=False),
                    send_at_ts,
                    json.dumps(recurrence, ensure_ascii=False) if recurrence else None,
                    now,
                    now,
                ),
            )
        return self.get_scheduled_message(tenant_id, msg_id)  # type: ignore[return-value]

    def _row_to_sched(self, row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "to": row["recipient"],
            "recipient_name": row["recipient_name"],
            "content_type": row["content_type"],
            "payload": json.loads(row["payload_json"]),
            "send_at": row["send_at"],
            "recurrence": json.loads(row["recurrence_json"]) if row["recurrence_json"] else None,
            "status": row["status"],
            "wa_message_key": row["wa_message_key"],
            "error_message": row["error_message"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "sent_at": row["sent_at"],
        }

    def get_scheduled_message(self, tenant_id: str, msg_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM scheduled_messages WHERE tenant_id = ? AND id = ?",
                (tenant_id, msg_id),
            ).fetchone()
        return self._row_to_sched(row) if row else None

    def list_scheduled_messages(
        self,
        tenant_id: str,
        chat_id: Optional[str] = None,
        status: Optional[str] = None,
        include_sent: bool = False,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        clauses = ["tenant_id = ?", "status != 'cancelled'"]
        params: List[Any] = [tenant_id]
        if chat_id:
            clauses.append("recipient = ?")
            params.append(chat_id)
        if status:
            clauses.append("status = ?")
            params.append(status)
        elif not include_sent:
            clauses.append("status IN ('pending', 'sending', 'failed')")
        params.append(limit)
        with self._conn() as conn:
            rows = conn.execute(
                f"SELECT * FROM scheduled_messages WHERE {' AND '.join(clauses)} ORDER BY send_at ASC LIMIT ?",
                params,
            ).fetchall()
        return [self._row_to_sched(r) for r in rows]

    def update_scheduled_message(
        self,
        tenant_id: str,
        msg_id: str,
        payload_updates: Optional[Dict[str, Any]] = None,
        send_at_ts: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        existing = self.get_scheduled_message(tenant_id, msg_id)
        if not existing:
            return None
        if existing["status"] != "pending":
            raise ValueError(f"Mensagem '{msg_id}' não pode ser editada (status atual: {existing['status']}).")
        new_payload = dict(existing["payload"])
        if payload_updates:
            new_payload.update({k: v for k, v in payload_updates.items() if v is not None})
        new_send_at = send_at_ts if send_at_ts is not None else existing["send_at"]
        now = int(time.time())
        with self._conn() as conn:
            conn.execute(
                "UPDATE scheduled_messages SET payload_json = ?, send_at = ?, updated_at = ? WHERE tenant_id = ? AND id = ?",
                (json.dumps(new_payload, ensure_ascii=False), new_send_at, now, tenant_id, msg_id),
            )
        return self.get_scheduled_message(tenant_id, msg_id)

    def cancel_scheduled_message(self, tenant_id: str, msg_id: str) -> bool:
        now = int(time.time())
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE scheduled_messages SET status = 'cancelled', updated_at = ? WHERE tenant_id = ? AND id = ? AND status = 'pending'",
                (now, tenant_id, msg_id),
            )
        return cur.rowcount > 0

    def claim_due_scheduled_messages(self, now_ts: int, limit: int = 20) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM scheduled_messages WHERE status = 'pending' AND send_at <= ? ORDER BY send_at ASC LIMIT ?",
                (now_ts, limit),
            ).fetchall()
            claimed = []
            for r in rows:
                cur = conn.execute(
                    "UPDATE scheduled_messages SET status = 'sending', updated_at = ? WHERE id = ? AND status = 'pending'",
                    (now_ts, r["id"]),
                )
                if cur.rowcount > 0:
                    d = self._row_to_sched(r)
                    d["tenant_id"] = r["tenant_id"]
                    claimed.append(d)
        return claimed

    def mark_scheduled_result(
        self,
        msg_id: str,
        status: str,
        wa_message_key: Optional[str] = None,
        error_message: Optional[str] = None,
    ) -> None:
        now = int(time.time())
        with self._conn() as conn:
            conn.execute(
                """
                UPDATE scheduled_messages
                SET status = ?, wa_message_key = COALESCE(?, wa_message_key), error_message = ?,
                    sent_at = CASE WHEN ? = 'sent' THEN ? ELSE sent_at END, updated_at = ?
                WHERE id = ?
                """,
                (status, wa_message_key, error_message, status, now, now, msg_id),
            )

    # ==========================================================
    # Audiences
    # ==========================================================
    def create_audience(self, tenant_id: str, name: str) -> Dict[str, Any]:
        now = int(time.time())
        aid = _new_id("aud")
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO audiences (id, tenant_id, name, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (aid, tenant_id, name.strip(), now, now),
            )
        return self.get_audience(tenant_id, aid)  # type: ignore[return-value]

    def list_audiences(self, tenant_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT a.*, (SELECT COUNT(*) FROM audience_contacts c WHERE c.audience_id = a.id) AS contact_count
                FROM audiences a WHERE a.tenant_id = ? ORDER BY a.created_at DESC LIMIT ?
                """,
                (tenant_id, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_audience(self, tenant_id: str, audience_id: str, include_contacts: bool = True) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM audiences WHERE tenant_id = ? AND id = ?",
                (tenant_id, audience_id),
            ).fetchone()
            if not row:
                return None
            out = dict(row)
            if include_contacts:
                crows = conn.execute(
                    "SELECT * FROM audience_contacts WHERE tenant_id = ? AND audience_id = ? ORDER BY created_at ASC",
                    (tenant_id, audience_id),
                ).fetchall()
                out["contacts"] = [
                    {
                        "contact_id": c["id"],
                        "to": c["recipient"],
                        "variables": json.loads(c["variables_json"]),
                        "created_at": c["created_at"],
                    }
                    for c in crows
                ]
                out["contact_count"] = len(out["contacts"])
        return out

    def update_audience(self, tenant_id: str, audience_id: str, name: str) -> Optional[Dict[str, Any]]:
        now = int(time.time())
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE audiences SET name = ?, updated_at = ? WHERE tenant_id = ? AND id = ?",
                (name.strip(), now, tenant_id, audience_id),
            )
            if cur.rowcount == 0:
                return None
        return self.get_audience(tenant_id, audience_id)

    def delete_audience(self, tenant_id: str, audience_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM audiences WHERE tenant_id = ? AND id = ?", (tenant_id, audience_id))
        return cur.rowcount > 0

    def append_audience_contacts(self, tenant_id: str, audience_id: str, contacts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not self.get_audience(tenant_id, audience_id, include_contacts=False):
            raise ValueError(f"Audiência '{audience_id}' não encontrada.")
        now = int(time.time())
        added = []
        with self._conn() as conn:
            for item in contacts:
                to_val = (item.get("to") or "").strip()
                if not to_val:
                    continue
                cid = _new_id("cnt")
                variables = item.get("variables") if isinstance(item.get("variables"), dict) else {}
                conn.execute(
                    "INSERT INTO audience_contacts (id, tenant_id, audience_id, recipient, variables_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (cid, tenant_id, audience_id, to_val, json.dumps(variables, ensure_ascii=False), now),
                )
                added.append({"contact_id": cid, "to": to_val, "variables": variables})
        return added

    def update_audience_contact(
        self,
        tenant_id: str,
        audience_id: str,
        contact_id: str,
        to_val: Optional[str] = None,
        variables: Optional[Dict[str, Any]] = None,
    ) -> bool:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM audience_contacts WHERE tenant_id = ? AND audience_id = ? AND id = ?",
                (tenant_id, audience_id, contact_id),
            ).fetchone()
            if not row:
                return False
            new_to = to_val.strip() if to_val else row["recipient"]
            new_vars = json.dumps(variables, ensure_ascii=False) if variables is not None else row["variables_json"]
            conn.execute(
                "UPDATE audience_contacts SET recipient = ?, variables_json = ? WHERE id = ?",
                (new_to, new_vars, contact_id),
            )
        return True

    def remove_audience_contact(self, tenant_id: str, audience_id: str, contact_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute(
                "DELETE FROM audience_contacts WHERE tenant_id = ? AND audience_id = ? AND id = ?",
                (tenant_id, audience_id, contact_id),
            )
        return cur.rowcount > 0

    # ==========================================================
    # Campaigns
    # ==========================================================
    def create_campaign(
        self,
        tenant_id: str,
        name: str,
        audience_id: str,
        deliveries: List[Dict[str, Any]],
        text: Optional[str] = None,
        media_url: Optional[str] = None,
        media_caption: Optional[str] = None,
        media_type: str = "image",
        on_missing_variable: str = "fail",
        send_at_ts: Optional[int] = None,
        min_delay_sec: int = 5,
        max_delay_sec: int = 15,
    ) -> Dict[str, Any]:
        now = int(time.time())
        cid = _new_id("cmp")
        target_ts = send_at_ts if send_at_ts is not None else now
        initial_status = "scheduled" if target_ts > now else "running"
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO campaigns
                (id, tenant_id, name, audience_id, text, media_url, media_caption, media_type, on_missing_variable,
                 send_at, status, min_delay_sec, max_delay_sec, total_count, sent_count, failed_count, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?)
                """,
                (
                    cid, tenant_id, name.strip(), audience_id, text, media_url, media_caption, media_type,
                    on_missing_variable, target_ts, initial_status, max(3, min_delay_sec), max(5, max_delay_sec),
                    len(deliveries), now, now,
                ),
            )
            for d in deliveries:
                conn.execute(
                    """
                    INSERT INTO campaign_deliveries (id, tenant_id, campaign_id, contact_id, recipient, rendered_text, status)
                    VALUES (?, ?, ?, ?, ?, ?, 'pending')
                    """,
                    (_new_id("del"), tenant_id, cid, d["contact_id"], d["recipient"], d.get("rendered_text")),
                )
        return self.get_campaign(tenant_id, cid)  # type: ignore[return-value]

    def list_campaigns(self, tenant_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM campaigns WHERE tenant_id = ? ORDER BY created_at DESC LIMIT ?",
                (tenant_id, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_campaign(self, tenant_id: str, campaign_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM campaigns WHERE tenant_id = ? AND id = ?",
                (tenant_id, campaign_id),
            ).fetchone()
        return dict(row) if row else None

    def set_campaign_status(self, tenant_id: str, campaign_id: str, new_status: str) -> Optional[Dict[str, Any]]:
        camp = self.get_campaign(tenant_id, campaign_id)
        if not camp:
            return None
        if camp["status"] == "cancelled" and new_status == "running":
            raise ValueError("Uma campanha cancelada não pode ser retomada.")
        now = int(time.time())
        with self._conn() as conn:
            conn.execute(
                "UPDATE campaigns SET status = ?, updated_at = ? WHERE tenant_id = ? AND id = ?",
                (new_status, now, tenant_id, campaign_id),
            )
        return self.get_campaign(tenant_id, campaign_id)

    def fetch_next_campaign_delivery(self, now_ts: int) -> Optional[Tuple[Dict[str, Any], Dict[str, Any]]]:
        with self._conn() as conn:
            # Promove campanhas agendadas que chegaram na hora
            conn.execute(
                "UPDATE campaigns SET status = 'running', updated_at = ? WHERE status = 'scheduled' AND send_at <= ?",
                (now_ts, now_ts),
            )
            camp = conn.execute(
                "SELECT * FROM campaigns WHERE status = 'running' ORDER BY updated_at ASC LIMIT 1"
            ).fetchone()
            if not camp:
                return None
            delivery = conn.execute(
                "SELECT * FROM campaign_deliveries WHERE campaign_id = ? AND status = 'pending' ORDER BY rowid ASC LIMIT 1",
                (camp["id"],),
            ).fetchone()
            if not delivery:
                conn.execute(
                    "UPDATE campaigns SET status = 'completed', updated_at = ? WHERE id = ?",
                    (now_ts, camp["id"]),
                )
                return None
            return dict(camp), dict(delivery)

    def mark_campaign_delivery(
        self,
        campaign_id: str,
        delivery_id: str,
        status: str,
        wa_message_key: Optional[str] = None,
        error_message: Optional[str] = None,
    ) -> None:
        now = int(time.time())
        with self._conn() as conn:
            conn.execute(
                "UPDATE campaign_deliveries SET status = ?, wa_message_key = ?, error_message = ?, sent_at = ? WHERE id = ?",
                (status, wa_message_key, error_message, now, delivery_id),
            )
            if status == "sent":
                conn.execute(
                    "UPDATE campaigns SET sent_count = sent_count + 1, updated_at = ? WHERE id = ?",
                    (now, campaign_id),
                )
            elif status == "failed":
                conn.execute(
                    "UPDATE campaigns SET failed_count = failed_count + 1, updated_at = ? WHERE id = ?",
                    (now, campaign_id),
                )
            rem = conn.execute(
                "SELECT COUNT(*) AS cnt FROM campaign_deliveries WHERE campaign_id = ? AND status = 'pending'",
                (campaign_id,),
            ).fetchone()["cnt"]
            if rem == 0:
                conn.execute(
                    "UPDATE campaigns SET status = 'completed', updated_at = ? WHERE id = ? AND status = 'running'",
                    (now, campaign_id),
                )

    # ==========================================================
    # Webhooks & ACKs
    # ==========================================================
    def create_webhook(
        self,
        tenant_id: str,
        url: str,
        events: List[str],
        chat_ids: Optional[List[str]] = None,
        headers: Optional[Dict[str, str]] = None,
        description: str = "",
        include_status_and_channels: bool = False,
    ) -> Dict[str, Any]:
        now = int(time.time())
        wid = _new_id("wh")
        secret = f"whsec_{secrets.token_urlsafe(24)}"
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO webhooks
                (id, tenant_id, url, events_json, chat_ids_json, headers_json, description, signing_secret, status, include_status_and_channels, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'enabled', ?, ?, ?)
                """,
                (
                    wid, tenant_id, url.strip(), json.dumps(events), json.dumps(chat_ids or []),
                    json.dumps(headers or {}), description, secret, 1 if include_status_and_channels else 0, now, now,
                ),
            )
        rec = self.get_webhook(tenant_id, wid, include_secret=True)
        return rec  # type: ignore[return-value]

    def _row_to_webhook(self, row: sqlite3.Row, include_secret: bool = False) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "webhook_id": row["id"],
            "url": row["url"],
            "events": json.loads(row["events_json"]),
            "chat_ids": json.loads(row["chat_ids_json"]),
            "description": row["description"],
            "status": row["status"],
            "include_status_and_channels": bool(row["include_status_and_channels"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
        if include_secret:
            out["signing_secret"] = row["signing_secret"]
            out["headers"] = json.loads(row["headers_json"])
        return out

    def list_webhooks(self, tenant_id: str, enabled_only: bool = False, include_secret: bool = False) -> List[Dict[str, Any]]:
        q = "SELECT * FROM webhooks WHERE tenant_id = ?"
        if enabled_only:
            q += " AND status = 'enabled'"
        q += " ORDER BY created_at DESC"
        with self._conn() as conn:
            rows = conn.execute(q, (tenant_id,)).fetchall()
        return [self._row_to_webhook(r, include_secret=include_secret) for r in rows]

    def get_webhook(self, tenant_id: str, webhook_id: str, include_secret: bool = False) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM webhooks WHERE tenant_id = ? AND id = ?",
                (tenant_id, webhook_id),
            ).fetchone()
        return self._row_to_webhook(row, include_secret=include_secret) if row else None

    def update_webhook(self, tenant_id: str, webhook_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        existing = self.get_webhook(tenant_id, webhook_id, include_secret=True)
        if not existing:
            return None
        now = int(time.time())
        url = (updates.get("url") or existing["url"]).strip()
        events = updates["events"] if "events" in updates and updates["events"] is not None else existing["events"]
        chat_ids = updates["chat_ids"] if "chat_ids" in updates and updates["chat_ids"] is not None else existing["chat_ids"]
        desc = updates["description"] if "description" in updates and updates["description"] is not None else existing["description"]
        status = updates["status"] if "status" in updates and updates["status"] is not None else existing["status"]
        inc = updates["include_status_and_channels"] if "include_status_and_channels" in updates and updates["include_status_and_channels"] is not None else existing["include_status_and_channels"]
        headers = existing.get("headers", {})
        if "headers" in updates:
            headers = updates["headers"] or {}
        with self._conn() as conn:
            conn.execute(
                """
                UPDATE webhooks SET url = ?, events_json = ?, chat_ids_json = ?, headers_json = ?,
                    description = ?, status = ?, include_status_and_channels = ?, updated_at = ?
                WHERE tenant_id = ? AND id = ?
                """,
                (url, json.dumps(events), json.dumps(chat_ids), json.dumps(headers), desc, status, 1 if inc else 0, now, tenant_id, webhook_id),
            )
        return self.get_webhook(tenant_id, webhook_id)

    def delete_webhook(self, tenant_id: str, webhook_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM webhooks WHERE tenant_id = ? AND id = ?", (tenant_id, webhook_id))
        return cur.rowcount > 0

    def upsert_ack(self, tenant_id: str, wa_message_key: str, status: str, chat_id: Optional[str] = None) -> None:
        now = int(time.time())
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO message_acks (tenant_id, wa_message_key, chat_id, status, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(tenant_id, wa_message_key) DO UPDATE SET status = excluded.status, updated_at = excluded.updated_at
                """,
                (tenant_id, wa_message_key, chat_id, status, now),
            )

    def get_acks(self, tenant_id: str, keys: List[str]) -> Dict[str, Any]:
        if not keys:
            return {}
        placeholders = ",".join("?" for _ in keys)
        with self._conn() as conn:
            rows = conn.execute(
                f"SELECT * FROM message_acks WHERE tenant_id = ? AND wa_message_key IN ({placeholders})",
                [tenant_id] + keys[:200],
            ).fetchall()
        return {r["wa_message_key"]: {"status": r["status"], "chat_id": r["chat_id"], "updated_at": r["updated_at"]} for r in rows}

    # ==========================================================
    # Task Boards & Tasks
    # ==========================================================
    def _ensure_default_board(self, tenant_id: str) -> Dict[str, Any]:
        boards = self.list_boards(tenant_id)
        if boards:
            return boards[0]
        return self.create_board(tenant_id, "WhatsApp Tasks")

    def create_board(self, tenant_id: str, name: str, columns: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        now = int(time.time())
        bid = _new_id("brd")
        cols = columns or {
            "status": ["A Fazer", "Em Andamento", "Concluído"],
            "priority": ["Baixa", "Média", "Alta", "Urgente"],
        }
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO task_boards (id, tenant_id, name, columns_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                (bid, tenant_id, name.strip(), json.dumps(cols, ensure_ascii=False), now, now),
            )
        return self.get_board(tenant_id, bid)  # type: ignore[return-value]

    def list_boards(self, tenant_id: str, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT b.*, (SELECT COUNT(*) FROM tasks t WHERE t.board_id = b.id AND t.deleted = 0) AS item_count
                FROM task_boards b WHERE b.tenant_id = ? ORDER BY b.created_at DESC LIMIT ? OFFSET ?
                """,
                (tenant_id, limit, offset),
            ).fetchall()
        return [
            {
                "board_id": r["id"],
                "name": r["name"],
                "columns": json.loads(r["columns_json"]),
                "item_count": r["item_count"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def get_board(self, tenant_id: str, board_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM task_boards WHERE tenant_id = ? AND id = ?",
                (tenant_id, board_id),
            ).fetchone()
        if not row:
            return None
        return {
            "board_id": row["id"],
            "name": row["name"],
            "columns": json.loads(row["columns_json"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def list_tasks(
        self,
        tenant_id: str,
        board_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Dict[str, Any]:
        board = self.get_board(tenant_id, board_id) if board_id else self._ensure_default_board(tenant_id)
        if not board:
            raise ValueError(f"Quadro '{board_id}' não encontrado.")
        clauses = ["tenant_id = ?", "board_id = ?", "deleted = 0"]
        params: List[Any] = [tenant_id, board["board_id"]]
        if status:
            clauses.append("status = ?")
            params.append(status)
        params.extend([limit, offset])
        with self._conn() as conn:
            rows = conn.execute(
                f"SELECT * FROM tasks WHERE {' AND '.join(clauses)} ORDER BY updated_at DESC LIMIT ? OFFSET ?",
                params,
            ).fetchall()
        return {
            "board": board,
            "data": [
                {
                    "task_id": r["id"],
                    "text": r["text"],
                    "status": r["status"],
                    "priority": r["priority"],
                    "due_date": r["due_date"],
                    "cells": json.loads(r["cells_json"]),
                    "source": json.loads(r["source_json"]),
                    "note": r["note"],
                    "created_at": r["created_at"],
                    "updated_at": r["updated_at"],
                }
                for r in rows
            ],
        }

    def create_task(
        self,
        tenant_id: str,
        text: str,
        board_id: Optional[str] = None,
        status: str = "A Fazer",
        priority: str = "Média",
        due_date: Optional[str] = None,
        cells: Optional[Dict[str, Any]] = None,
        source: Optional[Dict[str, Any]] = None,
        allow_duplicate: bool = False,
    ) -> Dict[str, Any]:
        board = self.get_board(tenant_id, board_id) if board_id else self._ensure_default_board(tenant_id)
        if not board:
            raise ValueError(f"Quadro '{board_id}' não encontrado.")
        now = int(time.time())
        bid = board["board_id"]
        clean_text = text.strip()
        if not allow_duplicate:
            with self._conn() as conn:
                dup = conn.execute(
                    "SELECT id FROM tasks WHERE tenant_id = ? AND board_id = ? AND LOWER(text) = LOWER(?) AND deleted = 0",
                    (tenant_id, bid, clean_text),
                ).fetchone()
            if dup:
                updated = self.update_task(
                    tenant_id, bid, dup["id"],
                    status=status, priority=priority, due_date=due_date, cells=cells,
                )
                if updated:
                    updated["merged"] = True
                    return updated

        tid = _new_id("tsk")
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO tasks (id, tenant_id, board_id, text, status, priority, due_date, cells_json, source_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tid, tenant_id, bid, clean_text, status, priority, due_date,
                    json.dumps(cells or {}, ensure_ascii=False), json.dumps(source or {}, ensure_ascii=False), now, now,
                ),
            )
        return self.get_task(tenant_id, bid, tid)  # type: ignore[return-value]

    def get_task(self, tenant_id: str, board_id: str, task_id: str) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            r = conn.execute(
                "SELECT * FROM tasks WHERE tenant_id = ? AND board_id = ? AND id = ?",
                (tenant_id, board_id, task_id),
            ).fetchone()
        if not r:
            return None
        return {
            "task_id": r["id"],
            "board_id": r["board_id"],
            "text": r["text"],
            "status": r["status"],
            "priority": r["priority"],
            "due_date": r["due_date"],
            "cells": json.loads(r["cells_json"]),
            "source": json.loads(r["source_json"]),
            "note": r["note"],
            "deleted": bool(r["deleted"]),
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        }

    def update_task(
        self,
        tenant_id: str,
        board_id: str,
        task_id: str,
        text: Optional[str] = None,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        due_date: Optional[str] = None,
        cells: Optional[Dict[str, Any]] = None,
        deleted: Optional[bool] = None,
        note: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        existing = self.get_task(tenant_id, board_id, task_id)
        if not existing:
            return None
        now = int(time.time())
        new_cells = dict(existing["cells"])
        if cells:
            new_cells.update(cells)
        with self._conn() as conn:
            conn.execute(
                """
                UPDATE tasks SET text = ?, status = ?, priority = ?, due_date = ?, cells_json = ?,
                    deleted = ?, note = ?, updated_at = ?
                WHERE tenant_id = ? AND board_id = ? AND id = ?
                """,
                (
                    text.strip() if text is not None else existing["text"],
                    status if status is not None else existing["status"],
                    priority if priority is not None else existing["priority"],
                    due_date if due_date is not None else existing["due_date"],
                    json.dumps(new_cells, ensure_ascii=False),
                    (1 if deleted else 0) if deleted is not None else (1 if existing["deleted"] else 0),
                    note if note is not None else existing["note"],
                    now,
                    tenant_id,
                    board_id,
                    task_id,
                ),
            )
        return self.get_task(tenant_id, board_id, task_id)
