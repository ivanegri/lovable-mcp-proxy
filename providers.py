import os
import json
import base64
import hashlib
import secrets
import urllib.parse
import urllib.request
import urllib.error
import logging
from typing import Optional, Dict, Any, Tuple, List

logger = logging.getLogger("mcp-proxy.providers")

LOVABLE_RAW_URL = os.getenv("LOVABLE_MCP_URL") or os.getenv("LOVABLE_SSE_URL") or "https://mcp.lovable.dev"
if LOVABLE_RAW_URL.endswith("/sse"):
    LOVABLE_MCP_URL = LOVABLE_RAW_URL[:-4]
else:
    LOVABLE_MCP_URL = LOVABLE_RAW_URL

USCREEN_RAW_URL = os.getenv("USCREEN_MCP_URL") or os.getenv("USCREEN_SSE_URL") or "https://app.uscreen.tv/mcp"
if USCREEN_RAW_URL.endswith("/sse"):
    USCREEN_MCP_URL = USCREEN_RAW_URL[:-4]
else:
    USCREEN_MCP_URL = USCREEN_RAW_URL


class OAuthProvider:
    def __init__(
        self,
        service_id: str,
        name: str,
        mcp_url: str,
        registration_endpoint: str,
        authorization_endpoint: str,
        token_endpoint: str,
        scopes: str,
        token_auth_method: str = "client_secret_basic",
        resource: Optional[str] = None,
        default_grant_types: Optional[list] = None,
        supports_cimd: bool = False
    ):
        self.service_id = service_id
        self.name = name
        self.mcp_url = mcp_url
        self.registration_endpoint = registration_endpoint
        self.authorization_endpoint = authorization_endpoint
        self.token_endpoint = token_endpoint
        self.scopes = scopes
        self.token_auth_method = token_auth_method
        self.resource = resource
        self.default_grant_types = default_grant_types or ["authorization_code", "refresh_token"]
        # Client ID Metadata Document: client_id = URL https de um JSON hospedado por nós
        self.supports_cimd = supports_cimd


