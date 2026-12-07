import os
import time
import json
import asyncio
import logging
import urllib.parse
from contextlib import asynccontextmanager
from typing import Optional, Dict, Any, List, Tuple

from fastapi import FastAPI, HTTPException, Request, Header, Query, Path, status
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from pydantic import BaseModel

from providers import (
    PROVIDERS,
    get_provider,
    generate_pkce,
    get_or_register_client,
    build_authorization_url,
    exchange_code_for_tokens,
    build_client_metadata_document
)
from storage import StorageManager, INTERNAL_API_KEY
from session_manager import SessionManager, is_auth_error
from dashboard import get_dashboard_html
from mcp_gateway import MCPGateway, GatewayASGIApp

# Configuração de Logs
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("mcp-proxy")

from meta_database import MetaDatabase
from meta_mcp_server import MetaAdsMCPServer
from meta_webhook import register_meta_webhook_routes
from yungas_mcp_server import YungasMCPServer
from yungas_client import request_token, YungasError, DEFAULT_SCOPES
from sults_mcp_server import SultsMCPServer
from sults_client import validate_token as validate_sults_token, SultsError
from omie_mcp_server import OmieMCPServer
from omie_client import validate_credentials as validate_omie_credentials, OmieError
from rdstation_mcp_server import RDStationMCPServer
from rdstation_client import (
    resolve_client_credentials as resolve_rdstation_client_credentials,
    refresh_token as refresh_rdstation_token,
    RDStationError,
)
from whatsapp_database import WhatsAppDatabase
from whatsapp_client import (
    EvolutionWhatsAppClient,
    validate_evolution_credentials,
    resolve_evolution_config,
    WhatsAppError,
)
from whatsapp_worker import WhatsAppWorker
from whatsapp_mcp_server import WhatsAppMCPServer
from whatsapp_webhook import register_whatsapp_webhook_routes
from pipedrive_mcp_server import PipedriveMCPServer
from pipedrive_client import (
    validate_api_token as validate_pipedrive_api_token,
    resolve_oauth_credentials as resolve_pipedrive_oauth_credentials,
    normalize_api_domain as normalize_pipedrive_domain,
    PipedriveError,
)
from shopify_mcp_server import ShopifyMCPServer
from shopify_client import (
    validate_shopify_credentials,
    request_client_credentials_token as request_shopify_cc_token,
    normalize_shop_domain as normalize_shopify_domain,
    normalize_api_version as normalize_shopify_api_version,
    ShopifyError,
)

DATA_DIR = os.getenv("DATA_DIR", "/app/data")
PUBLIC_URL = os.getenv("PUBLIC_URL", "").rstrip("/")
storage = StorageManager(DATA_DIR)
session_manager = SessionManager(storage)

# Instância do banco SQLite dedicado para eventos e cache da Meta Ads
meta_db = MetaDatabase(os.path.join(DATA_DIR, "meta_ads.sqlite"))
meta_mcp_server = MetaAdsMCPServer(storage, meta_db)
yungas_mcp_server = YungasMCPServer(storage)
sults_mcp_server = SultsMCPServer(storage)
omie_mcp_server = OmieMCPServer(storage)
rdstation_mcp_server = RDStationMCPServer(storage)
whatsapp_db = WhatsAppDatabase(os.path.join(DATA_DIR, "whatsapp.sqlite"))
whatsapp_client = EvolutionWhatsAppClient(storage)
whatsapp_worker = WhatsAppWorker(whatsapp_db, whatsapp_client)
whatsapp_mcp_server = WhatsAppMCPServer(storage, whatsapp_db, client=whatsapp_client)
pipedrive_mcp_server = PipedriveMCPServer(storage)
shopify_mcp_server = ShopifyMCPServer(storage)

mcp_gateway = MCPGateway(
    storage,
    session_manager,
    meta_mcp_server=meta_mcp_server,
    yungas_mcp_server=yungas_mcp_server,
    sults_mcp_server=sults_mcp_server,
    omie_mcp_server=omie_mcp_server,
    rdstation_mcp_server=rdstation_mcp_server,
    whatsapp_mcp_server=whatsapp_mcp_server,
    pipedrive_mcp_server=pipedrive_mcp_server,
    shopify_mcp_server=shopify_mcp_server,
)


def get_request_base_url(request: Request) -> str:
    """Calcula a base_url pública respeitando PUBLIC_URL, headers de proxy reverso e SSL."""
    if PUBLIC_URL:
        return PUBLIC_URL

    # Headers comuns de reverse proxy (Nginx, Caddy, Cloudflare, Traefik)
    forwarded_proto = request.headers.get("x-forwarded-proto") or ("https" if request.headers.get("x-forwarded-ssl") == "on" else None)
    forwarded_host = request.headers.get("x-forwarded-host") or request.headers.get("host")

    if forwarded_host:
        proto = forwarded_proto or ("http" if "localhost" in forwarded_host or "127.0.0.1" in forwarded_host else "https")
        return f"{proto}://{forwarded_host}"

    url = str(request.base_url).rstrip("/")
    if not ("localhost" in url or "127.0.0.1" in url) and url.startswith("http://"):
        url = "https://" + url[7:]
    return url


# Armazenamento temporário de estados OAuth pendentes (state -> {service, tenant, ...})
_pending_oauth: Dict[str, Dict[str, Any]] = {}
_oauth_lock = asyncio.Lock()


def clean_expired_oauth_states():
    now = time.time()
    expired = [k for k, v in _pending_oauth.items() if v.get("expires_at", 0) < now]
    for k in expired:
        _pending_oauth.pop(k, None)


