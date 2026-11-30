"""
WhatsApp MCP Server (local — modelo Blueticks com 12 tools).

Expõe 12 tools agrupadas por domínio com parâmetro `action`, cobrindo 100% da superfície
da Blueticks sobre a Evolution API v2 + SQLite local (`data/whatsapp.sqlite`) + worker em background:

1.  whatsapp_chats_read
2.  whatsapp_chats_write
3.  whatsapp_contacts
4.  whatsapp_groups
5.  whatsapp_engine
6.  whatsapp_utils
7.  whatsapp_scheduled_messages_read
8.  whatsapp_scheduled_messages_write
9.  whatsapp_audiences
10. whatsapp_campaigns
11. whatsapp_webhooks
12. whatsapp_tasks

Mesmo contrato do YungasMCPServer / SultsMCPServer / OmieMCPServer / RDStationMCPServer:
    list_tools(tenant_id) / list_resources(tenant_id) / call_tool(tenant_id, tool_name, arguments)
"""

import re
import json
import time
import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from typing import Any, Dict, List, Optional

import httpx
from dateutil import parser as dt_parser
from mcp import types

from storage import StorageManager
from whatsapp_client import EvolutionWhatsAppClient, to_remote_jid
from whatsapp_database import WhatsAppDatabase
from whatsapp_worker import send_content_via_client, extract_wa_key
from whatsapp_webhook import send_test_webhook

logger = logging.getLogger("mcp-proxy.whatsapp_mcp")

_TOKEN_RE = re.compile(r"\{([A-Za-z0-9_]+)\}")


def _text(data: Any) -> types.CallToolResult:
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=json.dumps(data, ensure_ascii=False, indent=2))]
    )


def _parse_iso_to_ts(value: str) -> int:
    dt = dt_parser.isoparse(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp())


def _render_template(template: str, recipient: str, variables: Dict[str, Any], on_missing: str = "fail") -> str:
    lower_vars = {k.lower(): str(v) for k, v in (variables or {}).items() if v is not None}
    phone_digits = re.sub(r"\D+", "", recipient.split("@")[0])
    lower_vars.setdefault("phone", phone_digits)
    lower_vars.setdefault("mobile", phone_digits)
    lower_vars.setdefault("whatsappname", lower_vars.get("name", ""))
    lower_vars.setdefault("displayname", lower_vars.get("name", ""))

    missing: List[str] = []

    def repl(match: re.Match) -> str:
        key = match.group(1).lower()
        if key in lower_vars and lower_vars[key] != "":
            return lower_vars[key]
        missing.append(match.group(1))
        return match.group(0)

    rendered = _TOKEN_RE.sub(repl, template)
    if missing and on_missing == "fail":
        raise ValueError(f"Variáveis ausentes para o contato '{recipient}': {missing}")
    return rendered


