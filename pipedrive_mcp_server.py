"""
Pipedrive MCP Server (local).

Expõe como tools MCP os principais recursos da Pipedrive REST API (v2 para Deals, Persons,
Organizations, Activities, Pipelines, Stages, Products e ItemSearch; v1 para Leads, Notes,
Users, Fields, Filters e Webhooks), além da tool genérica `pipedrive_request` para qualquer
outro endpoint da API.

Mesmo contrato dos demais servidores locais:
    list_tools(tenant_id) / list_resources(tenant_id) / call_tool(tenant_id, tool_name, arguments)
"""

import json
import logging
import urllib.parse
from typing import Any, Dict, List, Tuple

from mcp import types

from storage import StorageManager
from pipedrive_client import PipedriveClient

logger = logging.getLogger("mcp-proxy.pipedrive_mcp")

# (tool_name, method, path, description, [path_params])
ENDPOINTS: List[Tuple[str, str, str, str, List[str]]] = [
    # ---- Deals (API v2) ----
    ("pipedrive_list_deals", "GET", "/api/v2/deals", "Lista negócios (deals). query: filter_id, owner_id, person_id, org_id, pipeline_id, stage_id, status (open|won|lost), sort_by, sort_direction, limit, cursor, include_fields, custom_fields.", []),
    ("pipedrive_get_deal", "GET", "/api/v2/deals/{id}", "Consulta detalhes de um negócio (deal) pelo ID. query: include_fields, custom_fields.", ["id"]),
    ("pipedrive_create_deal", "POST", "/api/v2/deals", "Cria um novo negócio (deal). body: title (obrigatório), owner_id, person_id, org_id, pipeline_id, stage_id, value, currency, status, expected_close_date, custom_fields.", []),
    ("pipedrive_update_deal", "PATCH", "/api/v2/deals/{id}", "Atualiza um negócio (deal) pelo ID (mover etapa, alterar valor, status won/lost, campos customizados etc.).", ["id"]),
    ("pipedrive_delete_deal", "DELETE", "/api/v2/deals/{id}", "Exclui (marca como deletado) um negócio (deal) pelo ID.", ["id"]),
    ("pipedrive_search_deals", "GET", "/api/v2/deals/search", "Busca negócios (deals) por termo. query: term (obrigatório), fields, exact_match, person_id, organization_id, status, limit, cursor.", []),
    ("pipedrive_list_deal_products", "GET", "/api/v2/deals/{id}/products", "Lista produtos vinculados a um negócio (deal).", ["id"]),
    ("pipedrive_add_deal_product", "POST", "/api/v2/deals/{id}/products", "Adiciona um produto a um negócio (deal). body: product_id, item_price, quantity, discount, tax, etc.", ["id"]),

    # ---- Persons / Contatos (API v2) ----
    ("pipedrive_list_persons", "GET", "/api/v2/persons", "Lista pessoas/contatos. query: filter_id, owner_id, org_id, sort_by, sort_direction, limit, cursor, include_fields, custom_fields.", []),
    ("pipedrive_get_person", "GET", "/api/v2/persons/{id}", "Consulta detalhes de uma pessoa/contato pelo ID.", ["id"]),
    ("pipedrive_create_person", "POST", "/api/v2/persons", "Cria uma nova pessoa/contato. body: name (obrigatório), owner_id, org_id, emails ([{value, primary, label}]), phones ([{value, primary, label}]), custom_fields.", []),
    ("pipedrive_update_person", "PATCH", "/api/v2/persons/{id}", "Atualiza uma pessoa/contato pelo ID.", ["id"]),
    ("pipedrive_delete_person", "DELETE", "/api/v2/persons/{id}", "Exclui uma pessoa/contato pelo ID.", ["id"]),
    ("pipedrive_search_persons", "GET", "/api/v2/persons/search", "Busca pessoas/contatos por termo (nome, e-mail, telefone). query: term (obrigatório), fields, exact_match, organization_id, limit, cursor.", []),

    # ---- Organizations / Empresas (API v2) ----
    ("pipedrive_list_organizations", "GET", "/api/v2/organizations", "Lista organizações/empresas. query: filter_id, owner_id, sort_by, sort_direction, limit, cursor, include_fields, custom_fields.", []),
    ("pipedrive_get_organization", "GET", "/api/v2/organizations/{id}", "Consulta detalhes de uma organização/empresa pelo ID.", ["id"]),
    ("pipedrive_create_organization", "POST", "/api/v2/organizations", "Cria uma nova organização/empresa. body: name (obrigatório), owner_id, address, custom_fields.", []),
    ("pipedrive_update_organization", "PATCH", "/api/v2/organizations/{id}", "Atualiza uma organização/empresa pelo ID.", ["id"]),
    ("pipedrive_delete_organization", "DELETE", "/api/v2/organizations/{id}", "Exclui uma organização/empresa pelo ID.", ["id"]),
    ("pipedrive_search_organizations", "GET", "/api/v2/organizations/search", "Busca organizações/empresas por termo. query: term (obrigatório), fields, exact_match, limit, cursor.", []),

    # ---- Leads (API v1) ----
    ("pipedrive_list_leads", "GET", "/api/v1/leads", "Lista leads (Caixa de Leads). query: limit, start, archived_status, owner_id, person_id, organization_id, filter_id, sort.", []),
    ("pipedrive_get_lead", "GET", "/api/v1/leads/{id}", "Consulta detalhes de um lead pelo UUID.", ["id"]),
    ("pipedrive_create_lead", "POST", "/api/v1/leads", "Cria um novo lead. body: title (obrigatório), person_id ou organization_id (ao menos um obrigatório), owner_id, value ({amount, currency}), expected_close_date, label_ids.", []),
    ("pipedrive_update_lead", "PATCH", "/api/v1/leads/{id}", "Atualiza um lead pelo UUID.", ["id"]),
    ("pipedrive_delete_lead", "DELETE", "/api/v1/leads/{id}", "Exclui um lead pelo UUID.", ["id"]),
    ("pipedrive_search_leads", "GET", "/api/v1/leads/search", "Busca leads por termo. query: term (obrigatório), fields, exact_match, person_id, organization_id, limit, start.", []),

    # ---- Activities / Atividades (API v2) ----
    ("pipedrive_list_activities", "GET", "/api/v2/activities", "Lista atividades (ligações, reuniões, tarefas). query: filter_id, owner_id, deal_id, lead_id, person_id, org_id, done, type, limit, cursor.", []),
    ("pipedrive_get_activity", "GET", "/api/v2/activities/{id}", "Consulta detalhes de uma atividade pelo ID.", ["id"]),
    ("pipedrive_create_activity", "POST", "/api/v2/activities", "Cria uma nova atividade. body: subject, type (call|meeting|task|deadline|email|lunch), due_date (YYYY-MM-DD), due_time (HH:MM), duration, deal_id, lead_id, person_id, org_id, owner_id, note, done.", []),
    ("pipedrive_update_activity", "PATCH", "/api/v2/activities/{id}", "Atualiza uma atividade pelo ID (ex.: marcar done: true).", ["id"]),
    ("pipedrive_delete_activity", "DELETE", "/api/v2/activities/{id}", "Exclui uma atividade pelo ID.", ["id"]),

    # ---- Notes / Notas (API v1) ----
    ("pipedrive_list_notes", "GET", "/api/v1/notes", "Lista notas. query: user_id, lead_id, deal_id, person_id, org_id, start, limit, sort, start_date, end_date.", []),
    ("pipedrive_get_note", "GET", "/api/v1/notes/{id}", "Consulta detalhes de uma nota pelo ID.", ["id"]),
    ("pipedrive_create_note", "POST", "/api/v1/notes", "Cria uma nota vinculada a deal, lead, pessoa ou organização. body: content (obrigatório, HTML/texto), deal_id, lead_id, person_id, org_id.", []),
    ("pipedrive_update_note", "PUT", "/api/v1/notes/{id}", "Atualiza o conteúdo de uma nota pelo ID.", ["id"]),
    ("pipedrive_delete_note", "DELETE", "/api/v1/notes/{id}", "Exclui uma nota pelo ID.", ["id"]),

    # ---- Pipelines & Stages (API v2) ----
    ("pipedrive_list_pipelines", "GET", "/api/v2/pipelines", "Lista todos os funis (pipelines) da conta.", []),
    ("pipedrive_get_pipeline", "GET", "/api/v2/pipelines/{id}", "Consulta detalhes de um funil (pipeline) pelo ID.", ["id"]),
    ("pipedrive_list_stages", "GET", "/api/v2/stages", "Lista etapas (stages) dos funis. query: pipeline_id, limit, cursor.", []),
    ("pipedrive_get_stage", "GET", "/api/v2/stages/{id}", "Consulta detalhes de uma etapa (stage) pelo ID.", ["id"]),

    # ---- Products / Produtos (API v2) ----
    ("pipedrive_list_products", "GET", "/api/v2/products", "Lista produtos do catálogo. query: owner_id, filter_id, limit, cursor.", []),
    ("pipedrive_get_product", "GET", "/api/v2/products/{id}", "Consulta detalhes de um produto pelo ID.", ["id"]),
    ("pipedrive_create_product", "POST", "/api/v2/products", "Cria um novo produto no catálogo. body: name (obrigatório), code, unit, tax, prices ([{price, currency, cost}]).", []),
    ("pipedrive_update_product", "PATCH", "/api/v2/products/{id}", "Atualiza um produto pelo ID.", ["id"]),
    ("pipedrive_search_products", "GET", "/api/v2/products/search", "Busca produtos por termo. query: term (obrigatório), fields, exact_match, limit, cursor.", []),

    # ---- Busca Global, Usuários, Campos, Filtros & Webhooks ----
    ("pipedrive_item_search", "GET", "/api/v2/itemSearch", "Busca global unificada em deals, persons, organizations, products, leads, files e mail_attachment. query: term (obrigatório), item_types, fields, exact_match, limit, cursor.", []),
    ("pipedrive_get_current_user", "GET", "/api/v1/users/me", "Retorna dados do usuário e empresa autenticados no Pipedrive.", []),
    ("pipedrive_list_users", "GET", "/api/v1/users", "Lista todos os usuários/vendedores da conta Pipedrive.", []),
    ("pipedrive_list_filters", "GET", "/api/v1/filters", "Lista filtros salvos. query: type (deals|leads|org|people|products|activity).", []),
    ("pipedrive_list_deal_fields", "GET", "/api/v1/dealFields", "Lista todos os campos padrão e personalizados de negócios (deals) com suas keys.", []),
    ("pipedrive_list_person_fields", "GET", "/api/v1/personFields", "Lista todos os campos padrão e personalizados de pessoas (persons) com suas keys.", []),
    ("pipedrive_list_organization_fields", "GET", "/api/v1/organizationFields", "Lista todos os campos padrão e personalizados de organizações com suas keys.", []),
    ("pipedrive_list_webhooks", "GET", "/api/v1/webhooks", "Lista webhooks cadastrados na conta Pipedrive.", []),
    ("pipedrive_create_webhook", "POST", "/api/v1/webhooks", "Cria um webhook na conta Pipedrive. body: subscription_url, event_action (*|create|change|delete), event_object (*|deal|person|organization|activity|note|pipeline|stage|user), version ('2.0').", []),
    ("pipedrive_delete_webhook", "DELETE", "/api/v1/webhooks/{id}", "Remove um webhook pelo ID.", ["id"]),
]

