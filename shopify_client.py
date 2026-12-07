"""
Cliente HTTP/GraphQL da Shopify Admin API com suporte a versionamento trimestral.

Documentação oficial de versionamento: https://shopify.dev/docs/api/usage/versioning
Versões estáveis seguem o formato `YYYY-MM` (01, 04, 07, 10 — ex.: `2026-10`).

Suporta dois modos de autenticação por tenant:
1. Admin API Access Token estático (`shpat_...`) — enviado no header `X-Shopify-Access-Token`.
2. Client Credentials Grant (`client_id` + `client_secret` do Shopify Dev Dashboard) —
   solicita automaticamente tokens de 24h (`shpca_...`) via
   `POST https://{shop}.myshopify.com/admin/oauth/access_token` (`grant_type=client_credentials`)
   e renova antes de expirar usando `asyncio.Lock` por tenant.

Retentativas:
- 401 (modo client_credentials): solicita novo token e repete uma vez.
- 429 e 5xx: backoff exponencial (1 s, 2 s, 4 s).
"""

import os
import re
import time
import asyncio
import logging
from typing import Any, Dict, Optional, Tuple

import httpx

from storage import StorageManager

logger = logging.getLogger("mcp-proxy.shopify")

DEFAULT_API_VERSION = os.getenv("SHOPIFY_API_VERSION", "2026-10").strip() or "2026-10"
EXPIRY_MARGIN = 300  # renova 5 min antes de expirar (tokens client_credentials duram 24h)
BACKOFF_DELAYS = (1, 2, 4)

_VERSION_RE = re.compile(r"^(20\d{2}-(01|04|07|10)|unstable|latest)$")


class ShopifyError(Exception):
    pass


def normalize_shop_domain(raw_shop: Optional[str]) -> str:
    """Normaliza o domínio da loja Shopify para `https://{loja}.myshopify.com`."""
    shop = (raw_shop or "").strip().lower()
    if not shop:
        return ""
    shop = re.sub(r"^https?://", "", shop).strip().rstrip("/")
    shop = shop.split("/")[0]
    if "." not in shop:
        shop = f"{shop}.myshopify.com"
    return f"https://{shop}"


def normalize_api_version(raw_version: Optional[str]) -> str:
    """Valida e normaliza a versão da API Shopify (ex.: `2026-10`, `2026-07`, `unstable`)."""
    ver = (raw_version or "").strip() or DEFAULT_API_VERSION
    if not _VERSION_RE.match(ver):
        raise ShopifyError(
            f"Versão da API Shopify inválida: '{ver}'. "
            "Use o formato trimestral YYYY-MM com mês 01, 04, 07 ou 10 (ex.: '2026-10', '2026-07') ou 'unstable'."
        )
    return ver


def to_gid(resource: str, raw_id: Any) -> str:
    """Converte ID numérico ou GID para o formato Global ID da Shopify (`gid://shopify/{Resource}/{id}`)."""
    s = str(raw_id).strip()
    if s.startswith("gid://"):
        return s
    return f"gid://shopify/{resource}/{s}"


async def request_client_credentials_token(
    shop_domain: str,
    client_id: str,
    client_secret: str,
) -> Dict[str, Any]:
    """Obtém access_token (24h) via Client Credentials Grant na loja Shopify."""
    base_url = normalize_shop_domain(shop_domain)
    if not base_url:
        raise ShopifyError("Informe o domínio da loja Shopify (ex.: minhaloja.myshopify.com).")
    if not client_id or not client_secret:
        raise ShopifyError("Informe Client ID e Client Secret do aplicativo Shopify.")

    url = f"{base_url}/admin/oauth/access_token"
    payload = {
        "client_id": client_id.strip(),
        "client_secret": client_secret.strip(),
        "grant_type": "client_credentials",
    }
    async with httpx.AsyncClient(timeout=20.0) as http:
        resp = await http.post(
            url,
            json=payload,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
        )

    if resp.status_code >= 400:
        raise ShopifyError(
            f"Falha ao obter token Shopify via client_credentials (HTTP {resp.status_code}): {resp.text[:400]}"
        )
    data = resp.json() if resp.content else {}
    if not data.get("access_token"):
        raise ShopifyError(f"Shopify não retornou access_token: {data}")
    return data


