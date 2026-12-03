"""
Cliente HTTP do Pipedrive (API v2 + API v1).

Suporta dois modos de autenticação por tenant:
1. API Token pessoal (header `x-api-token`) — configuração instantânea sem fluxo OAuth.
   Fallback global via `.env` para o tenant `default`: `PIPEDRIVE_API_TOKEN` e `PIPEDRIVE_API_DOMAIN`.
2. OAuth 2.0 (`https://oauth.pipedrive.com/oauth/authorize` e `/oauth/token` com Basic Auth) —
   com renovação automática via `refresh_token` protegida por `asyncio.Lock` por tenant e suporte
   ao `api_domain` retornado pelo Pipedrive.

Retentativas:
- 401 (modo OAuth): renova o token e repete uma vez.
- 429 e 5xx: backoff exponencial (1 s, 2 s, 4 s).
"""

import os
import time
import base64
import asyncio
import logging
from typing import Any, Dict, Optional, Tuple

import httpx

from storage import StorageManager

logger = logging.getLogger("mcp-proxy.pipedrive")

PIPEDRIVE_DEFAULT_DOMAIN = os.getenv("PIPEDRIVE_API_DOMAIN", "https://api.pipedrive.com").strip().rstrip("/")
PIPEDRIVE_OAUTH_BASE = "https://oauth.pipedrive.com"
PIPEDRIVE_AUTH_URL = f"{PIPEDRIVE_OAUTH_BASE}/oauth/authorize"
PIPEDRIVE_TOKEN_URL = f"{PIPEDRIVE_OAUTH_BASE}/oauth/token"
EXPIRY_MARGIN = 300  # renova 5 min antes de expirar
BACKOFF_DELAYS = (1, 2, 4)


class PipedriveError(Exception):
    pass


def normalize_api_domain(raw_domain: Optional[str]) -> str:
    """Normaliza o domínio da conta Pipedrive para `https://...` sem barra final."""
    dom = (raw_domain or "").strip().rstrip("/")
    if not dom:
        return PIPEDRIVE_DEFAULT_DOMAIN
    if not dom.startswith("http://") and not dom.startswith("https://"):
        if "." not in dom:
            dom = f"{dom}.pipedrive.com"
        dom = f"https://{dom}"
    return dom.rstrip("/")


def resolve_oauth_credentials(
    storage: StorageManager,
    tenant: str,
) -> Tuple[str, str]:
    """Retorna (client_id, client_secret) priorizando o cadastro do tenant e caindo para .env."""
    saved = storage.load_tokens("pipedrive", tenant) or {}
    client_id = (saved.get("client_id") or os.getenv("PIPEDRIVE_CLIENT_ID", "")).strip()
    client_secret = (saved.get("client_secret") or os.getenv("PIPEDRIVE_CLIENT_SECRET", "")).strip()
    return client_id, client_secret


async def validate_api_token(api_token: str, api_domain: Optional[str] = None) -> Dict[str, Any]:
    """Valida um API Token do Pipedrive chamando GET /api/v1/users/me."""
    token_clean = (api_token or "").strip()
    if not token_clean:
        raise PipedriveError("Informe o API Token do Pipedrive.")

    base_url = normalize_api_domain(api_domain)
    headers = {
        "x-api-token": token_clean,
        "Accept": "application/json",
    }

    async with httpx.AsyncClient(timeout=20.0) as http:
        resp = await http.get(f"{base_url}/api/v1/users/me", headers=headers)

    if resp.status_code in (401, 403):
        raise PipedriveError(f"Pipedrive rejeitou o API Token (HTTP {resp.status_code}). Verifique o token gerado em Configurações > Preferências pessoais > API.")
    if resp.status_code >= 400:
        raise PipedriveError(f"Erro ao validar API Token no Pipedrive (HTTP {resp.status_code}): {resp.text[:300]}")

    payload = resp.json() if resp.content else {}
    if not isinstance(payload, dict) or not payload.get("success"):
        raise PipedriveError(f"Pipedrive retornou erro na validação: {payload}")

    user_data = payload.get("data") or {}
    company_domain = (user_data.get("company_domain") or "").strip()
    resolved_domain = (
        normalize_api_domain(api_domain)
        if (api_domain or "").strip()
        else (f"https://{company_domain}.pipedrive.com" if company_domain else PIPEDRIVE_DEFAULT_DOMAIN)
    )

    return {
        "valid": True,
        "user_id": user_data.get("id"),
        "user_name": user_data.get("name", ""),
        "email": user_data.get("email", ""),
        "company_name": user_data.get("company_name", ""),
        "company_domain": company_domain,
        "api_domain": resolved_domain,
    }


async def refresh_oauth_token(
    client_id: str,
    client_secret: str,
    refresh_token_str: str,
) -> Dict[str, Any]:
    """Renova o access_token OAuth 2.0 do Pipedrive via Basic Auth."""
    creds_b64 = base64.b64encode(f"{client_id}:{client_secret}".encode("utf-8")).decode("utf-8")
    headers = {
        "Authorization": f"Basic {creds_b64}",
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json",
    }
    data = {
        "grant_type": "refresh_token",
        "refresh_token": refresh_token_str,
    }
    async with httpx.AsyncClient(timeout=20.0) as http:
        resp = await http.post(PIPEDRIVE_TOKEN_URL, data=data, headers=headers)

    if resp.status_code >= 400:
        raise PipedriveError(f"Falha ao renovar token OAuth Pipedrive ({resp.status_code}): {resp.text[:400]}")
    body = resp.json()
    if not body.get("access_token"):
        raise PipedriveError(f"Pipedrive não retornou access_token no refresh: {body}")
    return body