PROVIDERS: Dict[str, OAuthProvider] = {
    "lovable": OAuthProvider(
        service_id="lovable",
        name="Lovable",
        mcp_url=LOVABLE_MCP_URL,
        registration_endpoint=os.getenv("LOVABLE_REGISTRATION_ENDPOINT", "https://lovable.dev/oauth/register"),
        authorization_endpoint=os.getenv("LOVABLE_AUTHORIZE_ENDPOINT", "https://lovable.dev/oauth/authorize"),
        token_endpoint=os.getenv("LOVABLE_TOKEN_ENDPOINT", "https://lovable.dev/oauth/token"),
        scopes="offline projects:read projects:write workspaces:read workspaces:write",
        token_auth_method="client_secret_basic",
        resource=None,
        default_grant_types=["authorization_code", "refresh_token"],
        # Lovable só permite registro dinâmico para localhost; para domínios públicos usa CIMD
        supports_cimd=True
    ),
    "uscreen": OAuthProvider(
        service_id="uscreen",
        name="Uscreen",
        mcp_url=USCREEN_MCP_URL,
        registration_endpoint=os.getenv("USCREEN_REGISTRATION_ENDPOINT", "https://app.uscreen.tv/oauth/register"),
        authorization_endpoint=os.getenv("USCREEN_AUTHORIZE_ENDPOINT", "https://app.uscreen.tv/oauth/authorize"),
        token_endpoint=os.getenv("USCREEN_TOKEN_ENDPOINT", "https://app.uscreen.tv/oauth/token"),
        scopes="content_analytics.read finance_analytics.read crm.read cms.read products.read cms.write crm.write",
        token_auth_method="none",
        resource="https://app.uscreen.tv/mcp",
        default_grant_types=["authorization_code", "refresh_token"]
    ),
    "meta": OAuthProvider(
        service_id="meta",
        name="Meta Ads",
        mcp_url="local://meta-ads",
        registration_endpoint="",
        authorization_endpoint="https://www.facebook.com/v21.0/dialog/oauth",
        token_endpoint="https://graph.facebook.com/v21.0/oauth/access_token",
        scopes=os.getenv("META_OAUTH_SCOPES", "ads_read,ads_management,leads_retrieval,pages_read_engagement,pages_manage_ads,read_insights"),
        token_auth_method="client_secret_post",
        resource=None,
        default_grant_types=["authorization_code"]
    ),
    # Yungas: servidor MCP local; login por client_credentials (sem fluxo no navegador)
    "yungas": OAuthProvider(
        service_id="yungas",
        name="Yungas",
        mcp_url="local://yungas",
        registration_endpoint="",
        authorization_endpoint="",
        token_endpoint="https://app.yungas.com.br/api/v3/public/oauth/token",
        scopes="",
        token_auth_method="client_secret_basic",
        resource=None,
        default_grant_types=["client_credentials"]
    ),
    # Sults: servidor MCP local; autenticação por tokens estáticos v1 e/ou v2
    "sults": OAuthProvider(
        service_id="sults",
        name="Sults",
        mcp_url="local://sults",
        registration_endpoint="",
        authorization_endpoint="",
        token_endpoint="",
        scopes="",
        token_auth_method="none",
        resource=None,
        default_grant_types=[]
    ),
    # Omie ERP: servidor MCP local; autenticação por APP_KEY + APP_SECRET no corpo JSON
    "omie": OAuthProvider(
        service_id="omie",
        name="Omie ERP",
        mcp_url="local://omie",
        registration_endpoint="",
        authorization_endpoint="",
        token_endpoint="",
        scopes="",
        token_auth_method="none",
        resource=None,
        default_grant_types=[]
    ),
    # RD Station: servidor MCP local (Marketing v2 + CRM v2); OAuth 2.0 com client_id e client_secret
    "rdstation": OAuthProvider(
        service_id="rdstation",
        name="RD Station",
        mcp_url="local://rdstation",
        registration_endpoint="",
        authorization_endpoint=os.getenv("RDSTATION_AUTH_ENDPOINT", "https://api.rd.services/auth/dialog"),
        token_endpoint=os.getenv("RDSTATION_TOKEN_ENDPOINT", "https://api.rd.services/auth/token"),
        scopes="",
        token_auth_method="client_secret_post",
        resource=None,
        default_grant_types=["authorization_code", "refresh_token"]
    ),
    # WhatsApp (Evolution API v2): servidor MCP local com 12 tools (modelo Blueticks)
    "whatsapp": OAuthProvider(
        service_id="whatsapp",
        name="WhatsApp",
        mcp_url="local://whatsapp",
        registration_endpoint="",
        authorization_endpoint="",
        token_endpoint="",
        scopes="",
        token_auth_method="none",
        resource=None,
        default_grant_types=[]
    ),
    # Pipedrive CRM: servidor MCP local (API v2 + v1); API Token (x-api-token) ou OAuth 2.0
    "pipedrive": OAuthProvider(
        service_id="pipedrive",
        name="Pipedrive",
        mcp_url="local://pipedrive",
        registration_endpoint="",
        authorization_endpoint=os.getenv("PIPEDRIVE_AUTH_ENDPOINT", "https://oauth.pipedrive.com/oauth/authorize"),
        token_endpoint=os.getenv("PIPEDRIVE_TOKEN_ENDPOINT", "https://oauth.pipedrive.com/oauth/token"),
        scopes="",
        token_auth_method="client_secret_basic",
        resource=None,
        default_grant_types=["authorization_code", "refresh_token"]
    ),
    # Shopify Admin API: servidor MCP local (GraphQL + REST versionada trimestralmente); Access Token ou Client Credentials
    "shopify": OAuthProvider(
        service_id="shopify",
        name="Shopify",
        mcp_url="local://shopify",
        registration_endpoint="",
        authorization_endpoint="",
        token_endpoint="",
        scopes="",
        token_auth_method="none",
        resource=None,
        default_grant_types=["client_credentials"]
    )
}


def get_provider(service: str) -> OAuthProvider:
    service_clean = service.lower().strip()
    if service_clean not in PROVIDERS:
        raise ValueError(f"Serviço desconhecido: '{service}'. Serviços suportados: {list(PROVIDERS.keys())}")
    return PROVIDERS[service_clean]


def generate_pkce() -> Tuple[str, str, str]:
    """Gera code_verifier, code_challenge (S256) e state conforme a especificação OAuth 2.1."""
    code_verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(code_verifier.encode("utf-8")).digest()
    code_challenge = base64.urlsafe_b64encode(digest).decode("utf-8").replace("=", "")
    state = secrets.token_urlsafe(24)
    return code_verifier, code_challenge, state


def _client_cache_key(provider: OAuthProvider, redirect_uri: str) -> str:
    uri_hash = hashlib.sha256(redirect_uri.encode("utf-8")).hexdigest()[:12]
    return f"{provider.service_id}_{uri_hash}.json"