def authenticate_request(request: Request) -> Dict[str, Any]:
    """Valida o header x-api-key ou Authorization: Bearer e retorna o registro do tenant (ou Master)."""
    x_api_key = request.headers.get("x-api-key")
    if not x_api_key:
        auth_header = request.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            x_api_key = auth_header[7:].strip()

    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Header 'x-api-key' ou 'Authorization: Bearer <key>' obrigatório."
        )

    matched = storage.find_tenant_by_api_key(x_api_key)
    if not matched:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API Key inválida ou não autorizada."
        )
    return matched


def resolve_auth(
    request: Request,
    target_service: Optional[str] = None,
    target_tenant: Optional[str] = None
) -> Tuple[str, str]:
    """Valida a autenticação e resolve o serviço e o tenant para a requisição.

    Retorna: (service, tenant_id)
    """
    matched = authenticate_request(request)
    is_master = matched.get("is_master", False)

    # Resolução do Tenant
    if is_master:
        resolved_tenant = target_tenant or request.headers.get("x-tenant-id") or "default"
    else:
        resolved_tenant = matched["id"]
        if target_tenant and target_tenant.lower() != resolved_tenant.lower():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Esta API Key pertence exclusivamente ao tenant '{resolved_tenant}' e não pode acessar '{target_tenant}'."
            )

    # Resolução do Serviço
    resolved_service = target_service or request.headers.get("x-service") or "lovable"
    resolved_service = resolved_service.lower().strip()

    if resolved_service not in PROVIDERS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Serviço '{resolved_service}' inválido. Suportados: {list(PROVIDERS.keys())}"
        )

    return resolved_service, resolved_tenant


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Iniciando MCP Multi-Tenant Bridge...")
    session_manager.start_background_task()
    whatsapp_worker.start()
    async with mcp_gateway.manager.run():
        logger.info("Endpoint MCP nativo ativo em /mcp, /{service}/mcp e /{service}/{tenant}/mcp")
        yield
    logger.info("Encerrando MCP Multi-Tenant Bridge...")
    await whatsapp_worker.stop()
    await session_manager.close_all()


app = FastAPI(
    title="MCP Multi-Tenant Bridge",
    description="Gateway multi-tenant seguro para integração com Lovable, Uscreen, Meta Ads, Yungas, Sults, Omie ERP, RD Station, WhatsApp, Pipedrive e Shopify via MCP",
    version="2.7.0",
    lifespan=lifespan
)

# Registra endpoints de recepção de Webhooks da Meta Ads e WhatsApp (Evolution API)
register_meta_webhook_routes(app, meta_db, storage)
register_whatsapp_webhook_routes(app, whatsapp_db)


# ==========================================
# 1. Web Dashboard & Informações
# ==========================================

@app.get("/", response_class=HTMLResponse)
async def dashboard_view():
    """Retorna o painel visual de gerenciamento multi-tenant e conexão OAuth."""
    return HTMLResponse(content=get_dashboard_html())


@app.get("/health")
async def health_check():
    """Status consolidado do sistema e dos tenants."""
    tenants = storage.get_all_tenants()
    token_records = storage.list_all_token_records()
    active_connections = sum(1 for r in token_records if r.get("connected") and not r.get("is_expired"))

    return {
        "status": "healthy",
        "service": "MCP Multi-Tenant Bridge",
        "supported_providers": list(PROVIDERS.keys()),
        "total_tenants": len(tenants),
        "active_connections": active_connections,
        "token_records": token_records
    }


# ==========================================
# 2. Gerenciamento de Tenants (API)
# ==========================================

class CreateTenantRequest(BaseModel):
    id: str
    name: str
    api_key: Optional[str] = None
    description: Optional[str] = ""


@app.get("/api/tenants")
async def list_tenants(request: Request):
    """Lista todos os tenants (Master Key) ou apenas o tenant dono da API Key informada."""
    matched = authenticate_request(request)
    is_master = bool(matched.get("is_master", False))
    if is_master:
        return {
            "is_master": True,
            "tenants": storage.get_all_tenants(),
            "tokens_status": storage.list_all_token_records()
        }

    tenant_id = matched["id"]
    tenant_info = storage.get_tenant(tenant_id)
    tokens_status = [r for r in storage.list_all_token_records() if r.get("tenant_id") == tenant_id]
    return {
        "is_master": False,
        "tenant_id": tenant_id,
        "tenants": {tenant_id: tenant_info} if tenant_info else {},
        "tokens_status": tokens_status
    }


@app.post("/api/tenants")
async def create_tenant(payload: CreateTenantRequest, request: Request):
    """Cria ou atualiza um tenant (requer Master Key)."""
    matched = authenticate_request(request)
    if not matched.get("is_master", False):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Apenas a Master Key pode criar ou editar tenants.")
    try:
        created = storage.create_or_update_tenant(
            tenant_id=payload.id,
            name=payload.name,
            api_key=payload.api_key,
            description=payload.description or ""
        )
        return {"status": "ok", "tenant": created}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.delete("/api/tenants/{tenant_id}")
async def delete_tenant(tenant_id: str, request: Request):
    """Remove um tenant e suas credenciais associadas (requer Master Key)."""
    matched = authenticate_request(request)
    if not matched.get("is_master", False):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Apenas a Master Key pode excluir tenants.")
    try:
        success = storage.delete_tenant(tenant_id)
        if not success:
            raise HTTPException(status_code=404, detail="Tenant não encontrado ou protegido.")
        return {"status": "ok", "message": f"Tenant '{tenant_id}' removido com sucesso."}
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@app.delete("/api/tokens/{service}/{tenant_id}")
async def disconnect_service_token(service: str, tenant_id: str, request: Request):
    """Revoga e remove o token de um serviço para o tenant especificado."""
    resolve_auth(request, target_service=service, target_tenant=tenant_id)
    storage.delete_tokens(service, tenant_id)
    return {"status": "ok", "message": f"Conexão com {service.upper()} para '{tenant_id}' removida."}


class YungasCredentials(BaseModel):
    client_id: str
    client_secret: str
    scopes: Optional[str] = None
    env: Optional[str] = "production"
    pex_api_key: Optional[str] = None