class PipedriveClient:
    def __init__(self, storage: StorageManager):
        self.storage = storage
        self._locks: Dict[str, asyncio.Lock] = {}

    def load_credentials(self, tenant: str) -> Dict[str, Any]:
        t_lower = tenant.lower()
        creds = dict(self.storage.load_tokens("pipedrive", t_lower) or {})

        if t_lower == "default":
            if not creds.get("api_token") and os.getenv("PIPEDRIVE_API_TOKEN", "").strip():
                creds["api_token"] = os.getenv("PIPEDRIVE_API_TOKEN", "").strip()
            if not creds.get("api_domain") and os.getenv("PIPEDRIVE_API_DOMAIN", "").strip():
                creds["api_domain"] = normalize_api_domain(os.getenv("PIPEDRIVE_API_DOMAIN"))

        cid, csec = resolve_oauth_credentials(self.storage, t_lower)
        if cid:
            creds["client_id"] = cid
        if csec:
            creds["client_secret"] = csec
        return creds

    async def _resolve_auth(self, tenant: str, force_refresh: bool = False) -> Tuple[Dict[str, str], str, bool]:
        """Retorna (headers, base_domain, is_oauth)."""
        t_lower = tenant.lower()
        creds = self.load_credentials(t_lower)
        api_token = (creds.get("api_token") or "").strip()

        if api_token:
            base_domain = normalize_api_domain(creds.get("api_domain"))
            return {"x-api-token": api_token, "Accept": "application/json"}, base_domain, False

        lock = self._locks.setdefault(t_lower, asyncio.Lock())
        async with lock:
            creds = self.load_credentials(t_lower)
            access_token = (creds.get("access_token") or "").strip()
            ref_token = (creds.get("refresh_token") or "").strip()
            exp = creds.get("expires_at") or 0

            if not access_token and not ref_token:
                raise PipedriveError(
                    f"Pipedrive não conectado para o tenant '{tenant}'. "
                    "Informe o API Token ou conecte via OAuth no painel."
                )

            needs_refresh = force_refresh or not access_token or (exp > 0 and exp - EXPIRY_MARGIN <= time.time())
            if needs_refresh:
                cid = (creds.get("client_id") or "").strip()
                csec = (creds.get("client_secret") or "").strip()
                if not ref_token:
                    if access_token and not force_refresh:
                        return (
                            {"Authorization": f"Bearer {access_token}", "Accept": "application/json"},
                            normalize_api_domain(creds.get("api_domain")),
                            True,
                        )
                    raise PipedriveError(
                        f"Token OAuth Pipedrive expirado e sem refresh_token para '{tenant}'. Reconecte no painel."
                    )
                if not cid or not csec:
                    raise PipedriveError(
                        f"client_id e client_secret do Pipedrive não configurados para '{tenant}' "
                        "(configure no painel ou defina PIPEDRIVE_CLIENT_ID e PIPEDRIVE_CLIENT_SECRET no .env)."
                    )
                logger.info(f"[Pipedrive] Renovando token OAuth para o tenant '{tenant}'...")
                new_data = await refresh_oauth_token(cid, csec, ref_token)
                creds["access_token"] = new_data["access_token"]
                if new_data.get("refresh_token"):
                    creds["refresh_token"] = new_data["refresh_token"]
                if new_data.get("api_domain"):
                    creds["api_domain"] = normalize_api_domain(new_data["api_domain"])
                creds["expires_at"] = int(time.time()) + int(new_data.get("expires_in", 3600))
                creds["refreshed_at"] = int(time.time())
                self.storage.save_tokens("pipedrive", t_lower, creds)
                access_token = creds["access_token"]

            base_domain = normalize_api_domain(creds.get("api_domain"))
            return {"Authorization": f"Bearer {access_token}", "Accept": "application/json"}, base_domain, True

    async def request(
        self,
        tenant: str,
        method: str,
        path: str,
        query: Optional[Dict[str, Any]] = None,
        body: Optional[Any] = None,
    ) -> Any:
        method_upper = method.upper()
        clean_path = "/" + path.lstrip("/")
        if not clean_path.startswith("/api/") and not clean_path.startswith("/v1/"):
            clean_path = "/api/v2" + clean_path

        params = {k: v for k, v in (query or {}).items() if v is not None}

        refreshed_after_401 = False
        last_resp: Optional[httpx.Response] = None

        for attempt in range(len(BACKOFF_DELAYS) + 2):
            headers, base_domain, is_oauth = await self._resolve_auth(tenant, force_refresh=False)
            url = f"{base_domain}{clean_path}"

            async with httpx.AsyncClient(timeout=60.0) as http:
                resp = await http.request(
                    method_upper,
                    url,
                    params=params or None,
                    json=body if body not in (None, {}) else None,
                    headers=headers,
                )
            last_resp = resp

            if resp.status_code == 401 and is_oauth and not refreshed_after_401:
                refreshed_after_401 = True
                logger.info(f"[Pipedrive] 401 em {method_upper} {clean_path}; renovando token OAuth e repetindo.")
                await self._resolve_auth(tenant, force_refresh=True)
                continue

            if (resp.status_code == 429 or resp.status_code >= 500) and attempt < len(BACKOFF_DELAYS):
                delay = BACKOFF_DELAYS[attempt]
                logger.warning(f"[Pipedrive] HTTP {resp.status_code} em {method_upper} {clean_path}; aguardando {delay}s.")
                await asyncio.sleep(delay)
                continue
            break

        assert last_resp is not None
        if last_resp.status_code >= 400:
            raise PipedriveError(f"{method_upper} {clean_path} -> HTTP {last_resp.status_code}: {last_resp.text[:500]}")
        if not last_resp.content:
            return {"status": last_resp.status_code}
        try:
            return last_resp.json()
        except Exception:
            return {"status": last_resp.status_code, "text": last_resp.text[:2000]}