def is_loopback_uri(uri: str) -> bool:
    host = (urllib.parse.urlparse(uri).hostname or "").lower()
    return host in ("localhost", "127.0.0.1", "::1")


CALLBACK_PATH = "/oauth/callback"


def cimd_client_id_for(provider: OAuthProvider, redirect_uri: str) -> str:
    """URL do Client ID Metadata Document (servido pelo próprio proxy)."""
    base = redirect_uri[: -len(CALLBACK_PATH)] if redirect_uri.endswith(CALLBACK_PATH) else redirect_uri.rstrip("/")
    return f"{base}/oauth/client-metadata/{provider.service_id}.json"


def build_client_metadata_document(provider: OAuthProvider, base_url: str) -> Dict[str, Any]:
    """Documento JSON exigido pelo fluxo CIMD. O client_id DEVE ser exatamente a URL do documento."""
    base = base_url.rstrip("/")
    return {
        "client_id": f"{base}/oauth/client-metadata/{provider.service_id}.json",
        "client_name": f"MCP Hub ({provider.name})",
        "client_uri": base,
        "redirect_uris": [f"{base}{CALLBACK_PATH}"],
        "grant_types": provider.default_grant_types,
        "response_types": ["code"],
        "token_endpoint_auth_method": "none",
        "scope": provider.scopes,
    }


def list_known_clients(provider: OAuthProvider, data_dir: str) -> List[Tuple[str, Optional[str]]]:
    """Todos os (client_id, client_secret) já usados para este provedor (cache + legado).

    Usado no refresh de tokens antigos que não guardaram o client_id junto.
    """
    found: List[Tuple[str, Optional[str]]] = []
    paths = []
    clients_dir = os.path.join(data_dir, "clients")
    if os.path.isdir(clients_dir):
        paths += sorted(
            (os.path.join(clients_dir, f) for f in os.listdir(clients_dir)
             if f.startswith(f"{provider.service_id}_") and f.endswith(".json")),
            key=os.path.getmtime, reverse=True
        )
    if provider.service_id == "lovable":
        paths.append(os.path.join(data_dir, "oauth_client.json"))
    for p in paths:
        try:
            with open(p, "r", encoding="utf-8") as f:
                d = json.load(f)
            if d.get("client_id") and (d["client_id"], d.get("client_secret")) not in found:
                found.append((d["client_id"], d.get("client_secret")))
        except Exception:
            continue
    if provider.supports_cimd:
        public_url = os.getenv("PUBLIC_URL", "").rstrip("/")
        if public_url:
            cimd_id = f"{public_url}/oauth/client-metadata/{provider.service_id}.json"
            if (cimd_id, None) not in found:
                found.append((cimd_id, None))
    return found