@app.post("/api/tenants/{tenant_id}/yungas/credentials")
async def save_yungas_credentials(tenant_id: str, payload: YungasCredentials, request: Request):
    """Login Yungas: valida client_id/client_secret (client_credentials) e salva para o tenant."""
    resolve_auth(request, target_service="yungas", target_tenant=tenant_id)
    if not storage.get_tenant(tenant_id):
        storage.create_or_update_tenant(tenant_id, f"Tenant {tenant_id}")

    creds = {
        "client_id": payload.client_id.strip(),
        "client_secret": payload.client_secret.strip(),
        "scopes": (payload.scopes or "").strip() or DEFAULT_SCOPES,
        "env": (payload.env or "production").lower(),
        "pex_api_key": (payload.pex_api_key or "").strip(),
    }
    try:
        token = await request_token(creds)
    except YungasError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Erro ao contatar a Yungas: {e}")

    creds["access_token"] = token["access_token"]
    creds["expires_at"] = int(time.time()) + int(token.get("expires_in", 3600))
    creds["refreshed_at"] = int(time.time())
    storage.save_tokens("yungas", tenant_id.lower(), creds)
    return {"status": "ok", "message": f"Yungas conectada para '{tenant_id}'."}


class SultsCredentials(BaseModel):
    token_v1: Optional[str] = None
    token_v2: Optional[str] = None


@app.post("/api/tenants/{tenant_id}/sults/credentials")
async def save_sults_credentials(tenant_id: str, payload: SultsCredentials, request: Request):
    """Credenciais Sults: valida token_v1 e/ou token_v2 e salva para o tenant."""
    resolve_auth(request, target_service="sults", target_tenant=tenant_id)
    if not storage.get_tenant(tenant_id):
        storage.create_or_update_tenant(tenant_id, f"Tenant {tenant_id}")

    token_v1 = (payload.token_v1 or "").strip()
    token_v2 = (payload.token_v2 or "").strip()
    if not token_v1 and not token_v2:
        raise HTTPException(status_code=400, detail="Informe ao menos um token (Token v1 e/ou Token v2).")

    validated_versions = []
    try:
        if token_v1:
            await validate_sults_token("v1", token_v1)
            validated_versions.append("v1")
        if token_v2:
            await validate_sults_token("v2", token_v2)
            validated_versions.append("v2")
    except SultsError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Erro ao contatar a Sults: {e}")

    existing = dict(storage.load_tokens("sults", tenant_id.lower()) or {})
    final_v1 = token_v1 or existing.get("token_v1", "")
    final_v2 = token_v2 or existing.get("token_v2", "")
    creds = {
        "token_v1": final_v1,
        "token_v2": final_v2,
        "updated_at": int(time.time()),
    }
    storage.save_tokens("sults", tenant_id.lower(), creds)
    active_versions = [v for v, tok in (("v1", final_v1), ("v2", final_v2)) if tok]
    return {
        "status": "ok",
        "versions": active_versions,
        "message": f"Sults conectada para '{tenant_id}' ({', '.join(active_versions)}).",
    }


class OmieCredentials(BaseModel):
    app_key: str
    app_secret: str


@app.post("/api/tenants/{tenant_id}/omie/credentials")
async def save_omie_credentials(tenant_id: str, payload: OmieCredentials, request: Request):
    """Credenciais Omie: valida app_key e app_secret (ListarEmpresas) e salva para o tenant."""
    resolve_auth(request, target_service="omie", target_tenant=tenant_id)
    if not storage.get_tenant(tenant_id):
        storage.create_or_update_tenant(tenant_id, f"Tenant {tenant_id}")

    app_key = (payload.app_key or "").strip()
    app_secret = (payload.app_secret or "").strip()
    if not app_key or not app_secret:
        raise HTTPException(status_code=400, detail="Informe APP_KEY e APP_SECRET da Omie.")

    try:
        info = await validate_omie_credentials(app_key, app_secret)
    except OmieError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Erro ao contatar a Omie: {e}")

    creds = {
        "app_key": app_key,
        "app_secret": app_secret,
        "empresa": info.get("empresa", ""),
        "updated_at": int(time.time()),
    }
    storage.save_tokens("omie", tenant_id.lower(), creds)
    emp = f" ({info['empresa']})" if info.get("empresa") else ""
    return {
        "status": "ok",
        "empresa": info.get("empresa", ""),
        "message": f"Omie ERP conectada para '{tenant_id}'{emp}.",
    }


class RDStationCredentials(BaseModel):
    client_id: Optional[str] = None
    client_secret: Optional[str] = None
    refresh_token: Optional[str] = None
    redirect_uri: Optional[str] = None


