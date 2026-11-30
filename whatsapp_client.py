"""
Cliente HTTP da Evolution API v2 para o WhatsApp MCP.

Conecta a uma instância da Evolution API v2 (externa ou local) com suporte multi-tenant:
- Credenciais por tenant em `storage.load_tokens("whatsapp", tenant)`:
    `evolution_url`, `evolution_api_key`, `instance_name`
- Fallback global via `.env`:
    `EVOLUTION_API_URL`, `EVOLUTION_API_KEY`, `EVOLUTION_INSTANCE` (para o tenant `default`).
"""

import os
import re
import logging
import urllib.parse
from typing import Any, Dict, List, Optional, Tuple

import httpx

from storage import StorageManager

logger = logging.getLogger("mcp-proxy.whatsapp")


class WhatsAppError(Exception):
    pass


def normalize_recipient(to: str) -> str:
    """Normaliza telefone (+5511...) ou chat_id (@c.us, @s.whatsapp.net, @g.us, @newsletter)."""
    raw = (to or "").strip()
    if not raw:
        raise WhatsAppError("Destinatário 'to' / 'chat_id' vazio.")
    if "@" in raw:
        if raw.endswith("@c.us"):
            return raw[:-5] + "@s.whatsapp.net"
        return raw
    digits = re.sub(r"\D+", "", raw)
    if not digits:
        raise WhatsAppError(f"Número inválido: '{to}'. Informe no formato internacional (ex.: +5511999999999) ou chat_id.")
    return digits


def to_remote_jid(to: str) -> str:
    """Garante formato JID completo para buscas em chats/mensagens."""
    norm = normalize_recipient(to)
    if "@" in norm:
        return norm
    return f"{norm}@s.whatsapp.net"


def resolve_evolution_config(storage: StorageManager, tenant: str) -> Tuple[str, str, str]:
    """Retorna (base_url, api_key, instance_name) para o tenant."""
    saved = storage.load_tokens("whatsapp", tenant) or {}
    base_url = (saved.get("evolution_url") or os.getenv("EVOLUTION_API_URL", "")).strip().rstrip("/")
    api_key = (saved.get("evolution_api_key") or os.getenv("EVOLUTION_API_KEY", "")).strip()
    instance = (saved.get("instance_name") or (os.getenv("EVOLUTION_INSTANCE", "") if tenant == "default" else "")).strip()
    return base_url, api_key, instance


async def validate_evolution_credentials(base_url: str, api_key: str, instance_name: str) -> Dict[str, Any]:
    """Valida a conexão com a Evolution API v2 e retorna o estado da instância."""
    url_clean = (base_url or "").strip().rstrip("/")
    key_clean = (api_key or "").strip()
    inst_clean = (instance_name or "").strip()
    if not url_clean or not key_clean or not inst_clean:
        raise WhatsAppError("Informe URL da Evolution API, API Key e Nome da Instância.")

    encoded_inst = urllib.parse.quote(inst_clean, safe="")
    headers = {"apikey": key_clean, "Accept": "application/json"}

    async with httpx.AsyncClient(timeout=20.0) as http:
        resp = await http.get(f"{url_clean}/instance/connectionState/{encoded_inst}", headers=headers)

    if resp.status_code in (401, 403):
        raise WhatsAppError(f"Evolution API rejeitou a API Key (HTTP {resp.status_code}).")
    if resp.status_code == 404:
        raise WhatsAppError(
            f"Instância '{inst_clean}' não encontrada na Evolution API ({url_clean}). "
            "Verifique o nome exato da instância ou crie-a na Evolution API."
        )
    if resp.status_code >= 400:
        raise WhatsAppError(f"Erro ao validar Evolution API (HTTP {resp.status_code}): {resp.text[:300]}")

    data = resp.json() if resp.content else {}
    state = (
        data.get("instance", {}).get("state")
        if isinstance(data, dict) and isinstance(data.get("instance"), dict)
        else data.get("state", "unknown") if isinstance(data, dict) else "unknown"
    )
    return {"valid": True, "state": state, "connected": state == "open", "raw": data}