def get_or_register_client(provider: OAuthProvider, redirect_uri: str, data_dir: str) -> Tuple[str, Optional[str]]:
    """Obtém ou registra cliente OAuth dinamicamente para o provedor e redirect_uri especificados."""
    if provider.service_id == "meta":
        app_id = os.getenv("META_APP_ID", "").strip()
        app_secret = os.getenv("META_APP_SECRET", "").strip()
        if not app_id:
            raise RuntimeError(
                "META_APP_ID não configurado. Defina META_APP_ID e META_APP_SECRET no arquivo .env."
            )
        return app_id, (app_secret or None)

    # CIMD: domínio público + provedor que suporta -> sem registro, client_id é a URL do documento
    if provider.supports_cimd and not is_loopback_uri(redirect_uri):
        if not redirect_uri.startswith("https://"):
            raise RuntimeError(
                f"{provider.name} exige HTTPS para domínios públicos. Configure PUBLIC_URL=https://seu-dominio no .env."
            )
        client_id = cimd_client_id_for(provider, redirect_uri)
        logger.info(f"Usando Client ID Metadata Document para {provider.name}: {client_id}")
        return client_id, None

    clients_dir = os.path.join(data_dir, "clients")
    os.makedirs(clients_dir, exist_ok=True)
    cache_file = os.path.join(clients_dir, _client_cache_key(provider, redirect_uri))

    # Verifica cache existente
    if os.path.exists(cache_file):
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                if data.get("client_id") and data.get("redirect_uri") == redirect_uri:
                    return data["client_id"], data.get("client_secret")
        except Exception as e:
            logger.warning(f"Erro ao ler cache do cliente ({cache_file}): {e}")

    # Fallback para oauth_client.json legado se for Lovable
    legacy_client = os.path.join(data_dir, "oauth_client.json")
    if provider.service_id == "lovable" and os.path.exists(legacy_client):
        try:
            with open(legacy_client, "r", encoding="utf-8") as f:
                data = json.load(f)
                if data.get("client_id") and data.get("redirect_uri") == redirect_uri:
                    return data["client_id"], data.get("client_secret")
        except Exception:
            pass

    # Registra dinamicamente no endpoint do provedor
    logger.info(f"Registrando novo cliente OAuth no {provider.name} para redirect_uri '{redirect_uri}'...")
    payload_data: Dict[str, Any] = {
        "client_name": f"MCP Hub ({provider.name})",
        "redirect_uris": [redirect_uri],
        "grant_types": provider.default_grant_types,
        "response_types": ["code"],
        "scope": provider.scopes
    }
    if provider.token_auth_method:
        payload_data["token_endpoint_auth_method"] = provider.token_auth_method

    payload = json.dumps(payload_data).encode("utf-8")
    req = urllib.request.Request(
        provider.registration_endpoint,
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": "MCP-Proxy-Hub"}
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            client_data = json.load(resp)
    except urllib.error.HTTPError as he:
        body = ""
        try:
            body = he.read().decode("utf-8", errors="replace")[:400]
        except Exception:
            pass
        logger.error(f"Falha ao registrar cliente no {provider.name} ({he.code}): {body}")
        raise RuntimeError(f"Erro ao registrar cliente no {provider.name}: {he.code} - {body}")

    client_id = client_data.get("client_id")
    client_secret = client_data.get("client_secret")
    if not client_id:
        raise RuntimeError(f"Provedor {provider.name} não retornou client_id no registro: {client_data}")

    # Persiste no cache
    to_save = {
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": redirect_uri,
        "grant_types": client_data.get("grant_types") or provider.default_grant_types,
        "token_endpoint_auth_method": client_data.get("token_endpoint_auth_method", provider.token_auth_method)
    }
    with open(cache_file, "w", encoding="utf-8") as f:
        json.dump(to_save, f, indent=2)

    logger.info(f"Cliente OAuth {provider.name} registrado com sucesso (ID: {client_id[:8]}...)")
    return client_id, client_secret


def build_authorization_url(
    provider: OAuthProvider,
    client_id: str,
    redirect_uri: str,
    code_challenge: str,
    state: str
) -> str:
    """Constrói a URL de autorização OAuth 2.1 com PKCE para o usuário abrir no navegador."""
    if provider.service_id in ("rdstation", "pipedrive"):
        params = {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "state": state,
        }
        return f"{provider.authorization_endpoint}?{urllib.parse.urlencode(params)}"

    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "scope": provider.scopes,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "state": state
    }
    if provider.resource:
        params["resource"] = provider.resource

    return f"{provider.authorization_endpoint}?{urllib.parse.urlencode(params)}"