@app.post("/api/tenants/{tenant_id}/rdstation/credentials")
async def save_rdstation_credentials(tenant_id: str, payload: RDStationCredentials, request: Request):
    """Credenciais RD Station: salva client_id/client_secret do tenant (ou usa .env) e opcionalmente troca refresh_token."""
    resolve_auth(request, target_service="rdstation", target_tenant=tenant_id)
    if not storage.get_tenant(tenant_id):
        storage.create_or_update_tenant(tenant_id, f"Tenant {tenant_id}")

    t_slug = tenant_id.lower()
    existing = dict(storage.load_tokens("rdstation", t_slug) or {})
    cid = (payload.client_id or "").strip() or existing.get("client_id", "")
    csec = (payload.client_secret or "").strip() or existing.get("client_secret", "")
    ref = (payload.refresh_token or "").strip()
    custom_redirect = (payload.redirect_uri or "").strip()

    effective_cid = cid or os.getenv("RDSTATION_CLIENT_ID", "").strip()
    effective_csec = csec or os.getenv("RDSTATION_CLIENT_SECRET", "").strip()
    if not effective_cid or not effective_csec:
        raise HTTPException(
            status_code=400,
            detail="Informe client_id e client_secret da RD Station (ou defina RDSTATION_CLIENT_ID e RDSTATION_CLIENT_SECRET no .env).",
        )

    creds = dict(existing)
    if cid:
        creds["client_id"] = cid
    if csec:
        creds["client_secret"] = csec
    if custom_redirect:
        creds["redirect_uri"] = custom_redirect
    creds["updated_at"] = int(time.time())

    if ref:
        try:
            token_data = await refresh_rdstation_token(effective_cid, effective_csec, ref)
        except RDStationError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"Erro ao contatar a RD Station: {e}")
        creds["access_token"] = token_data["access_token"]
        creds["refresh_token"] = token_data.get("refresh_token") or ref
        creds["expires_at"] = int(time.time()) + int(token_data.get("expires_in", 86400))
        creds["refreshed_at"] = int(time.time())
        storage.save_tokens("rdstation", t_slug, creds)
        return {
            "status": "ok",
            "connected": True,
            "message": f"RD Station conectada para '{tenant_id}' via refresh_token!",
        }

    storage.save_tokens("rdstation", t_slug, creds)
    return {
        "status": "ok",
        "connected": bool(creds.get("access_token")),
        "oauth_url": f"/oauth/login?service=rdstation&tenant={t_slug}",
        "message": f"Credenciais RD Station salvas para '{tenant_id}'. Agora conclua a autorização OAuth.",
    }


class WhatsAppCredentials(BaseModel):
    instance_name: str
    evolution_url: Optional[str] = None
    evolution_api_key: Optional[str] = None


@app.post("/api/tenants/{tenant_id}/whatsapp/credentials")
async def save_whatsapp_credentials(tenant_id: str, payload: WhatsAppCredentials, request: Request):
    """Credenciais WhatsApp (Evolution API v2): valida a instância e salva para o tenant."""
    resolve_auth(request, target_service="whatsapp", target_tenant=tenant_id)
    if not storage.get_tenant(tenant_id):
        storage.create_or_update_tenant(tenant_id, f"Tenant {tenant_id}")

    t_slug = tenant_id.lower()
    existing = dict(storage.load_tokens("whatsapp", t_slug) or {})
    instance_name = (payload.instance_name or "").strip()
    evo_url = (payload.evolution_url or "").strip().rstrip("/") or existing.get("evolution_url", "")
    evo_key = (payload.evolution_api_key or "").strip() or existing.get("evolution_api_key", "")

    effective_url = evo_url or os.getenv("EVOLUTION_API_URL", "").strip().rstrip("/")
    effective_key = evo_key or os.getenv("EVOLUTION_API_KEY", "").strip()

    try:
        info = await validate_evolution_credentials(effective_url, effective_key, instance_name)
    except WhatsAppError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Erro ao contatar a Evolution API: {e}")

    creds = {
        "instance_name": instance_name,
        "evolution_url": evo_url,
        "evolution_api_key": evo_key,
        "state": info.get("state", "unknown"),
        "updated_at": int(time.time()),
    }
    storage.save_tokens("whatsapp", t_slug, creds)
    return {
        "status": "ok",
        "state": info.get("state"),
        "connected": info.get("connected"),
        "message": f"WhatsApp (instância '{instance_name}') configurado para '{tenant_id}' (estado: {info.get('state')}).",
    }


@app.get("/api/tenants/{tenant_id}/whatsapp/qr")
async def get_whatsapp_qr(tenant_id: str, request: Request):
    """Retorna o estado atual e/ou QR Code da instância Evolution API do tenant."""
    resolve_auth(request, target_service="whatsapp", target_tenant=tenant_id)
    try:
        st = await whatsapp_client.get_status(tenant_id.lower())
        if st.get("connected"):
            return {"connected": True, "state": st.get("state"), "qr": None}
        qr_data = await whatsapp_client.get_qr(tenant_id.lower())
        return {"connected": False, "state": st.get("state"), "qr": qr_data}
    except WhatsAppError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Erro ao obter QR Code da Evolution API: {e}")


class PipedriveCredentials(BaseModel):
    api_token: Optional[str] = None
    api_domain: Optional[str] = None
    client_id: Optional[str] = None
    client_secret: Optional[str] = None


@app.post("/api/tenants/{tenant_id}/pipedrive/credentials")
async def save_pipedrive_credentials(tenant_id: str, payload: PipedriveCredentials, request: Request):
    """Credenciais Pipedrive: valida e salva API Token (x-api-token) ou salva Client ID/Secret para OAuth 2.0."""
    resolve_auth(request, target_service="pipedrive", target_tenant=tenant_id)
    if not storage.get_tenant(tenant_id):
        storage.create_or_update_tenant(tenant_id, f"Tenant {tenant_id}")

    t_slug = tenant_id.lower()
    existing = dict(storage.load_tokens("pipedrive", t_slug) or {})
    api_token = (payload.api_token or "").strip()
    api_domain = (payload.api_domain or "").strip()
    cid = (payload.client_id or "").strip()
    csec = (payload.client_secret or "").strip()

    if api_token:
        try:
            info = await validate_pipedrive_api_token(api_token, api_domain)
        except PipedriveError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"Erro ao contatar o Pipedrive: {e}")

        creds = {
            "api_token": api_token,
            "api_domain": info.get("api_domain") or normalize_pipedrive_domain(api_domain),
            "company_name": info.get("company_name", ""),
            "user_name": info.get("user_name", ""),
            "email": info.get("email", ""),
            "updated_at": int(time.time()),
        }
        storage.save_tokens("pipedrive", t_slug, creds)
        comp = f" ({info['company_name']})" if info.get("company_name") else ""
        return {
            "status": "ok",
            "connected": True,
            "company_name": info.get("company_name", ""),
            "api_domain": creds["api_domain"],
            "message": f"Pipedrive conectado para '{tenant_id}'{comp} via API Token!",
        }

    effective_cid = cid or existing.get("client_id", "") or os.getenv("PIPEDRIVE_CLIENT_ID", "").strip()
    effective_csec = csec or existing.get("client_secret", "") or os.getenv("PIPEDRIVE_CLIENT_SECRET", "").strip()
    if not effective_cid or not effective_csec:
        raise HTTPException(
            status_code=400,
            detail="Informe o API Token do Pipedrive OU o par Client ID + Client Secret para OAuth 2.0.",
        )

    creds = dict(existing)
    creds.pop("api_token", None)
    if cid:
        creds["client_id"] = cid
    if csec:
        creds["client_secret"] = csec
    if api_domain:
        creds["api_domain"] = normalize_pipedrive_domain(api_domain)
    creds["updated_at"] = int(time.time())
    storage.save_tokens("pipedrive", t_slug, creds)
    return {
        "status": "ok",
        "connected": bool(creds.get("access_token")),
        "oauth_url": f"/oauth/login?service=pipedrive&tenant={t_slug}",
        "message": f"Credenciais OAuth do Pipedrive salvas para '{tenant_id}'. Agora conclua a autorização.",
    }