class EvolutionWhatsAppClient:
    def __init__(self, storage: StorageManager):
        self.storage = storage

    def _get_config(self, tenant: str) -> Tuple[str, str, str]:
        base_url, api_key, instance = resolve_evolution_config(self.storage, tenant)
        if not base_url or not api_key or not instance:
            raise WhatsAppError(
                f"WhatsApp (Evolution API) não configurado para o tenant '{tenant}'. "
                "Cadastre a URL da Evolution API, API Key e Nome da Instância no painel."
            )
        return base_url, api_key, instance

    async def _request(
        self,
        tenant: str,
        method: str,
        path_template: str,
        body: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
        timeout: float = 45.0,
    ) -> Any:
        base_url, api_key, instance = self._get_config(tenant)
        encoded_inst = urllib.parse.quote(instance, safe="")
        path = path_template.replace("{instance}", encoded_inst)
        url = f"{base_url}/{path.lstrip('/')}"
        headers = {"apikey": api_key, "Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json"

        async with httpx.AsyncClient(timeout=timeout) as http:
            resp = await http.request(method.upper(), url, json=body, params=params, headers=headers)

        if resp.status_code in (401, 403):
            raise WhatsAppError(f"Não autorizado na Evolution API (HTTP {resp.status_code}). Verifique a API Key.")
        if resp.status_code >= 400:
            raise WhatsAppError(f"Evolution API {method.upper()} /{path.lstrip('/')} -> HTTP {resp.status_code}: {resp.text[:500]}")
        if not resp.content:
            return {"status": resp.status_code}
        try:
            return resp.json()
        except Exception:
            return {"status": resp.status_code, "text": resp.text[:2000]}

    # ---------- Engine / Sessão ----------
    async def get_status(self, tenant: str) -> Dict[str, Any]:
        data = await self._request(tenant, "GET", "/instance/connectionState/{instance}")
        state = (
            data.get("instance", {}).get("state")
            if isinstance(data, dict) and isinstance(data.get("instance"), dict)
            else data.get("state", "unknown") if isinstance(data, dict) else "unknown"
        )
        return {
            "connected": state == "open",
            "state": state,
            "raw": data,
        }

    async def get_qr(self, tenant: str) -> Dict[str, Any]:
        return await self._request(tenant, "GET", "/instance/connect/{instance}")

    async def restart(self, tenant: str) -> Any:
        try:
            return await self._request(tenant, "PUT", "/instance/restart/{instance}")
        except WhatsAppError:
            return await self._request(tenant, "POST", "/instance/restart/{instance}")

    async def logout(self, tenant: str) -> Any:
        return await self._request(tenant, "DELETE", "/instance/logout/{instance}")

    # ---------- Chats Read ----------
    async def find_chats(self, tenant: str, where: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        data = await self._request(tenant, "POST", "/chat/findChats/{instance}", body={"where": where or {}})
        return data if isinstance(data, list) else data.get("chats", data.get("records", [])) if isinstance(data, dict) else []

    async def find_messages(
        self,
        tenant: str,
        remote_jid: Optional[str] = None,
        limit: int = 50,
        page: int = 1,
        where_extra: Optional[Dict[str, Any]] = None,
    ) -> Any:
        where: Dict[str, Any] = dict(where_extra or {})
        if remote_jid:
            where["key"] = {"remoteJid": to_remote_jid(remote_jid)}
        body = {"where": where, "page": page, "offset": limit}
        return await self._request(tenant, "POST", "/chat/findMessages/{instance}", body=body)

    async def get_media_base64(self, tenant: str, message_id: str, convert_to_mp4: bool = False) -> Any:
        body = {"message": {"key": {"id": message_id}}, "convertToMp4": convert_to_mp4}
        return await self._request(tenant, "POST", "/chat/getBase64FromMediaMessage/{instance}", body=body)

    # ---------- Chats Write ----------
    async def send_text(self, tenant: str, to: str, text: str, delay_ms: int = 0) -> Any:
        body: Dict[str, Any] = {"number": normalize_recipient(to), "text": text}
        if delay_ms > 0:
            body["delay"] = delay_ms
        return await self._request(tenant, "POST", "/message/sendText/{instance}", body=body)

    async def send_media(
        self,
        tenant: str,
        to: str,
        media: str,
        mediatype: str = "image",
        mimetype: Optional[str] = None,
        caption: Optional[str] = None,
        filename: Optional[str] = None,
    ) -> Any:
        body: Dict[str, Any] = {
            "number": normalize_recipient(to),
            "mediatype": mediatype,
            "media": media,
        }
        if mimetype:
            body["mimetype"] = mimetype
        if caption:
            body["caption"] = caption
        if filename:
            body["fileName"] = filename
        return await self._request(tenant, "POST", "/message/sendMedia/{instance}", body=body)

    async def send_poll(
        self,
        tenant: str,
        to: str,
        question: str,
        options: List[str],
        selectable_count: int = 1,
    ) -> Any:
        body = {
            "number": normalize_recipient(to),
            "name": question,
            "values": options,
            "selectableCount": selectable_count,
        }
        return await self._request(tenant, "POST", "/message/sendPoll/{instance}", body=body)

    async def send_reaction(self, tenant: str, remote_jid: str, message_id: str, emoji: str, from_me: bool = False) -> Any:
        body = {
            "key": {"remoteJid": to_remote_jid(remote_jid), "fromMe": from_me, "id": message_id},
            "reaction": emoji,
        }
        return await self._request(tenant, "POST", "/message/sendReaction/{instance}", body=body)

    async def mark_read(self, tenant: str, remote_jid: str, message_ids: Optional[List[str]] = None) -> Any:
        jid = to_remote_jid(remote_jid)
        read_msgs = [{"remoteJid": jid, "fromMe": False, "id": mid} for mid in (message_ids or [])]
        if not read_msgs:
            # Busca última mensagem não lida para marcar
            msgs = await self.find_messages(tenant, remote_jid=jid, limit=5)
            records = msgs.get("messages", {}).get("records", []) if isinstance(msgs, dict) else (msgs if isinstance(msgs, list) else [])
            for m in records:
                key = m.get("key") if isinstance(m, dict) else None
                if isinstance(key, dict) and key.get("id"):
                    read_msgs.append({"remoteJid": key.get("remoteJid", jid), "fromMe": bool(key.get("fromMe", False)), "id": key["id"]})
        body = {"readMessages": read_msgs}
        return await self._request(tenant, "POST", "/chat/markMessageAsRead/{instance}", body=body)

    async def archive_chat(self, tenant: str, remote_jid: str, archive: bool = True) -> Any:
        jid = to_remote_jid(remote_jid)
        body = {"lastMessage": {"key": {"remoteJid": jid, "fromMe": False, "id": ""}}, "chat": jid, "archive": archive}
        return await self._request(tenant, "POST", "/chat/archiveChat/{instance}", body=body)

    # ---------- Contacts & Utils ----------
    async def find_contacts(self, tenant: str, where: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        data = await self._request(tenant, "POST", "/chat/findContacts/{instance}", body={"where": where or {}})
        return data if isinstance(data, list) else data.get("contacts", []) if isinstance(data, dict) else []

    async def fetch_profile_picture(self, tenant: str, number_or_jid: str) -> Any:
        body = {"number": normalize_recipient(number_or_jid)}
        return await self._request(tenant, "POST", "/chat/fetchProfilePictureUrl/{instance}", body=body)

    async def validate_numbers(self, tenant: str, numbers: List[str]) -> Any:
        cleaned = [normalize_recipient(n) for n in numbers]
        return await self._request(tenant, "POST", "/chat/whatsappNumbers/{instance}", body={"numbers": cleaned})

    # ---------- Groups ----------
    async def fetch_all_groups(self, tenant: str, get_participants: bool = True) -> List[Dict[str, Any]]:
        data = await self._request(
            tenant,
            "GET",
            "/group/fetchAllGroups/{instance}",
            params={"getParticipants": "true" if get_participants else "false"},
        )
        return data if isinstance(data, list) else data.get("groups", []) if isinstance(data, dict) else []

    async def find_group_info(self, tenant: str, group_jid: str) -> Any:
        return await self._request(
            tenant,
            "GET",
            "/group/findGroupInfos/{instance}",
            params={"groupJid": to_remote_jid(group_jid)},
        )

    async def create_group(self, tenant: str, subject: str, participants: List[str], description: Optional[str] = None) -> Any:
        body: Dict[str, Any] = {
            "subject": subject,
            "participants": [normalize_recipient(p) for p in participants],
        }
        if description:
            body["description"] = description
        return await self._request(tenant, "POST", "/group/create/{instance}", body=body)

    async def update_group_subject(self, tenant: str, group_jid: str, subject: str) -> Any:
        return await self._request(
            tenant,
            "POST",
            "/group/updateGroupSubject/{instance}",
            params={"groupJid": to_remote_jid(group_jid)},
            body={"subject": subject},
        )

    async def update_group_description(self, tenant: str, group_jid: str, description: str) -> Any:
        return await self._request(
            tenant,
            "POST",
            "/group/updateGroupDescription/{instance}",
            params={"groupJid": to_remote_jid(group_jid)},
            body={"description": description},
        )

    async def update_group_setting(self, tenant: str, group_jid: str, action: str) -> Any:
        # action: announcement | not_announcement | locked | unlocked
        return await self._request(
            tenant,
            "POST",
            "/group/updateSetting/{instance}",
            params={"groupJid": to_remote_jid(group_jid)},
            body={"action": action},
        )

    async def leave_group(self, tenant: str, group_jid: str) -> Any:
        return await self._request(
            tenant,
            "DELETE",
            "/group/leaveGroup/{instance}",
            params={"groupJid": to_remote_jid(group_jid)},
        )

    async def update_group_picture(self, tenant: str, group_jid: str, image: str) -> Any:
        return await self._request(
            tenant,
            "POST",
            "/group/updateGroupPicture/{instance}",
            params={"groupJid": to_remote_jid(group_jid)},
            body={"image": image},
        )