def exchange_code_for_tokens(
    provider: OAuthProvider,
    client_id: str,
    client_secret: Optional[str],
    code: str,
    code_verifier: str,
    redirect_uri: str
) -> Dict[str, Any]:
    """Troca o authorization_code pelo access_token e refresh_token."""
    if provider.service_id == "rdstation":
        rd_payload = json.dumps({
            "client_id": client_id,
            "client_secret": client_secret or "",
            "code": code,
            "grant_type": "authorization_code",
        }).encode("utf-8")
        rd_req = urllib.request.Request(
            provider.token_endpoint,
            data=rd_payload,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "MCP-Proxy-Hub",
            },
        )
        try:
            with urllib.request.urlopen(rd_req, timeout=20) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as he:
            body = ""
            try:
                body = he.read().decode("utf-8", errors="replace")[:500]
            except Exception:
                pass
            raise RuntimeError(f"Erro na troca de código no {provider.name} ({he.code}): {body}")
    if provider.service_id == "pipedrive":
        pd_data = urllib.parse.urlencode({
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
        }).encode("utf-8")
        creds = f"{client_id}:{client_secret or ''}".encode("utf-8")
        pd_req = urllib.request.Request(
            provider.token_endpoint,
            data=pd_data,
            headers={
                "Authorization": "Basic " + base64.b64encode(creds).decode("utf-8"),
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "application/json",
                "User-Agent": "MCP-Proxy-Hub",
            },
        )
        try:
            with urllib.request.urlopen(pd_req, timeout=20) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as he:
            body = ""
            try:
                body = he.read().decode("utf-8", errors="replace")[:500]
            except Exception:
                pass
            raise RuntimeError(f"Erro na troca de código no {provider.name} ({he.code}): {body}")
    post_data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri,
        "code_verifier": code_verifier,
        "client_id": client_id
    }
    if provider.resource:
        post_data["resource"] = provider.resource

    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "User-Agent": "MCP-Proxy-Hub"
    }

    if client_secret:
        post_data["client_secret"] = client_secret
        if provider.token_auth_method == "client_secret_basic":
            creds = f"{client_id}:{client_secret}".encode("utf-8")
            headers["Authorization"] = "Basic " + base64.b64encode(creds).decode("utf-8")
    else:
        # Clientes públicos (como Uscreen com método none) passam client_id no body
        if "client_id" not in post_data:
            post_data["client_id"] = client_id

    data = urllib.parse.urlencode(post_data).encode("utf-8")
    req = urllib.request.Request(provider.token_endpoint, data=data, headers=headers)

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            tokens = json.load(resp)
    except urllib.error.HTTPError as he:
        body = ""
        try:
            body = he.read().decode("utf-8", errors="replace")[:500]
        except Exception:
            pass
        raise RuntimeError(f"Erro na troca de código no {provider.name} ({he.code}): {body}")

    # No caso da Meta, o token inicial é de curta duração (~2h). Trocamos pelo Long-Lived Token (~60 dias)
    if provider.service_id == "meta" and tokens.get("access_token") and client_secret:
        try:
            ll_params = {
                "grant_type": "fb_exchange_token",
                "client_id": client_id,
                "client_secret": client_secret,
                "fb_exchange_token": tokens["access_token"]
            }
            ll_url = f"{provider.token_endpoint}?{urllib.parse.urlencode(ll_params)}"
            ll_req = urllib.request.Request(ll_url, headers={"User-Agent": "MCP-Proxy-Hub"})
            with urllib.request.urlopen(ll_req, timeout=15) as ll_resp:
                ll_tokens = json.load(ll_resp)
                if ll_tokens.get("access_token"):
                    tokens["access_token"] = ll_tokens["access_token"]
                    if ll_tokens.get("expires_in"):
                        tokens["expires_in"] = ll_tokens["expires_in"]
                    logger.info("✅ Token da Meta estendido com sucesso para Long-Lived Token (60 dias)!")
        except Exception as lle:
            logger.warning(f"Não foi possível estender para token de longa duração da Meta: {lle}")

    return tokens


def refresh_access_token(
    provider: OAuthProvider,
    client_id: str,
    client_secret: Optional[str],
    refresh_token_str: str
) -> Dict[str, Any]:
    """Renova o access_token usando o refresh_token."""
    if provider.service_id == "pipedrive":
        pd_data = urllib.parse.urlencode({
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
        }).encode("utf-8")
        creds = f"{client_id}:{client_secret or ''}".encode("utf-8")
        pd_req = urllib.request.Request(
            provider.token_endpoint,
            data=pd_data,
            headers={
                "Authorization": "Basic " + base64.b64encode(creds).decode("utf-8"),
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "application/json",
                "User-Agent": "MCP-Proxy-Hub",
            },
        )
        try:
            with urllib.request.urlopen(pd_req, timeout=20) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as he:
            body = ""
            try:
                body = he.read().decode("utf-8", errors="replace")[:500]
            except Exception:
                pass
            raise RuntimeError(f"Erro na troca de código no {provider.name} ({he.code}): {body}")
    post_data = {
        "grant_type": "refresh_token",
        "refresh_token": refresh_token_str,
        "client_id": client_id
    }
    if provider.resource:
        post_data["resource"] = provider.resource

    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "User-Agent": "MCP-Proxy-Hub"
    }

    if client_secret:
        creds = f"{client_id}:{client_secret}".encode("utf-8")
        headers["Authorization"] = "Basic " + base64.b64encode(creds).decode("utf-8")

    data = urllib.parse.urlencode(post_data).encode("utf-8")
    req = urllib.request.Request(provider.token_endpoint, data=data, headers=headers)

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            new_tokens = json.load(resp)
    except urllib.error.HTTPError as he:
        body = ""
        try:
            body = he.read().decode("utf-8", errors="replace")[:500]
        except Exception:
            pass
        raise RuntimeError(f"Erro ao renovar token no {provider.name} ({he.code}): {body}")

    return new_tokens