class ShopifyCredentials(BaseModel):
    shop_domain: str
    api_version: Optional[str] = None
    access_token: Optional[str] = None
    client_id: Optional[str] = None
    client_secret: Optional[str] = None


@app.post("/api/tenants/{tenant_id}/shopify/credentials")
async def save_shopify_credentials(tenant_id: str, payload: ShopifyCredentials, request: Request):
    """Credenciais Shopify: valida Access Token estático ou Client Credentials Grant e salva para o tenant."""
    resolve_auth(request, target_service="shopify", target_tenant=tenant_id)
    if not storage.get_tenant(tenant_id):
        storage.create_or_update_tenant(tenant_id, f"Tenant {tenant_id}")

    t_slug = tenant_id.lower()
    shop_url = normalize_shopify_domain(payload.shop_domain)
    if not shop_url:
        raise HTTPException(status_code=400, detail="Informe o domínio da loja Shopify (ex.: minhaloja.myshopify.com).")

    try:
        api_version = normalize_shopify_api_version(payload.api_version)
    except ShopifyError as e:
        raise HTTPException(status_code=400, detail=str(e))

    access_token = (payload.access_token or "").strip()
    cid = (payload.client_id or "").strip()
    csec = (payload.client_secret or "").strip()
    expires_at = None
    scope = ""

    if not access_token and not (cid and csec):
        raise HTTPException(
            status_code=400,
            detail="Informe o Admin API Access Token (shpat_...) OU o par Client ID + Client Secret do Dev Dashboard.",
        )

    try:
        if not access_token and cid and csec:
            token_data = await request_shopify_cc_token(shop_url, cid, csec)
            access_token = token_data["access_token"]
            scope = token_data.get("scope", "")
            expires_at = int(time.time()) + int(token_data.get("expires_in", 86399))

        info = await validate_shopify_credentials(shop_url, access_token, api_version)
    except ShopifyError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Erro ao contatar a Shopify: {e}")

    creds: Dict[str, Any] = {
        "shop_domain": shop_url,
        "api_version": api_version,
        "access_token": access_token,
        "shop_name": info.get("shop_name", ""),
        "myshopify_domain": info.get("myshopify_domain", ""),
        "currency_code": info.get("currency_code", ""),
        "plan": info.get("plan", ""),
        "updated_at": int(time.time()),
    }
    if cid and csec:
        creds["client_id"] = cid
        creds["client_secret"] = csec
        if scope:
            creds["scope"] = scope
        if expires_at:
            creds["expires_at"] = expires_at
            creds["refreshed_at"] = int(time.time())

    storage.save_tokens("shopify", t_slug, creds)
    shop_label = f" ({info['shop_name']})" if info.get("shop_name") else ""
    return {
        "status": "ok",
        "connected": True,
        "shop_name": info.get("shop_name", ""),
        "api_version": api_version,
        "message": f"Shopify conectada para '{tenant_id}'{shop_label} (API {api_version})!",
    }


# ==========================================
# 3. Fluxo OAuth 2.1 no Navegador (1-Click)
# ==========================================

@app.get("/oauth/client-metadata/{service}.json")
async def oauth_client_metadata(service: str, request: Request):
    """Client ID Metadata Document (CIMD). O provedor (ex.: Lovable) busca este JSON para
    validar o client_id, dispensando o registro dinâmico. Precisa estar acessível publicamente via HTTPS."""
    if service.lower() not in PROVIDERS:
        raise HTTPException(status_code=404, detail="Serviço desconhecido")
    provider = get_provider(service)
    return JSONResponse(
        build_client_metadata_document(provider, get_request_base_url(request)),
        headers={"Cache-Control": "public, max-age=300"}
    )