async def validate_shopify_credentials(
    shop_domain: str,
    access_token: str,
    api_version: Optional[str] = None,
) -> Dict[str, Any]:
    """Valida a conexão com a Shopify Admin GraphQL API consultando dados da loja."""
    base_url = normalize_shop_domain(shop_domain)
    if not base_url:
        raise ShopifyError("Informe o domínio da loja Shopify (ex.: minhaloja.myshopify.com).")
    token_clean = (access_token or "").strip()
    if not token_clean:
        raise ShopifyError("Access Token da Shopify ausente.")
    version = normalize_api_version(api_version)

    url = f"{base_url}/admin/api/{version}/graphql.json"
    query = """
    query {
      shop {
        id
        name
        myshopifyDomain
        email
        currencyCode
        plan {
          displayName
        }
      }
    }
    """
    headers = {
        "X-Shopify-Access-Token": token_clean,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    async with httpx.AsyncClient(timeout=20.0) as http:
        resp = await http.post(url, json={"query": query}, headers=headers)

    if resp.status_code in (401, 403):
        raise ShopifyError(f"Shopify rejeitou o token de acesso (HTTP {resp.status_code}). Verifique as credenciais e escopos.")
    if resp.status_code == 404:
        raise ShopifyError(
            f"Loja ou versão de API não encontrada em {url} (HTTP 404). "
            "Verifique o domínio `.myshopify.com` e a versão da API."
        )
    if resp.status_code >= 400:
        raise ShopifyError(f"Erro ao validar Shopify (HTTP {resp.status_code}): {resp.text[:400]}")

    body = resp.json() if resp.content else {}
    if body.get("errors"):
        raise ShopifyError(f"Erro GraphQL Shopify: {body['errors']}")

    shop = (body.get("data") or {}).get("shop") or {}
    return {
        "valid": True,
        "shop_name": shop.get("name", ""),
        "myshopify_domain": shop.get("myshopifyDomain", ""),
        "email": shop.get("email", ""),
        "currency_code": shop.get("currencyCode", ""),
        "plan": (shop.get("plan") or {}).get("displayName", ""),
        "api_version": version,
        "shop_url": base_url,
    }


class ShopifyClient:
    def __init__(self, storage: StorageManager):
        self.storage = storage
        self._locks: Dict[str, asyncio.Lock] = {}

    def load_credentials(self, tenant: str) -> Dict[str, Any]:
        t_lower = tenant.lower()
        creds = dict(self.storage.load_tokens("shopify", t_lower) or {})

        if t_lower == "default":
            if not creds.get("shop_domain") and os.getenv("SHOPIFY_SHOP_DOMAIN", "").strip():
                creds["shop_domain"] = normalize_shop_domain(os.getenv("SHOPIFY_SHOP_DOMAIN"))
            if not creds.get("access_token") and os.getenv("SHOPIFY_ACCESS_TOKEN", "").strip():
                creds["access_token"] = os.getenv("SHOPIFY_ACCESS_TOKEN", "").strip()
            if not creds.get("client_id") and os.getenv("SHOPIFY_CLIENT_ID", "").strip():
                creds["client_id"] = os.getenv("SHOPIFY_CLIENT_ID", "").strip()
            if not creds.get("client_secret") and os.getenv("SHOPIFY_CLIENT_SECRET", "").strip():
                creds["client_secret"] = os.getenv("SHOPIFY_CLIENT_SECRET", "").strip()
            if not creds.get("api_version") and os.getenv("SHOPIFY_API_VERSION", "").strip():
                creds["api_version"] = os.getenv("SHOPIFY_API_VERSION", "").strip()

        return creds

    async def _resolve_auth(
        self,
        tenant: str,
        force_refresh: bool = False,
    ) -> Tuple[str, str, str, bool]:
        """Retorna (shop_url, access_token, api_version, can_refresh)."""
        t_lower = tenant.lower()
        lock = self._locks.setdefault(t_lower, asyncio.Lock())
        async with lock:
            creds = self.load_credentials(t_lower)
            shop_url = normalize_shop_domain(creds.get("shop_domain"))
            if not shop_url:
                raise ShopifyError(
                    f"Shopify não configurado para o tenant '{tenant}'. "
                    "Informe o domínio da loja e o Access Token (ou Client ID/Secret) no painel."
                )

            api_version = normalize_api_version(creds.get("api_version"))
            token = (creds.get("access_token") or "").strip()
            cid = (creds.get("client_id") or "").strip()
            csec = (creds.get("client_secret") or "").strip()
            can_refresh = bool(cid and csec)
            exp = creds.get("expires_at") or 0

            needs_refresh = can_refresh and (
                force_refresh or not token or (exp > 0 and exp - EXPIRY_MARGIN <= time.time())
            )
            if needs_refresh:
                logger.info(f"[Shopify] Solicitando novo token client_credentials para '{tenant}'...")
                new_data = await request_client_credentials_token(shop_url, cid, csec)
                creds["access_token"] = new_data["access_token"]
                if new_data.get("scope"):
                    creds["scope"] = new_data["scope"]
                creds["expires_at"] = int(time.time()) + int(new_data.get("expires_in", 86399))
                creds["refreshed_at"] = int(time.time())
                self.storage.save_tokens("shopify", t_lower, creds)
                token = creds["access_token"]

            if not token:
                raise ShopifyError(
                    f"Shopify sem token ativo para o tenant '{tenant}'. "
                    "Configure o Admin API Access Token ou Client ID/Secret no painel."
                )

            return shop_url, token, api_version, can_refresh

    async def graphql(
        self,
        tenant: str,
        query: str,
        variables: Optional[Dict[str, Any]] = None,
        api_version: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Executa uma query ou mutation na Shopify Admin GraphQL API."""
        refreshed_after_401 = False
        last_resp: Optional[httpx.Response] = None

        for attempt in range(len(BACKOFF_DELAYS) + 2):
            shop_url, token, default_ver, can_refresh = await self._resolve_auth(tenant, force_refresh=False)
            ver = normalize_api_version(api_version) if api_version else default_ver
            url = f"{shop_url}/admin/api/{ver}/graphql.json"
            headers = {
                "X-Shopify-Access-Token": token,
                "Content-Type": "application/json",
                "Accept": "application/json",
            }
            payload: Dict[str, Any] = {"query": query}
            if variables is not None:
                payload["variables"] = variables

            async with httpx.AsyncClient(timeout=60.0) as http:
                resp = await http.post(url, json=payload, headers=headers)
            last_resp = resp

            if resp.status_code == 401 and can_refresh and not refreshed_after_401:
                refreshed_after_401 = True
                logger.info(f"[Shopify] 401 em GraphQL ({tenant}); renovando token e repetindo.")
                await self._resolve_auth(tenant, force_refresh=True)
                continue

            if (resp.status_code == 429 or resp.status_code >= 500) and attempt < len(BACKOFF_DELAYS):
                delay = BACKOFF_DELAYS[attempt]
                logger.warning(f"[Shopify] HTTP {resp.status_code} em GraphQL ({tenant}); aguardando {delay}s.")
                await asyncio.sleep(delay)
                continue
            break

        assert last_resp is not None
        if last_resp.status_code >= 400:
            raise ShopifyError(f"GraphQL HTTP {last_resp.status_code}: {last_resp.text[:500]}")

        body = last_resp.json() if last_resp.content else {}
        if body.get("errors"):
            # Se for throttling do GraphQL, retorna mensagem clara
            raise ShopifyError(f"Erro GraphQL Shopify: {body['errors']}")
        return body

    async def rest_request(
        self,
        tenant: str,
        method: str,
        path: str,
        query: Optional[Dict[str, Any]] = None,
        body: Optional[Any] = None,
        api_version: Optional[str] = None,
    ) -> Any:
        """Executa uma chamada REST na Shopify Admin API (útil para endpoints legados/específicos)."""
        method_upper = method.upper()
        clean_path = "/" + path.lstrip("/")
        params = {k: v for k, v in (query or {}).items() if v is not None}

        refreshed_after_401 = False
        last_resp: Optional[httpx.Response] = None

        for attempt in range(len(BACKOFF_DELAYS) + 2):
            shop_url, token, default_ver, can_refresh = await self._resolve_auth(tenant, force_refresh=False)
            ver = normalize_api_version(api_version) if api_version else default_ver
            if clean_path.startswith("/admin/"):
                url = f"{shop_url}{clean_path}"
            else:
                url = f"{shop_url}/admin/api/{ver}{clean_path}"

            headers = {
                "X-Shopify-Access-Token": token,
                "Accept": "application/json",
            }
            async with httpx.AsyncClient(timeout=60.0) as http:
                resp = await http.request(
                    method_upper,
                    url,
                    params=params or None,
                    json=body if body not in (None, {}) else None,
                    headers=headers,
                )
            last_resp = resp

            if resp.status_code == 401 and can_refresh and not refreshed_after_401:
                refreshed_after_401 = True
                logger.info(f"[Shopify] 401 em {method_upper} {clean_path}; renovando token e repetindo.")
                await self._resolve_auth(tenant, force_refresh=True)
                continue

            if (resp.status_code == 429 or resp.status_code >= 500) and attempt < len(BACKOFF_DELAYS):
                delay = BACKOFF_DELAYS[attempt]
                logger.warning(f"[Shopify] HTTP {resp.status_code} em {method_upper} {clean_path}; aguardando {delay}s.")
                await asyncio.sleep(delay)
                continue
            break

        assert last_resp is not None
        if last_resp.status_code >= 400:
            raise ShopifyError(f"{method_upper} {clean_path} -> HTTP {last_resp.status_code}: {last_resp.text[:500]}")
        if not last_resp.content:
            return {"status": last_resp.status_code}
        try:
            return last_resp.json()
        except Exception:
            return {"status": last_resp.status_code, "text": last_resp.text[:2000]}