_BY_NAME = {e[0]: e for e in ENDPOINTS}
_WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _schema(method: str, path_params: List[str]) -> Dict[str, Any]:
    props: Dict[str, Any] = {
        p: {"type": "string", "description": f"Parâmetro de rota '{p}'."}
        for p in path_params
    }
    props["query"] = {"type": "object", "description": "Parâmetros de query string (opcional)."}
    if method in _WRITE_METHODS:
        props["body"] = {"type": "object", "description": "Corpo JSON da requisição (conforme documentação Pipedrive)."}
    schema: Dict[str, Any] = {"type": "object", "properties": props}
    if path_params:
        schema["required"] = list(path_params)
    return schema


def _text(data: Any) -> types.CallToolResult:
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=json.dumps(data, ensure_ascii=False, indent=2))]
    )


class PipedriveMCPServer:
    def __init__(self, storage: StorageManager):
        self.storage = storage
        self.client = PipedriveClient(storage)
        self._tools_cache: List[types.Tool] = self._build_tools()

    def _build_tools(self) -> List[types.Tool]:
        tools = [
            types.Tool(
                name=name,
                description=f"[Pipedrive] {desc} ({method} {path})",
                inputSchema=_schema(method, pp),
            )
            for name, method, path, desc, pp in ENDPOINTS
        ]
        tools.append(
            types.Tool(
                name="pipedrive_request",
                description=(
                    "[Pipedrive] Chamada genérica a qualquer endpoint da Pipedrive REST API "
                    "(`/api/v2/...` ou `/api/v1/...`) usando a autenticação (API Token ou OAuth) "
                    "gerenciada pelo proxy."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "method": {"type": "string", "enum": ["GET", "POST", "PUT", "PATCH", "DELETE"]},
                        "path": {"type": "string", "description": "Caminho na API (ex.: '/api/v2/deals' ou '/api/v1/currencies')."},
                        "query": {"type": "object", "description": "Parâmetros de query string (opcional)."},
                        "body": {"type": "object", "description": "Corpo JSON da requisição (opcional)."},
                    },
                    "required": ["method", "path"],
                },
            )
        )
        return tools

    async def list_tools(self, tenant_id: str) -> types.ListToolsResult:
        return types.ListToolsResult(tools=self._tools_cache)

    async def list_resources(self, tenant_id: str) -> types.ListResourcesResult:
        return types.ListResourcesResult(resources=[])

    async def call_tool(self, tenant_id: str, tool_name: str, arguments: Dict[str, Any]) -> types.CallToolResult:
        try:
            args = arguments or {}
            query = args.get("query") or {}
            body = args.get("body")

            if tool_name == "pipedrive_request":
                data = await self.client.request(
                    tenant=tenant_id,
                    method=args["method"],
                    path=args["path"],
                    query=query,
                    body=body,
                )
                return _text(data)

            ep = _BY_NAME.get(tool_name)
            if not ep:
                raise ValueError(f"Tool desconhecida: '{tool_name}'")
            _name, method, path, _desc, path_params = ep

            missing = [p for p in path_params if not args.get(p)]
            if missing:
                raise ValueError(f"Parâmetros obrigatórios ausentes: {missing}")

            encoded = {p: urllib.parse.quote(str(args[p]), safe="") for p in path_params}
            real_path = path.format(**encoded)
            data = await self.client.request(tenant=tenant_id, method=method, path=real_path, query=query, body=body)
            return _text(data)
        except Exception as e:
            logger.error(f"[Pipedrive MCP] Erro em tools/call '{tool_name}' ({tenant_id}): {e}")
            return types.CallToolResult(
                content=[types.TextContent(type="text", text=f"Erro ao executar '{tool_name}': {e}")],
                isError=True,
            )