@app.get("/oauth/login")
async def oauth_login(
    service: str = Query(..., description="lovable ou uscreen"),
    tenant: str = Query("default", description="ID do tenant"),
    request: Request = None
):
    """Inicia o fluxo OAuth com o provedor selecionado redirecionando o navegador para autorização."""
    service_clean = service.lower().strip()
    if service_clean not in PROVIDERS:
        return RedirectResponse(f"/?error=Serviço+{service_clean}+inválido")

    provider = get_provider(service_clean)
    tenant_info = storage.get_tenant(tenant)
    if not tenant_info:
        # Se o tenant não existe ainda, cria-o automaticamente
        storage.create_or_update_tenant(tenant, f"Tenant {tenant}")

    # Determina o redirect_uri baseado no host de acesso da requisição
    base_url = get_request_base_url(request)
    if service_clean == "rdstation":
        saved_rd = storage.load_tokens("rdstation", tenant.lower()) or {}
        redirect_uri = (saved_rd.get("redirect_uri") or "").strip() or f"{base_url}/oauth/callback/{tenant.lower()}"
    else:
        redirect_uri = f"{base_url}/oauth/callback"

    try:
        if service_clean == "rdstation":
            client_id, client_secret = resolve_rdstation_client_credentials(storage, tenant)
            if not client_id or not client_secret:
                raise RuntimeError(
                    "client_id e client_secret da RD Station não configurados. "
                    "Informe-os no botão 'Configurar App' da RD Station ou defina RDSTATION_CLIENT_ID e RDSTATION_CLIENT_SECRET no .env."
                )
        elif service_clean == "pipedrive":
            client_id, client_secret = resolve_pipedrive_oauth_credentials(storage, tenant)
            if not client_id or not client_secret:
                raise RuntimeError(
                    "client_id e client_secret do Pipedrive não configurados. "
                    "Informe-os no painel ou defina PIPEDRIVE_CLIENT_ID e PIPEDRIVE_CLIENT_SECRET no .env."
                )
        else:
            client_id, client_secret = get_or_register_client(provider, redirect_uri, storage.data_dir)
    except Exception as e:
        logger.error(f"Erro ao registrar client para {service_clean}: {e}")
        return RedirectResponse(f"/?error={urllib.parse.quote('Erro ao registrar cliente OAuth: ' + str(e))}")

    code_verifier, code_challenge, state = generate_pkce()

    async with _oauth_lock:
        clean_expired_oauth_states()
        _pending_oauth[state] = {
            "service": service_clean,
            "tenant": tenant,
            "code_verifier": code_verifier,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "expires_at": time.time() + 600
        }

    auth_url = build_authorization_url(
        provider=provider,
        client_id=client_id,
        redirect_uri=redirect_uri,
        code_challenge=code_challenge,
        state=state
    )

    logger.info(f"Redirecionando usuário para autorização do {provider.name} (Tenant: {tenant})...")
    return RedirectResponse(url=auth_url, status_code=status.HTTP_302_FOUND)


@app.get("/oauth/callback")
@app.get("/oauth/callback/{tenant_id}")
async def oauth_callback(
    request: Request,
    tenant_id: Optional[str] = None,
    code: Optional[str] = Query(None),
    state: Optional[str] = Query(None),
    error: Optional[str] = Query(None),
    error_description: Optional[str] = Query(None)
):
    """Callback chamado pelo provedor OAuth (global `/oauth/callback` ou por tenant `/oauth/callback/{tenant_id}`)."""
    if error or not code:
        err_msg = error_description or error or "Autorização cancelada ou código ausente"
        logger.warning(f"OAuth Callback retornou erro: {err_msg}")
        return RedirectResponse(f"/?error={urllib.parse.quote(err_msg)}")

    async with _oauth_lock:
        clean_expired_oauth_states()
        pending = _pending_oauth.pop(state, None) if state else None
        if not pending and tenant_id:
            t_lower = tenant_id.lower()
            matching = [k for k, v in _pending_oauth.items() if v.get("tenant", "").lower() == t_lower and v.get("service") == "rdstation"]
            if matching:
                pending = _pending_oauth.pop(matching[-1], None)
        if not pending and not state:
            rd_states = [k for k, v in _pending_oauth.items() if v.get("service") == "rdstation"]
            if len(rd_states) == 1:
                pending = _pending_oauth.pop(rd_states[0], None)

    # Suporte a callback direto por tenant na RD Station mesmo se iniciado fora de /oauth/login
    if not pending and tenant_id:
        t_lower = tenant_id.lower()
        rd_cid, rd_csec = resolve_rdstation_client_credentials(storage, t_lower)
        if rd_cid and rd_csec:
            saved_rd = storage.load_tokens("rdstation", t_lower) or {}
            base_url = get_request_base_url(request)
            pending = {
                "service": "rdstation",
                "tenant": t_lower,
                "code_verifier": "",
                "client_id": rd_cid,
                "client_secret": rd_csec,
                "redirect_uri": (saved_rd.get("redirect_uri") or "").strip() or f"{base_url}/oauth/callback/{t_lower}",
            }

    if not pending:
        logger.warning("OAuth Callback recebido com state inválido ou expirado.")
        return RedirectResponse("/?error=Sessão+de+autorização+expirada.+Tente+novamente.")

    service = pending["service"]
    tenant = pending["tenant"]
    provider = get_provider(service)

    try:
        logger.info(f"Trocando authorization_code por tokens para ({service}, {tenant})...")
        tokens = await asyncio.to_thread(
            exchange_code_for_tokens,
            provider=provider,
            client_id=pending["client_id"],
            client_secret=pending["client_secret"],
            code=code,
            code_verifier=pending["code_verifier"],
            redirect_uri=pending["redirect_uri"]
        )

        tokens["expires_at"] = int(time.time()) + int(tokens.get("expires_in", 3600))
        tokens["refreshed_at"] = int(time.time())
        # Guarda o client que emitiu o token: o refresh precisa usar exatamente o mesmo
        tokens["client_id"] = pending["client_id"]
        tokens["client_secret"] = pending["client_secret"]
        if service == "rdstation" and pending.get("redirect_uri"):
            existing_rd = storage.load_tokens("rdstation", tenant) or {}
            if existing_rd.get("redirect_uri"):
                tokens["redirect_uri"] = existing_rd["redirect_uri"]
        if service == "pipedrive" and tokens.get("api_domain"):
            tokens["api_domain"] = normalize_pipedrive_domain(tokens["api_domain"])
        storage.save_tokens(service, tenant, tokens)

        # Conecta a sessão imediatamente em segundo plano
        asyncio.create_task(session_manager.connect_session(service, tenant))

        logger.info(f"✅ Autorização concluída com sucesso para ({service}, {tenant})!")
        return RedirectResponse(f"/?connected={service}&tenant={tenant}&status=success")

    except Exception as e:
        logger.error(f"Erro ao trocar código por tokens para ({service}, {tenant}): {e}")
        return RedirectResponse(f"/?error={urllib.parse.quote('Falha ao obter tokens: ' + str(e))}")