class WhatsAppMCPServer:
    def __init__(self, storage: StorageManager, wa_db: WhatsAppDatabase, client: Optional[EvolutionWhatsAppClient] = None):
        self.storage = storage
        self.wa_db = wa_db
        self.client = client or EvolutionWhatsAppClient(storage)
        self._tools_cache: List[types.Tool] = self._build_tools()

    def _build_tools(self) -> List[types.Tool]:
        return [
            types.Tool(
                name="whatsapp_chats_read",
                description=(
                    "[WhatsApp] Leitura de chats e mensagens na Evolution API (somente leitura). "
                    "Actions: list, get_latest, search, get, list_messages, get_media, get_participants."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "action": {
                            "type": "string",
                            "enum": ["list", "get_latest", "search", "get", "list_messages", "get_media", "get_participants"],
                        },
                        "chat_id": {"type": "string", "description": "Número internacional ou JID (@s.whatsapp.net / @c.us / @g.us)."},
                        "query": {"type": "string", "description": "Texto para filtrar chats ou mensagens (em search)."},
                        "message_id": {"type": "string", "description": "ID da mensagem para baixar mídia em get_media."},
                        "limit": {"type": "integer", "default": 50},
                        "page": {"type": "integer", "default": 1},
                    },
                    "required": ["action"],
                },
            ),
            types.Tool(
                name="whatsapp_chats_write",
                description=(
                    "[WhatsApp] Envia mensagens imediatamente e gerencia estado de conversas. "
                    "Actions: send_message_text, send_message_media, send_message_poll, react, mark_read, archive, unarchive."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "action": {
                            "type": "string",
                            "enum": ["send_message_text", "send_message_media", "send_message_poll", "react", "mark_read", "archive", "unarchive"],
                        },
                        "chat_id": {"type": "string", "description": "Destinatário (telefone internacional ou JID)."},
                        "text": {"type": "string", "description": "Texto da mensagem (em send_message_text)."},
                        "media": {
                            "type": "object",
                            "description": "Objeto {url | data_base64, kind (image|video|audio|document), mime_type?, caption?, filename?}.",
                        },
                        "poll": {
                            "type": "object",
                            "description": "Objeto {question, options (lista 2-12), allow_multiple?}.",
                        },
                        "message_id": {"type": "string", "description": "ID da mensagem (em react)."},
                        "emoji": {"type": "string", "description": "Emoji para reagir ('' limpa reação)."},
                        "from_me": {"type": "boolean", "default": False},
                    },
                    "required": ["action", "chat_id"],
                },
            ),
            types.Tool(
                name="whatsapp_contacts",
                description=(
                    "[WhatsApp] Consulta contatos conhecidos na sessão conectada. "
                    "Actions: list (com filtro opcional query), get_profile_picture, common_groups."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "enum": ["list", "get_profile_picture", "common_groups"]},
                        "chat_id": {"type": "string", "description": "Número ou JID do contato."},
                        "query": {"type": "string", "description": "Filtro por nome ou número (em list)."},
                        "limit": {"type": "integer", "default": 50},
                    },
                    "required": ["action"],
                },
            ),
            types.Tool(
                name="whatsapp_groups",
                description=(
                    "[WhatsApp] Lista, cria e gerencia grupos do WhatsApp. "
                    "Actions: list, get, create, update, leave, set_picture."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "enum": ["list", "get", "create", "update", "leave", "set_picture"]},
                        "group_id": {"type": "string", "description": "JID do grupo (ex.: 120363...@g.us)."},
                        "name": {"type": "string", "description": "Nome/assunto do grupo."},
                        "description": {"type": "string", "description": "Descrição do grupo."},
                        "participants": {"type": "array", "items": {"type": "string"}, "description": "Números internacionais dos participantes."},
                        "announce": {"type": "boolean", "description": "true = apenas admins enviam mensagens."},
                        "restrict": {"type": "boolean", "description": "true = apenas admins editam configurações."},
                        "picture_url": {"type": "string", "description": "URL ou Base64 da nova imagem do grupo."},
                    },
                    "required": ["action"],
                },
            ),
            types.Tool(
                name="whatsapp_engine",
                description=(
                    "[WhatsApp] Controla e inspeciona a sessão da Evolution API vinculada ao tenant. "
                    "Actions: status, get_qr, reload, logout."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "enum": ["status", "get_qr", "reload", "logout"]},
                    },
                    "required": ["action"],
                },
            ),
            types.Tool(
                name="whatsapp_utils",
                description=(
                    "[WhatsApp] Utilitários: validar número no WhatsApp, preview de link e data/hora atual no fuso horário. "
                    "Actions: validate_phone, link_preview, current_date_time."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "enum": ["validate_phone", "link_preview", "current_date_time"]},
                        "phone_or_chat_id": {"type": "string", "description": "Número internacional ou JID para validar."},
                        "url": {"type": "string", "description": "URL para gerar preview de metadados (OpenGraph)."},
                        "timezone": {"type": "string", "default": "America/Sao_Paulo", "description": "Timezone IANA (ex.: America/Sao_Paulo)."},
                    },
                    "required": ["action"],
                },
            ),
            types.Tool(
                name="whatsapp_scheduled_messages_read",
                description=(
                    "[WhatsApp] Consulta mensagens agendadas/enfileiradas e confirmações de entrega (ACKs). "
                    "Actions: list, get, ack."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "enum": ["list", "get", "ack"]},
                        "id": {"type": "string", "description": "ID da mensagem agendada (em get)."},
                        "chat_id": {"type": "string", "description": "Filtro por destinatário (em list)."},
                        "status": {"type": "string", "enum": ["pending", "sending", "sent", "failed"]},
                        "include_sent": {"type": "boolean", "default": False},
                        "message_keys": {"type": "array", "items": {"type": "string"}, "description": "Lista de wa_message_key (em ack)."},
                        "limit": {"type": "integer", "default": 50},
                    },
                    "required": ["action"],
                },
            ),
            types.Tool(
                name="whatsapp_scheduled_messages_write",
                description=(
                    "[WhatsApp] Agenda, edita ou cancela mensagens (inclusive recorrentes daily/weekly/monthly/yearly). "
                    "Actions: send, update, cancel."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "enum": ["send", "update", "cancel"]},
                        "id": {"type": "string", "description": "ID da mensagem agendada (em update/cancel)."},
                        "to": {"type": "string", "description": "Destinatário (telefone internacional ou JID)."},
                        "recipient_name": {"type": "string"},
                        "send_at": {"type": "string", "description": "Data/hora ISO 8601 com offset (ex.: 2026-12-01T09:00:00-03:00). Sem send_at envia imediatamente."},
                        "recurrence": {
                            "type": "object",
                            "description": "Opcional: {frequency: daily|weekly|monthly|yearly, interval?, ends_after?, ends_on?}.",
                        },
                        "text": {"type": "string"},
                        "media_url": {"type": "string"},
                        "media_base64": {"type": "string"},
                        "media_kind": {"type": "string", "enum": ["image", "video", "audio", "document"]},
                        "media_mime_type": {"type": "string"},
                        "media_caption": {"type": "string"},
                        "media_filename": {"type": "string"},
                        "poll": {"type": "object", "description": "{question, options, allow_multiple?}."},
                    },
                    "required": ["action"],
                },
            ),
            types.Tool(
                name="whatsapp_audiences",
                description=(
                    "[WhatsApp] Gerencia listas reutilizáveis de contatos com variáveis ({firstName}, etc.) para campanhas. "
                    "Actions: list, create, get, update, delete, append_contacts, update_contact, remove_contact."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "action": {
                            "type": "string",
                            "enum": ["list", "create", "get", "update", "delete", "append_contacts", "update_contact", "remove_contact"],
                        },
                        "audience_id": {"type": "string"},
                        "name": {"type": "string"},
                        "contacts": {
                            "type": "array",
                            "items": {"type": "object"},
                            "description": "Lista [{to, variables?}] em append_contacts.",
                        },
                        "contact_id": {"type": "string"},
                        "to": {"type": "string"},
                        "variables": {"type": "object"},
                        "limit": {"type": "integer", "default": 50},
                    },
                    "required": ["action"],
                },
            ),
            types.Tool(
                name="whatsapp_campaigns",
                description=(
                    "[WhatsApp] Campanhas cadenciadas (com jitter anti-bloqueio) para uma audiência, com pausa/retomada/cancelamento. "
                    "Actions: list, create, get, pause, resume, cancel."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "enum": ["list", "create", "get", "pause", "resume", "cancel"]},
                        "campaign_id": {"type": "string"},
                        "name": {"type": "string"},
                        "audience_id": {"type": "string"},
                        "text": {"type": "string", "description": "Texto com suporte a {variavel} (ex.: 'Olá {firstName}')."},
                        "media_url": {"type": "string"},
                        "media_caption": {"type": "string"},
                        "media_type": {"type": "string", "enum": ["image", "video", "audio", "document"], "default": "image"},
                        "on_missing_variable": {"type": "string", "enum": ["fail", "skip"], "default": "fail"},
                        "send_at": {"type": "string", "description": "ISO 8601 opcional para iniciar no futuro."},
                        "min_delay_sec": {"type": "integer", "default": 5},
                        "max_delay_sec": {"type": "integer", "default": 15},
                        "limit": {"type": "integer", "default": 50},
                    },
                    "required": ["action"],
                },
            ),
            types.Tool(
                name="whatsapp_webhooks",
                description=(
                    "[WhatsApp] Gerencia URLs de webhook assinadas com HMAC-SHA256 para eventos do WhatsApp e campanhas. "
                    "Actions: list, create, get, update, delete, test."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "enum": ["list", "create", "get", "update", "delete", "test"]},
                        "webhook_id": {"type": "string"},
                        "url": {"type": "string"},
                        "events": {"type": "array", "items": {"type": "string"}, "description": "Ex.: ['new_message_received_webhook', 'message.delivered', '*']."},
                        "chat_ids": {"type": "array", "items": {"type": "string"}},
                        "headers": {"type": "object"},
                        "description": {"type": "string"},
                        "status": {"type": "string", "enum": ["enabled", "disabled"]},
                        "include_status_and_channels": {"type": "boolean", "default": False},
                        "test": {"type": "boolean", "default": False},
                    },
                    "required": ["action"],
                },
            ),
            types.Tool(
                name="whatsapp_tasks",
                description=(
                    "[WhatsApp] Quadros de tarefas locais do tenant (vinculáveis a conversas/mensagens do WhatsApp). "
                    "Actions: list_boards, create_board, get_board, list_tasks, create_task, update_task."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "enum": ["list_boards", "create_board", "get_board", "list_tasks", "create_task", "update_task"]},
                        "board_id": {"type": "string"},
                        "name": {"type": "string"},
                        "task_id": {"type": "string"},
                        "text": {"type": "string"},
                        "status": {"type": "string"},
                        "priority": {"type": "string"},
                        "due_date": {"type": "string"},
                        "cells": {"type": "object"},
                        "source": {"type": "object", "description": "{chat_id?, chat_name?, message_key?, excerpt?}."},
                        "note": {"type": "string"},
                        "deleted": {"type": "boolean"},
                        "allow_duplicate": {"type": "boolean", "default": False},
                        "limit": {"type": "integer", "default": 50},
                        "offset": {"type": "integer", "default": 0},
                    },
                    "required": ["action"],
                },
            ),
        ]

    async def list_tools(self, tenant_id: str) -> types.ListToolsResult:
        return types.ListToolsResult(tools=self._tools_cache)

    async def list_resources(self, tenant_id: str) -> types.ListResourcesResult:
        return types.ListResourcesResult(resources=[])

    async def call_tool(self, tenant_id: str, tool_name: str, arguments: Dict[str, Any]) -> types.CallToolResult:
        try:
            args = arguments or {}
            action = (args.get("action") or "").strip()

            if tool_name == "whatsapp_chats_read":
                return _text(await self._handle_chats_read(tenant_id, action, args))
            if tool_name == "whatsapp_chats_write":
                return _text(await self._handle_chats_write(tenant_id, action, args))
            if tool_name == "whatsapp_contacts":
                return _text(await self._handle_contacts(tenant_id, action, args))
            if tool_name == "whatsapp_groups":
                return _text(await self._handle_groups(tenant_id, action, args))
            if tool_name == "whatsapp_engine":
                return _text(await self._handle_engine(tenant_id, action))
            if tool_name == "whatsapp_utils":
                return _text(await self._handle_utils(tenant_id, action, args))
            if tool_name == "whatsapp_scheduled_messages_read":
                return _text(self._handle_sched_read(tenant_id, action, args))
            if tool_name == "whatsapp_scheduled_messages_write":
                return _text(await self._handle_sched_write(tenant_id, action, args))
            if tool_name == "whatsapp_audiences":
                return _text(self._handle_audiences(tenant_id, action, args))
            if tool_name == "whatsapp_campaigns":
                return _text(self._handle_campaigns(tenant_id, action, args))
            if tool_name == "whatsapp_webhooks":
                return _text(await self._handle_webhooks(tenant_id, action, args))
            if tool_name == "whatsapp_tasks":
                return _text(self._handle_tasks(tenant_id, action, args))

            raise ValueError(f"Tool desconhecida: '{tool_name}'")
        except Exception as e:
            logger.error(f"[WhatsApp MCP] Erro em tools/call '{tool_name}' ({tenant_id}): {e}")
            return types.CallToolResult(
                content=[types.TextContent(type="text", text=f"Erro ao executar '{tool_name}': {e}")],
                isError=True,
            )

    # ---------- Handlers ----------
    async def _handle_chats_read(self, tenant_id: str, action: str, args: Dict[str, Any]) -> Any:
        limit = int(args.get("limit") or 50)
        page = int(args.get("page") or 1)
        if action in ("list", "get_latest"):
            chats = await self.client.find_chats(tenant_id)
            return {"total": len(chats), "chats": chats[:limit]}
        if action == "search":
            q = (args.get("query") or "").strip().lower()
            chats = await self.client.find_chats(tenant_id)
            matched = [c for c in chats if q in json.dumps(c, ensure_ascii=False).lower()]
            return {"query": q, "total": len(matched), "chats": matched[:limit]}
        if action == "get":
            jid = to_remote_jid(args["chat_id"])
            chats = await self.client.find_chats(tenant_id, where={"remoteJid": jid})
            return chats[0] if chats else {"chat_id": jid, "found": False}
        if action == "list_messages":
            return await self.client.find_messages(tenant_id, remote_jid=args.get("chat_id"), limit=limit, page=page)
        if action == "get_media":
            return await self.client.get_media_base64(tenant_id, args["message_id"])
        if action == "get_participants":
            return await self.client.find_group_info(tenant_id, args["chat_id"])
        raise ValueError(f"Action desconhecida em whatsapp_chats_read: '{action}'")

    async def _handle_chats_write(self, tenant_id: str, action: str, args: Dict[str, Any]) -> Any:
        chat_id = args["chat_id"]
        if action == "send_message_text":
            return await self.client.send_text(tenant_id, chat_id, args["text"])
        if action == "send_message_media":
            m = args.get("media") or {}
            media_val = m.get("url") or m.get("data_base64") or ""
            if not media_val:
                raise ValueError("Informe media.url ou media.data_base64.")
            return await self.client.send_media(
                tenant_id, chat_id, media=media_val, mediatype=m.get("kind") or "image",
                mimetype=m.get("mime_type"), caption=m.get("caption"), filename=m.get("filename"),
            )
        if action == "send_message_poll":
            p = args.get("poll") or {}
            opts = p.get("options") or []
            return await self.client.send_poll(
                tenant_id, chat_id, question=p["question"], options=opts,
                selectable_count=len(opts) if p.get("allow_multiple") else 1,
            )
        if action == "react":
            return await self.client.send_reaction(
                tenant_id, chat_id, message_id=args["message_id"], emoji=args.get("emoji", ""), from_me=bool(args.get("from_me", False))
            )
        if action == "mark_read":
            return await self.client.mark_read(tenant_id, chat_id)
        if action == "archive":
            return await self.client.archive_chat(tenant_id, chat_id, archive=True)
        if action == "unarchive":
            return await self.client.archive_chat(tenant_id, chat_id, archive=False)
        raise ValueError(f"Action desconhecida em whatsapp_chats_write: '{action}'")

    async def _handle_contacts(self, tenant_id: str, action: str, args: Dict[str, Any]) -> Any:
        limit = int(args.get("limit") or 50)
        if action == "list":
            contacts = await self.client.find_contacts(tenant_id)
            q = (args.get("query") or "").strip().lower()
            if q:
                contacts = [c for c in contacts if q in json.dumps(c, ensure_ascii=False).lower()]
            return {"total": len(contacts), "contacts": contacts[:limit]}
        if action == "get_profile_picture":
            return await self.client.fetch_profile_picture(tenant_id, args["chat_id"])
        if action == "common_groups":
            target_jid = to_remote_jid(args["chat_id"])
            groups = await self.client.fetch_all_groups(tenant_id, get_participants=True)
            common = []
            for g in groups:
                parts = g.get("participants") or []
                if any(isinstance(p, dict) and (p.get("id") == target_jid or target_jid.split("@")[0] in str(p.get("id", ""))) for p in parts):
                    common.append({"id": g.get("id"), "name": g.get("subject")})
            return {"chat_id": target_jid, "total": len(common), "groups": common}
        raise ValueError(f"Action desconhecida em whatsapp_contacts: '{action}'")

    async def _handle_groups(self, tenant_id: str, action: str, args: Dict[str, Any]) -> Any:
        if action == "list":
            groups = await self.client.fetch_all_groups(tenant_id, get_participants=False)
            return {"total": len(groups), "groups": groups}
        if action == "get":
            return await self.client.find_group_info(tenant_id, args["group_id"])
        if action == "create":
            return await self.client.create_group(tenant_id, args["name"], args.get("participants") or [], description=args.get("description"))
        if action == "update":
            gid = args["group_id"]
            results: Dict[str, Any] = {}
            if args.get("name"):
                results["subject"] = await self.client.update_group_subject(tenant_id, gid, args["name"])
            if args.get("description") is not None:
                results["description"] = await self.client.update_group_description(tenant_id, gid, args["description"])
            if args.get("announce") is not None:
                results["announce"] = await self.client.update_group_setting(tenant_id, gid, "announcement" if args["announce"] else "not_announcement")
            if args.get("restrict") is not None:
                results["restrict"] = await self.client.update_group_setting(tenant_id, gid, "locked" if args["restrict"] else "unlocked")
            return results
        if action == "leave":
            return await self.client.leave_group(tenant_id, args["group_id"])
        if action == "set_picture":
            return await self.client.update_group_picture(tenant_id, args["group_id"], args["picture_url"])
        raise ValueError(f"Action desconhecida em whatsapp_groups: '{action}'")

    async def _handle_engine(self, tenant_id: str, action: str) -> Any:
        if action == "status":
            return await self.client.get_status(tenant_id)
        if action == "get_qr":
            return await self.client.get_qr(tenant_id)
        if action == "reload":
            return await self.client.restart(tenant_id)
        if action == "logout":
            return await self.client.logout(tenant_id)
        raise ValueError(f"Action desconhecida em whatsapp_engine: '{action}'")

    async def _handle_utils(self, tenant_id: str, action: str, args: Dict[str, Any]) -> Any:
        if action == "validate_phone":
            return await self.client.validate_numbers(tenant_id, [args["phone_or_chat_id"]])
        if action == "current_date_time":
            tz_name = args.get("timezone") or "America/Sao_Paulo"
            tz = ZoneInfo(tz_name)
            now_utc = datetime.now(timezone.utc)
            now_local = now_utc.astimezone(tz)
            return {
                "timezone": tz_name,
                "local_iso": now_local.isoformat(),
                "local_date": now_local.strftime("%Y-%m-%d"),
                "weekday": now_local.strftime("%A"),
                "iso": now_utc.isoformat(),
                "unix_ms": int(now_utc.timestamp() * 1000),
            }
        if action == "link_preview":
            url = args["url"]
            async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as http:
                resp = await http.get(url, headers={"User-Agent": "WhatsApp/2.24"})
            html_text = resp.text[:30000]
            def _meta(prop: str) -> Optional[str]:
                m = re.search(rf'<meta[^>]+(?:property|name)=["\']{prop}["\'][^>]+content=["\']([^"\']+)["\']', html_text, re.I)
                return m.group(1) if m else None
            title_m = re.search(r"<title[^>]*>(.*?)</title>", html_text, re.I | re.S)
            return {
                "url": str(resp.url),
                "title": _meta("og:title") or (title_m.group(1).strip() if title_m else None),
                "description": _meta("og:description") or _meta("description"),
                "image": _meta("og:image"),
            }
        raise ValueError(f"Action desconhecida em whatsapp_utils: '{action}'")

    def _handle_sched_read(self, tenant_id: str, action: str, args: Dict[str, Any]) -> Any:
        if action == "list":
            rows = self.wa_db.list_scheduled_messages(
                tenant_id,
                chat_id=args.get("chat_id"),
                status=args.get("status"),
                include_sent=bool(args.get("include_sent", False)),
                limit=int(args.get("limit") or 50),
            )
            return {"total": len(rows), "messages": rows}
        if action == "get":
            msg = self.wa_db.get_scheduled_message(tenant_id, args["id"])
            if not msg:
                raise ValueError(f"Mensagem '{args['id']}' não encontrada.")
            return msg
        if action == "ack":
            return {"acks": self.wa_db.get_acks(tenant_id, args.get("message_keys") or [])}
        raise ValueError(f"Action desconhecida em whatsapp_scheduled_messages_read: '{action}'")

    async def _handle_sched_write(self, tenant_id: str, action: str, args: Dict[str, Any]) -> Any:
        if action == "send":
            to_val = args["to"]
            if args.get("poll"):
                ctype, payload = "poll", args["poll"]
            elif args.get("media_url") or args.get("media_base64"):
                ctype = "media"
                payload = {
                    "media_url": args.get("media_url"),
                    "media_base64": args.get("media_base64"),
                    "media_kind": args.get("media_kind") or "image",
                    "media_mime_type": args.get("media_mime_type"),
                    "media_caption": args.get("media_caption"),
                    "media_filename": args.get("media_filename"),
                }
            elif args.get("text"):
                ctype, payload = "text", {"text": args["text"]}
            else:
                raise ValueError("Informe exatamente um conteúdo: text, media_url/media_base64 ou poll.")

            send_at_str = args.get("send_at")
            if not send_at_str:
                # Envio imediato
                resp = await send_content_via_client(self.client, tenant_id, to_val, ctype, payload)
                wa_key = extract_wa_key(resp)
                rec = self.wa_db.create_scheduled_message(
                    tenant_id, to_val, ctype, payload, int(time.time()), recipient_name=args.get("recipient_name")
                )
                self.wa_db.mark_scheduled_result(rec["id"], "sent", wa_message_key=wa_key)
                return self.wa_db.get_scheduled_message(tenant_id, rec["id"])

            send_ts = _parse_iso_to_ts(send_at_str)
            return self.wa_db.create_scheduled_message(
                tenant_id, to_val, ctype, payload, send_ts,
                recipient_name=args.get("recipient_name"), recurrence=args.get("recurrence"),
            )
        if action == "update":
            updates = {
                k: args[k] for k in ("text", "media_url", "media_caption") if k in args and args[k] is not None
            }
            send_ts = _parse_iso_to_ts(args["send_at"]) if args.get("send_at") else None
            updated = self.wa_db.update_scheduled_message(tenant_id, args["id"], payload_updates=updates, send_at_ts=send_ts)
            if not updated:
                raise ValueError(f"Mensagem '{args['id']}' não encontrada.")
            return updated
        if action == "cancel":
            ok = self.wa_db.cancel_scheduled_message(tenant_id, args["id"])
            return {"cancelled": ok, "id": args["id"]}
        raise ValueError(f"Action desconhecida em whatsapp_scheduled_messages_write: '{action}'")

    def _handle_audiences(self, tenant_id: str, action: str, args: Dict[str, Any]) -> Any:
        if action == "list":
            rows = self.wa_db.list_audiences(tenant_id, limit=int(args.get("limit") or 50))
            return {"total": len(rows), "audiences": rows}
        if action == "create":
            return self.wa_db.create_audience(tenant_id, args["name"])
        if action == "get":
            aud = self.wa_db.get_audience(tenant_id, args["audience_id"])
            if not aud:
                raise ValueError(f"Audiência '{args['audience_id']}' não encontrada.")
            return aud
        if action == "update":
            aud = self.wa_db.update_audience(tenant_id, args["audience_id"], args["name"])
            if not aud:
                raise ValueError(f"Audiência '{args['audience_id']}' não encontrada.")
            return aud
        if action == "delete":
            return {"deleted": self.wa_db.delete_audience(tenant_id, args["audience_id"])}
        if action == "append_contacts":
            added = self.wa_db.append_audience_contacts(tenant_id, args["audience_id"], args.get("contacts") or [])
            return {"added_count": len(added), "contacts": added}
        if action == "update_contact":
            ok = self.wa_db.update_audience_contact(
                tenant_id, args["audience_id"], args["contact_id"], to_val=args.get("to"), variables=args.get("variables")
            )
            return {"updated": ok}
        if action == "remove_contact":
            ok = self.wa_db.remove_audience_contact(tenant_id, args["audience_id"], args["contact_id"])
            return {"removed": ok}
        raise ValueError(f"Action desconhecida em whatsapp_audiences: '{action}'")

    def _handle_campaigns(self, tenant_id: str, action: str, args: Dict[str, Any]) -> Any:
        if action == "list":
            rows = self.wa_db.list_campaigns(tenant_id, limit=int(args.get("limit") or 50))
            return {"total": len(rows), "campaigns": rows}
        if action == "get":
            c = self.wa_db.get_campaign(tenant_id, args["campaign_id"])
            if not c:
                raise ValueError(f"Campanha '{args['campaign_id']}' não encontrada.")
            return c
        if action == "create":
            aud = self.wa_db.get_audience(tenant_id, args["audience_id"], include_contacts=True)
            if not aud:
                raise ValueError(f"Audiência '{args['audience_id']}' não encontrada.")
            contacts = aud.get("contacts") or []
            if not contacts:
                raise ValueError("A audiência selecionada não possui contatos.")
            template_text = args.get("text") or args.get("media_caption") or ""
            on_missing = args.get("on_missing_variable") or "fail"
            deliveries = []
            for c in contacts:
                rendered = _render_template(template_text, c["to"], c.get("variables") or {}, on_missing=on_missing) if template_text else ""
                deliveries.append({"contact_id": c["contact_id"], "recipient": c["to"], "rendered_text": rendered})
            send_ts = _parse_iso_to_ts(args["send_at"]) if args.get("send_at") else None
            return self.wa_db.create_campaign(
                tenant_id=tenant_id,
                name=args["name"],
                audience_id=args["audience_id"],
                deliveries=deliveries,
                text=args.get("text"),
                media_url=args.get("media_url"),
                media_caption=args.get("media_caption"),
                media_type=args.get("media_type") or "image",
                on_missing_variable=on_missing,
                send_at_ts=send_ts,
                min_delay_sec=int(args.get("min_delay_sec") or 5),
                max_delay_sec=int(args.get("max_delay_sec") or 15),
            )
        if action == "pause":
            return self.wa_db.set_campaign_status(tenant_id, args["campaign_id"], "paused")
        if action == "resume":
            return self.wa_db.set_campaign_status(tenant_id, args["campaign_id"], "running")
        if action == "cancel":
            return self.wa_db.set_campaign_status(tenant_id, args["campaign_id"], "cancelled")
        raise ValueError(f"Action desconhecida em whatsapp_campaigns: '{action}'")

    async def _handle_webhooks(self, tenant_id: str, action: str, args: Dict[str, Any]) -> Any:
        if action == "list":
            rows = self.wa_db.list_webhooks(tenant_id)
            return {"total": len(rows), "webhooks": rows}
        if action == "create":
            wh = self.wa_db.create_webhook(
                tenant_id,
                url=args["url"],
                events=args.get("events") or ["*"],
                chat_ids=args.get("chat_ids"),
                headers=args.get("headers"),
                description=args.get("description") or "",
                include_status_and_channels=bool(args.get("include_status_and_channels", False)),
            )
            if args.get("test"):
                wh["test_result"] = await send_test_webhook(self.wa_db, tenant_id, wh["webhook_id"])
            return wh
        if action == "get":
            wh = self.wa_db.get_webhook(tenant_id, args["webhook_id"])
            if not wh:
                raise ValueError(f"Webhook '{args['webhook_id']}' não encontrado.")
            return wh
        if action == "update":
            wh = self.wa_db.update_webhook(tenant_id, args["webhook_id"], args)
            if not wh:
                raise ValueError(f"Webhook '{args['webhook_id']}' não encontrado.")
            return wh
        if action == "delete":
            return {"deleted": self.wa_db.delete_webhook(tenant_id, args["webhook_id"])}
        if action == "test":
            return await send_test_webhook(self.wa_db, tenant_id, args["webhook_id"])
        raise ValueError(f"Action desconhecida em whatsapp_webhooks: '{action}'")

    def _handle_tasks(self, tenant_id: str, action: str, args: Dict[str, Any]) -> Any:
        if action == "list_boards":
            boards = self.wa_db.list_boards(tenant_id, limit=int(args.get("limit") or 50), offset=int(args.get("offset") or 0))
            return {"total": len(boards), "data": boards}
        if action == "create_board":
            return self.wa_db.create_board(tenant_id, args["name"])
        if action == "get_board":
            b = self.wa_db.get_board(tenant_id, args["board_id"])
            if not b:
                raise ValueError(f"Quadro '{args['board_id']}' não encontrado.")
            return b
        if action == "list_tasks":
            return self.wa_db.list_tasks(
                tenant_id,
                board_id=args.get("board_id"),
                status=args.get("status"),
                limit=int(args.get("limit") or 50),
                offset=int(args.get("offset") or 0),
            )
        if action == "create_task":
            return self.wa_db.create_task(
                tenant_id,
                text=args["text"],
                board_id=args.get("board_id"),
                status=args.get("status") or "A Fazer",
                priority=args.get("priority") or "Média",
                due_date=args.get("due_date"),
                cells=args.get("cells"),
                source=args.get("source"),
                allow_duplicate=bool(args.get("allow_duplicate", False)),
            )
        if action == "update_task":
            t = self.wa_db.update_task(
                tenant_id,
                board_id=args["board_id"],
                task_id=args["task_id"],
                text=args.get("text"),
                status=args.get("status"),
                priority=args.get("priority"),
                due_date=args.get("due_date"),
                cells=args.get("cells"),
                deleted=args.get("deleted"),
                note=args.get("note"),
            )
            if not t:
                raise ValueError(f"Tarefa '{args['task_id']}' não encontrada.")
            return t
        raise ValueError(f"Action desconhecida em whatsapp_tasks: '{action}'")