# ==========================================
# 4. Endpoints de Execução MCP (Para Agentes)
# ==========================================

# 4.1 Rota Específica: /{service}/{tenant}/tools
@app.get("/{service}/{tenant}/tools")
@app.get("/{service}/{tenant}/tools/")
async def list_tools_scoped(
    service: str,
    tenant: str,
    request: Request
):
    """Lista as ferramentas disponíveis para o serviço e tenant especificados."""
    resolved_service, resolved_tenant = resolve_auth(request, target_service=service, target_tenant=tenant)
    if resolved_service == "meta":
        res = await meta_mcp_server.list_tools(resolved_tenant)
        return {"service": "meta", "tenant": resolved_tenant, "tools": [t.model_dump() for t in res.tools]}
    if resolved_service == "yungas":
        res = await yungas_mcp_server.list_tools(resolved_tenant)
        return {"service": "yungas", "tenant": resolved_tenant, "tools": [t.model_dump() for t in res.tools]}
    if resolved_service == "sults":
        res = await sults_mcp_server.list_tools(resolved_tenant)
        return {"service": "sults", "tenant": resolved_tenant, "tools": [t.model_dump() for t in res.tools]}
    if resolved_service == "omie":
        res = await omie_mcp_server.list_tools(resolved_tenant)
        return {"service": "omie", "tenant": resolved_tenant, "tools": [t.model_dump() for t in res.tools]}
    if resolved_service == "rdstation":
        res = await rdstation_mcp_server.list_tools(resolved_tenant)
        return {"service": "rdstation", "tenant": resolved_tenant, "tools": [t.model_dump() for t in res.tools]}
    if resolved_service == "whatsapp":
        res = await whatsapp_mcp_server.list_tools(resolved_tenant)
        return {"service": "whatsapp", "tenant": resolved_tenant, "tools": [t.model_dump() for t in res.tools]}
    if resolved_service == "pipedrive":
        res = await pipedrive_mcp_server.list_tools(resolved_tenant)
        return {"service": "pipedrive", "tenant": resolved_tenant, "tools": [t.model_dump() for t in res.tools]}
    if resolved_service == "shopify":
        res = await shopify_mcp_server.list_tools(resolved_tenant)
        return {"service": "shopify", "tenant": resolved_tenant, "tools": [t.model_dump() for t in res.tools]}

    try:
        response = await session_manager.run_with_session(
            service=resolved_service,
            tenant_id=resolved_tenant,
            op=lambda s: s.list_tools(),
            retry_any_error=True
        )
        return {"service": resolved_service, "tenant": resolved_tenant, "tools": [t.model_dump() for t in response.tools]}
    except Exception as e:
        logger.error(f"Erro ao listar ferramentas ({resolved_service}, {resolved_tenant}): {e}")
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))


@app.post("/{service}/{tenant}/tools/{tool_name}")
@app.post("/{service}/{tenant}/tools/{tool_name}/")
async def call_tool_scoped(
    service: str,
    tenant: str,
    tool_name: str,
    request: Request
):
    """Executa uma ferramenta no servidor MCP para o serviço e tenant especificados."""
    resolved_service, resolved_tenant = resolve_auth(request, target_service=service, target_tenant=tenant)

    try:
        arguments = await request.json()
    except Exception:
        arguments = {}

    if not isinstance(arguments, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O corpo da requisição deve ser um objeto JSON."
        )

    if resolved_service == "meta":
        res = await meta_mcp_server.call_tool(resolved_tenant, tool_name, arguments)
        return {"service": "meta", "tenant": resolved_tenant, "result": res.model_dump()}
    if resolved_service == "yungas":
        res = await yungas_mcp_server.call_tool(resolved_tenant, tool_name, arguments)
        return {"service": "yungas", "tenant": resolved_tenant, "result": res.model_dump()}
    if resolved_service == "sults":
        res = await sults_mcp_server.call_tool(resolved_tenant, tool_name, arguments)
        return {"service": "sults", "tenant": resolved_tenant, "result": res.model_dump()}
    if resolved_service == "omie":
        res = await omie_mcp_server.call_tool(resolved_tenant, tool_name, arguments)
        return {"service": "omie", "tenant": resolved_tenant, "result": res.model_dump()}
    if resolved_service == "rdstation":
        res = await rdstation_mcp_server.call_tool(resolved_tenant, tool_name, arguments)
        return {"service": "rdstation", "tenant": resolved_tenant, "result": res.model_dump()}
    if resolved_service == "whatsapp":
        res = await whatsapp_mcp_server.call_tool(resolved_tenant, tool_name, arguments)
        return {"service": "whatsapp", "tenant": resolved_tenant, "result": res.model_dump()}
    if resolved_service == "pipedrive":
        res = await pipedrive_mcp_server.call_tool(resolved_tenant, tool_name, arguments)
        return {"service": "pipedrive", "tenant": resolved_tenant, "result": res.model_dump()}
    if resolved_service == "shopify":
        res = await shopify_mcp_server.call_tool(resolved_tenant, tool_name, arguments)
        return {"service": "shopify", "tenant": resolved_tenant, "result": res.model_dump()}

    try:
        result = await session_manager.run_with_session(
            service=resolved_service,
            tenant_id=resolved_tenant,
            op=lambda s: s.call_tool(tool_name, arguments)
        )
        return {"service": resolved_service, "tenant": resolved_tenant, "result": result.model_dump()}
    except Exception as e:
        logger.error(f"Erro ao executar a ferramenta '{tool_name}' ({resolved_service}, {resolved_tenant}): {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@app.post("/{service}/{tenant}/reconnect")
@app.post("/{service}/{tenant}/reconnect/")
async def reconnect_scoped(service: str, tenant: str, request: Request):
    """Força reconexão MCP para um tenant e serviço específicos."""
    resolved_service, resolved_tenant = resolve_auth(request, target_service=service, target_tenant=tenant)
    if resolved_service == "meta":
        return {"status": "ok", "message": f"Conexão com Meta Graph API ({resolved_tenant}) verificada!"}
    if resolved_service == "yungas":
        try:
            await yungas_mcp_server.client._ensure_token(resolved_tenant, force=True)
            return {"status": "ok", "message": f"Token Yungas ({resolved_tenant}) renovado!"}
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))
    if resolved_service == "sults":
        try:
            creds = sults_mcp_server.client.load_credentials(resolved_tenant)
            checked = []
            if creds.get("token_v1"):
                await validate_sults_token("v1", creds["token_v1"])
                checked.append("v1")
            if creds.get("token_v2"):
                await validate_sults_token("v2", creds["token_v2"])
                checked.append("v2")
            if not checked:
                raise SultsError(f"Nenhum token Sults configurado para '{resolved_tenant}'.")
            return {"status": "ok", "message": f"Tokens Sults ({resolved_tenant}: {', '.join(checked)}) validados!"}
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))
    if resolved_service == "omie":
        try:
            creds = omie_mcp_server.client.load_credentials(resolved_tenant)
            if not creds.get("app_key") or not creds.get("app_secret"):
                raise OmieError(f"Credenciais Omie não configuradas para '{resolved_tenant}'.")
            info = await validate_omie_credentials(creds["app_key"], creds["app_secret"])
            emp = f" ({info['empresa']})" if info.get("empresa") else ""
            return {"status": "ok", "message": f"Credenciais Omie ({resolved_tenant}{emp}) validadas!"}
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))
    if resolved_service == "rdstation":
        try:
            await rdstation_mcp_server.client._ensure_token(resolved_tenant, force=True)
            return {"status": "ok", "message": f"Token RD Station ({resolved_tenant}) renovado com sucesso!"}
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))
    if resolved_service == "whatsapp":
        try:
            st = await whatsapp_client.get_status(resolved_tenant)
            return {"status": "ok", "state": st.get("state"), "message": f"WhatsApp ({resolved_tenant}) verificado: estado '{st.get('state')}'."}
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))
    if resolved_service == "pipedrive":
        try:
            creds = pipedrive_mcp_server.client.load_credentials(resolved_tenant)
            if creds.get("api_token"):
                info = await validate_pipedrive_api_token(creds["api_token"], creds.get("api_domain"))
                comp = f" ({info['company_name']})" if info.get("company_name") else ""
                return {"status": "ok", "message": f"API Token Pipedrive ({resolved_tenant}{comp}) validado!"}
            await pipedrive_mcp_server.client._resolve_auth(resolved_tenant, force_refresh=True)
            return {"status": "ok", "message": f"Token OAuth Pipedrive ({resolved_tenant}) renovado com sucesso!"}
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))
    if resolved_service == "shopify":
        try:
            shop_url, token, ver, can_refresh = await shopify_mcp_server.client._resolve_auth(resolved_tenant, force_refresh=True)
            info = await validate_shopify_credentials(shop_url, token, ver)
            shop_label = f" ({info['shop_name']})" if info.get("shop_name") else ""
            action = "renovado e validado" if can_refresh else "validado"
            return {"status": "ok", "message": f"Shopify ({resolved_tenant}{shop_label}, API {ver}) {action}!"}
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))

    try:
        await session_manager.connect_session(resolved_service, resolved_tenant, force_refresh=True)
        return {"status": "ok", "message": f"Reconectado ao MCP {resolved_service.upper()} ({resolved_tenant})!"}
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))


# 4.2 Rota por Serviço: /{service}/tools (Tenant resolvido via x-api-key ou header)
@app.get("/{service}/tools")
@app.get("/{service}/tools/")
async def list_tools_service(service: str, request: Request):
    if service in ("health", "oauth", "api"):
        raise HTTPException(status_code=404, detail="Not found")
    resolved_service, resolved_tenant = resolve_auth(request, target_service=service)
    return await list_tools_scoped(resolved_service, resolved_tenant, request)


@app.post("/{service}/tools/{tool_name}")
@app.post("/{service}/tools/{tool_name}/")
async def call_tool_service(service: str, tool_name: str, request: Request):
    if service in ("health", "oauth", "api"):
        raise HTTPException(status_code=404, detail="Not found")
    resolved_service, resolved_tenant = resolve_auth(request, target_service=service)
    return await call_tool_scoped(resolved_service, resolved_tenant, tool_name, request)


# 4.3 Rota Legada: /tools e /tools/{tool_name} (Compatível com setup anterior)
@app.get("/tools")
@app.get("/tools/")
async def list_tools_legacy(request: Request):
    resolved_service, resolved_tenant = resolve_auth(request)
    return await list_tools_scoped(resolved_service, resolved_tenant, request)


@app.post("/tools/{tool_name}")
@app.post("/tools/{tool_name}/")
async def call_tool_legacy(tool_name: str, request: Request):
    resolved_service, resolved_tenant = resolve_auth(request)
    return await call_tool_scoped(resolved_service, resolved_tenant, tool_name, request)


@app.post("/reconnect")
@app.post("/reconnect/")
async def reconnect_legacy(request: Request):
    resolved_service, resolved_tenant = resolve_auth(request)
    return await reconnect_scoped(resolved_service, resolved_tenant, request)


# ==========================================
# 5. App exportado (REST + Endpoint MCP nativo)
# ==========================================
# O uvicorn carrega `proxy:app`. As rotas */mcp são atendidas pelo gateway MCP;
# todo o resto (painel, OAuth, REST) segue para o FastAPI.
api = app
app = GatewayASGIApp(api, mcp_gateway)
