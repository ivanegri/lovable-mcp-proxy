"""
Shopify Admin MCP Server (local).

Expõe como tools MCP as principais operações da Shopify Admin GraphQL API (versionada
trimestralmente, ex.: `2026-10`, conforme https://shopify.dev/docs/api/usage/versioning):
- Loja (shop)
- Produtos e Coleções (CRUD + busca)
- Pedidos e Pedidos Rascunho (list, get, update, cancel, draft orders)
- Clientes (CRUD + busca)
- Estoque e Locais (locations, inventory items, adjust inventory)
- Descontos (list, create basic code discount)
- Fulfillment Orders e Webhooks
- Tools genéricas `shopify_graphql` e `shopify_rest_request` (com suporte a override de `api_version`)

Mesmo contrato dos demais servidores locais:
    list_tools(tenant_id) / list_resources(tenant_id) / call_tool(tenant_id, tool_name, arguments)
"""

import json
import logging
from typing import Any, Dict, List

from mcp import types

from storage import StorageManager
from shopify_client import ShopifyClient, to_gid

logger = logging.getLogger("mcp-proxy.shopify_mcp")


def _text(data: Any) -> types.CallToolResult:
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=json.dumps(data, ensure_ascii=False, indent=2))]
    )


def _clamp_first(val: Any, default: int = 20, max_val: int = 100) -> int:
    try:
        n = int(val)
        return max(1, min(n, max_val))
    except Exception:
        return default


class ShopifyMCPServer:
    def __init__(self, storage: StorageManager):
        self.storage = storage
        self.client = ShopifyClient(storage)
        self._tools_cache: List[types.Tool] = self._build_tools()

    def _build_tools(self) -> List[types.Tool]:
        return [
            # ---- Shop ----
            types.Tool(
                name="shopify_get_shop",
                description="[Shopify] Retorna informações gerais da loja (nome, domínio, e-mail, moeda, fuso horário, plano).",
                inputSchema={"type": "object", "properties": {}},
            ),

            # ---- Products & Collections ----
            types.Tool(
                name="shopify_list_products",
                description="[Shopify] Lista ou busca produtos da loja (GraphQL Admin API). Suporta filtros em `query` (ex.: `status:active`, `title:*camiseta*`, `tag:promo`).",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "first": {"type": "integer", "description": "Quantidade de itens por página (1 a 100, padrão: 20)."},
                        "after": {"type": "string", "description": "Cursor de paginação (`pageInfo.endCursor`)."},
                        "query": {"type": "string", "description": "Filtro de busca Shopify (opcional)."},
                        "sort_key": {"type": "string", "description": "Ordenação: TITLE, CREATED_AT, UPDATED_AT, INVENTORY_TOTAL, ID, PRODUCT_TYPE, VENDOR."},
                        "reverse": {"type": "boolean", "description": "Inverter ordenação (padrão: false)."},
                    },
                },
            ),
            types.Tool(
                name="shopify_get_product",
                description="[Shopify] Consulta detalhes completos de um produto pelo ID numérico ou GID (`gid://shopify/Product/...`), incluindo variantes, opções e imagens.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "description": "ID numérico ou GID do produto."},
                    },
                    "required": ["id"],
                },
            ),
            types.Tool(
                name="shopify_create_product",
                description="[Shopify] Cria um novo produto (`productCreate`). Passe os campos do `ProductCreateInput` em `input` (ex.: `title`, `descriptionHtml`, `vendor`, `productType`, `tags`, `status`).",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "input": {"type": "object", "description": "Objeto ProductCreateInput (ex.: {title: 'Camiseta', status: 'DRAFT'})."},
                    },
                    "required": ["input"],
                },
            ),
            types.Tool(
                name="shopify_update_product",
                description="[Shopify] Atualiza um produto existente (`productUpdate`). Informe `id` e os campos a atualizar em `input`.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "description": "ID numérico ou GID do produto."},
                        "input": {"type": "object", "description": "Campos do ProductUpdateInput (ex.: title, status, tags, descriptionHtml)."},
                    },
                    "required": ["id", "input"],
                },
            ),
            types.Tool(
                name="shopify_delete_product",
                description="[Shopify] Remove um produto pelo ID numérico ou GID (`productDelete`).",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "description": "ID numérico ou GID do produto."},
                    },
                    "required": ["id"],
                },
            ),
            types.Tool(
                name="shopify_list_collections",
                description="[Shopify] Lista coleções da loja (manuais e automatizadas).",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "first": {"type": "integer", "description": "Quantidade de itens (1 a 100, padrão: 20)."},
                        "after": {"type": "string", "description": "Cursor de paginação."},
                        "query": {"type": "string", "description": "Filtro de busca Shopify (opcional)."},
                    },
                },
            ),
            types.Tool(
                name="shopify_get_collection",
                description="[Shopify] Consulta detalhes de uma coleção e seus produtos pelo ID numérico ou GID.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "description": "ID numérico ou GID da coleção."},
                        "products_first": {"type": "integer", "description": "Quantidade de produtos da coleção (padrão: 20)."},
                    },
                    "required": ["id"],
                },
            ),

            # ---- Orders & Draft Orders ----
            types.Tool(
                name="shopify_list_orders",
                description="[Shopify] Lista ou busca pedidos. Exemplos de `query`: `financial_status:paid`, `fulfillment_status:unfulfilled`, `created_at:>=2026-01-01`, `name:#1001`.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "first": {"type": "integer", "description": "Quantidade de pedidos (1 a 100, padrão: 20)."},
                        "after": {"type": "string", "description": "Cursor de paginação."},
                        "query": {"type": "string", "description": "Filtro de busca Shopify (opcional)."},
                        "sort_key": {"type": "string", "description": "Ordenação: CREATED_AT, UPDATED_AT, ORDER_NUMBER, TOTAL_PRICE, FINANCIAL_STATUS, FULFILLMENT_STATUS."},
                        "reverse": {"type": "boolean", "description": "Mais recentes primeiro (padrão: true)."},
                    },
                },
            ),
            types.Tool(
                name="shopify_get_order",
                description="[Shopify] Consulta detalhes completos de um pedido pelo ID numérico ou GID (itens, cliente, endereço, pagamentos, envios, tags).",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "description": "ID numérico ou GID do pedido."},
                    },
                    "required": ["id"],
                },
            ),
            types.Tool(
                name="shopify_update_order",
                description="[Shopify] Atualiza um pedido (`orderUpdate` — ex.: `note`, `tags`, `email`, `shippingAddress`, `customAttributes`).",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "description": "ID numérico ou GID do pedido."},
                        "input": {"type": "object", "description": "Campos do OrderInput (exceto id, injetado automaticamente)."},
                    },
                    "required": ["id", "input"],
                },
            ),
            types.Tool(
                name="shopify_cancel_order",
                description="[Shopify] Cancela um pedido (`orderCancel`).",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "description": "ID numérico ou GID do pedido."},
                        "reason": {"type": "string", "description": "Motivo: CUSTOMER, DECLINED, FRAUD, INVENTORY, OTHER, STAFF (padrão: OTHER)."},
                        "refund": {"type": "boolean", "description": "Estornar pagamento (padrão: false)."},
                        "restock": {"type": "boolean", "description": "Repor estoque (padrão: true)."},
                        "notify_customer": {"type": "boolean", "description": "Notificar cliente por e-mail (padrão: false)."},
                        "staff_note": {"type": "string", "description": "Nota interna opcional."},
                    },
                    "required": ["id"],
                },
            ),
            types.Tool(
                name="shopify_list_draft_orders",
                description="[Shopify] Lista pedidos rascunho (Draft Orders).",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "first": {"type": "integer", "description": "Quantidade (1 a 100, padrão: 20)."},
                        "after": {"type": "string", "description": "Cursor de paginação."},
                        "query": {"type": "string", "description": "Filtro de busca Shopify (opcional)."},
                    },
                },
            ),
            types.Tool(
                name="shopify_create_draft_order",
                description="[Shopify] Cria um pedido rascunho (`draftOrderCreate`). Passe `DraftOrderInput` em `input` (ex.: `lineItems`, `email`, `note`, `tags`).",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "input": {"type": "object", "description": "Objeto DraftOrderInput."},
                    },
                    "required": ["input"],
                },
            ),

            # ---- Customers ----
            types.Tool(
                name="shopify_list_customers",
                description="[Shopify] Lista ou busca clientes. Exemplos de `query`: `email:joao@empresa.com`, `phone:+5511...`, `tag:vip`.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "first": {"type": "integer", "description": "Quantidade (1 a 100, padrão: 20)."},
                        "after": {"type": "string", "description": "Cursor de paginação."},
                        "query": {"type": "string", "description": "Filtro de busca Shopify (opcional)."},
                    },
                },
            ),
            types.Tool(
                name="shopify_get_customer",
                description="[Shopify] Consulta detalhes completos de um cliente pelo ID numérico ou GID.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "description": "ID numérico ou GID do cliente."},
                    },
                    "required": ["id"],
                },
            ),
            types.Tool(
                name="shopify_create_customer",
                description="[Shopify] Cria um novo cliente (`customerCreate`). Passe `CustomerInput` em `input` (ex.: `firstName`, `lastName`, `email`, `phone`, `tags`, `note`).",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "input": {"type": "object", "description": "Objeto CustomerInput."},
                    },
                    "required": ["input"],
                },
            ),
            types.Tool(
                name="shopify_update_customer",
                description="[Shopify] Atualiza um cliente existente (`customerUpdate`).",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "description": "ID numérico ou GID do cliente."},
                        "input": {"type": "object", "description": "Campos do CustomerInput."},
                    },
                    "required": ["id", "input"],
                },
            ),
            types.Tool(
                name="shopify_delete_customer",
                description="[Shopify] Exclui um cliente pelo ID numérico ou GID (`customerDelete`).",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "description": "ID numérico ou GID do cliente."},
                    },
                    "required": ["id"],
                },
            ),

            # ---- Inventory & Locations ----
            types.Tool(
                name="shopify_list_locations",
                description="[Shopify] Lista todos os locais (estoques/filiais) cadastrados na loja.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "first": {"type": "integer", "description": "Quantidade (padrão: 20)."},
                        "include_inactive": {"type": "boolean", "description": "Incluir locais inativos (padrão: false)."},
                    },
                },
            ),
            types.Tool(
                name="shopify_list_inventory_items",
                description="[Shopify] Lista itens de inventário e seus níveis de estoque por local.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "first": {"type": "integer", "description": "Quantidade (1 a 100, padrão: 20)."},
                        "after": {"type": "string", "description": "Cursor de paginação."},
                        "query": {"type": "string", "description": "Filtro (ex.: `sku:ABC-123`)."},
                    },
                },
            ),
            types.Tool(
                name="shopify_adjust_inventory",
                description="[Shopify] Ajusta quantidade em estoque (`inventoryAdjustQuantities`) para um `inventory_item_id` e `location_id`.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "inventory_item_id": {"type": "string", "description": "ID numérico ou GID do InventoryItem."},
                        "location_id": {"type": "string", "description": "ID numérico ou GID do Location."},
                        "delta": {"type": "integer", "description": "Variação de quantidade (positivo para adicionar, negativo para subtrair)."},
                        "name": {"type": "string", "description": "Tipo de quantidade: available (padrão) ou on_hand."},
                        "reason": {"type": "string", "description": "Motivo: correction (padrão), cycle_count_available, damaged, movement_created, received, restock, shrinkage."},
                    },
                    "required": ["inventory_item_id", "location_id", "delta"],
                },
            ),

            # ---- Discounts ----
            types.Tool(
                name="shopify_list_discounts",
                description="[Shopify] Lista cupons e descontos automáticos da loja (`discountNodes`).",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "first": {"type": "integer", "description": "Quantidade (1 a 100, padrão: 20)."},
                        "after": {"type": "string", "description": "Cursor de paginação."},
                        "query": {"type": "string", "description": "Filtro de busca Shopify (opcional)."},
                    },
                },
            ),
            types.Tool(
                name="shopify_create_basic_discount_code",
                description="[Shopify] Cria um cupom de desconto básico (`discountCodeBasicCreate`). Passe `DiscountCodeBasicInput` em `basic_code_discount`.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "basic_code_discount": {
                            "type": "object",
                            "description": "Objeto DiscountCodeBasicInput (title, code, startsAt, customerGets, customerSelection, etc.).",
                        },
                    },
                    "required": ["basic_code_discount"],
                },
            ),

            # ---- Fulfillment Orders & Webhooks ----
            types.Tool(
                name="shopify_list_fulfillment_orders",
                description="[Shopify] Lista Fulfillment Orders de um pedido específico pelo ID numérico ou GID.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "order_id": {"type": "string", "description": "ID numérico ou GID do pedido."},
                    },
                    "required": ["order_id"],
                },
            ),
            types.Tool(
                name="shopify_list_webhooks",
                description="[Shopify] Lista assinaturas de webhooks cadastradas na loja (`webhookSubscriptions`).",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "first": {"type": "integer", "description": "Quantidade (padrão: 25)."},
                    },
                },
            ),
            types.Tool(
                name="shopify_create_webhook",
                description="[Shopify] Cria uma assinatura de webhook (`webhookSubscriptionCreate`). Ex.: topic `ORDERS_CREATE`, `PRODUCTS_UPDATE`, `CUSTOMERS_CREATE`.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "topic": {"type": "string", "description": "Tópico GraphQL (ex.: ORDERS_CREATE, ORDERS_PAID, PRODUCTS_UPDATE)."},
                        "callback_url": {"type": "string", "description": "URL HTTPS que receberá o webhook."},
                        "format": {"type": "string", "description": "Formato: JSON (padrão) ou XML."},
                    },
                    "required": ["topic", "callback_url"],
                },
            ),
            types.Tool(
                name="shopify_delete_webhook",
                description="[Shopify] Remove uma assinatura de webhook pelo ID numérico ou GID (`webhookSubscriptionDelete`).",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "description": "ID numérico ou GID do WebhookSubscription."},
                    },
                    "required": ["id"],
                },
            ),

            # ---- Generic Escape Hatches ----
            types.Tool(
                name="shopify_graphql",
                description=(
                    "[Shopify] Executa qualquer query ou mutation na Shopify Admin GraphQL API "
                    "(`/admin/api/{version}/graphql.json`) usando a autenticação gerenciada pelo proxy."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "String GraphQL (query ou mutation)."},
                        "variables": {"type": "object", "description": "Variáveis GraphQL (opcional)."},
                        "api_version": {"type": "string", "description": "Override opcional da versão trimestral (ex.: '2026-10', '2026-07')."},
                    },
                    "required": ["query"],
                },
            ),
            types.Tool(
                name="shopify_rest_request",
                description=(
                    "[Shopify] Chamada genérica a qualquer endpoint da Shopify REST Admin API "
                    "(`/admin/api/{version}/{path}`) com suporte a override de `api_version`."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "method": {"type": "string", "enum": ["GET", "POST", "PUT", "DELETE"]},
                        "path": {"type": "string", "description": "Caminho relativo à versão (ex.: '/orders/count.json' ou '/themes.json')."},
                        "query": {"type": "object", "description": "Parâmetros de query string (opcional)."},
                        "body": {"type": "object", "description": "Corpo JSON da requisição (opcional)."},
                        "api_version": {"type": "string", "description": "Override opcional da versão trimestral (ex.: '2026-10')."},
                    },
                    "required": ["method", "path"],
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
            data = await self._dispatch(tenant_id, tool_name, args)
            return _text(data)
        except Exception as e:
            logger.error(f"[Shopify MCP] Erro em tools/call '{tool_name}' ({tenant_id}): {e}")
            return types.CallToolResult(
                content=[types.TextContent(type="text", text=f"Erro ao executar '{tool_name}': {e}")],
                isError=True,
            )

    async def _dispatch(self, tenant: str, tool_name: str, args: Dict[str, Any]) -> Any:
        # ---- Generic ----
        if tool_name == "shopify_graphql":
            return await self.client.graphql(
                tenant=tenant,
                query=args["query"],
                variables=args.get("variables"),
                api_version=args.get("api_version"),
            )

        if tool_name == "shopify_rest_request":
            return await self.client.rest_request(
                tenant=tenant,
                method=args["method"],
                path=args["path"],
                query=args.get("query"),
                body=args.get("body"),
                api_version=args.get("api_version"),
            )

        # ---- Shop ----
        if tool_name == "shopify_get_shop":
            q = """
            query {
              shop {
                id name myshopifyDomain primaryDomain { url host }
                email contactEmail currencyCode ianaTimezone
                plan { displayName partnerDevelopment shopifyPlus }
                billingAddress { address1 city province country zip }
              }
            }
            """
            return await self.client.graphql(tenant, q)

        # ---- Products & Collections ----
        if tool_name == "shopify_list_products":
            q = """
            query($first: Int!, $after: String, $query: String, $sortKey: ProductSortKeys, $reverse: Boolean) {
              products(first: $first, after: $after, query: $query, sortKey: $sortKey, reverse: $reverse) {
                pageInfo { hasNextPage endCursor }
                nodes {
                  id title handle status vendor productType tags totalInventory createdAt updatedAt
                  priceRangeV2 {
                    minVariantPrice { amount currencyCode }
                    maxVariantPrice { amount currencyCode }
                  }
                }
              }
            }
            """
            variables: Dict[str, Any] = {
                "first": _clamp_first(args.get("first"), 20),
                "after": args.get("after"),
                "query": args.get("query"),
                "reverse": bool(args.get("reverse", False)),
            }
            if args.get("sort_key"):
                variables["sortKey"] = args["sort_key"]
            return await self.client.graphql(tenant, q, variables)

        if tool_name == "shopify_get_product":
            q = """
            query($id: ID!) {
              product(id: $id) {
                id title handle descriptionHtml status vendor productType tags totalInventory createdAt updatedAt
                options { id name values }
                images(first: 10) { nodes { id url altText } }
                variants(first: 50) {
                  nodes {
                    id title sku barcode price compareAtPrice inventoryQuantity
                    inventoryItem { id tracked }
                  }
                }
              }
            }
            """
            return await self.client.graphql(tenant, q, {"id": to_gid("Product", args["id"])})

        if tool_name == "shopify_create_product":
            q = """
            mutation($input: ProductCreateInput!) {
              productCreate(product: $input) {
                product { id title handle status createdAt }
                userErrors { field message }
              }
            }
            """
            return await self.client.graphql(tenant, q, {"input": args["input"]})

        if tool_name == "shopify_update_product":
            q = """
            mutation($input: ProductUpdateInput!) {
              productUpdate(product: $input) {
                product { id title handle status updatedAt }
                userErrors { field message }
              }
            }
            """
            inp = dict(args["input"])
            inp["id"] = to_gid("Product", args["id"])
            return await self.client.graphql(tenant, q, {"input": inp})

        if tool_name == "shopify_delete_product":
            q = """
            mutation($input: ProductDeleteInput!) {
              productDelete(input: $input) {
                deletedProductId
                userErrors { field message }
              }
            }
            """
            return await self.client.graphql(tenant, q, {"input": {"id": to_gid("Product", args["id"])}})

        if tool_name == "shopify_list_collections":
            q = """
            query($first: Int!, $after: String, $query: String) {
              collections(first: $first, after: $after, query: $query) {
                pageInfo { hasNextPage endCursor }
                nodes { id title handle updatedAt productsCount { count } }
              }
            }
            """
            return await self.client.graphql(
                tenant,
                q,
                {"first": _clamp_first(args.get("first"), 20), "after": args.get("after"), "query": args.get("query")},
            )

        if tool_name == "shopify_get_collection":
            q = """
            query($id: ID!, $productsFirst: Int!) {
              collection(id: $id) {
                id title handle descriptionHtml updatedAt
                productsCount { count }
                products(first: $productsFirst) {
                  nodes { id title handle status totalInventory }
                }
              }
            }
            """
            return await self.client.graphql(
                tenant,
                q,
                {
                    "id": to_gid("Collection", args["id"]),
                    "productsFirst": _clamp_first(args.get("products_first"), 20),
                },
            )

        # ---- Orders & Draft Orders ----
        if tool_name == "shopify_list_orders":
            q = """
            query($first: Int!, $after: String, $query: String, $sortKey: OrderSortKeys, $reverse: Boolean) {
              orders(first: $first, after: $after, query: $query, sortKey: $sortKey, reverse: $reverse) {
                pageInfo { hasNextPage endCursor }
                nodes {
                  id name createdAt updatedAt displayFinancialStatus displayFulfillmentStatus
                  email tags note
                  totalPriceSet { shopMoney { amount currencyCode } }
                  customer { id displayName email }
                }
              }
            }
            """
            variables = {
                "first": _clamp_first(args.get("first"), 20),
                "after": args.get("after"),
                "query": args.get("query"),
                "reverse": bool(args.get("reverse", True)),
            }
            if args.get("sort_key"):
                variables["sortKey"] = args["sort_key"]
            return await self.client.graphql(tenant, q, variables)

        if tool_name == "shopify_get_order":
            q = """
            query($id: ID!) {
              order(id: $id) {
                id name createdAt updatedAt cancelledAt cancelReason
                displayFinancialStatus displayFulfillmentStatus
                email phone tags note
                subtotalPriceSet { shopMoney { amount currencyCode } }
                totalDiscountsSet { shopMoney { amount currencyCode } }
                totalShippingPriceSet { shopMoney { amount currencyCode } }
                totalPriceSet { shopMoney { amount currencyCode } }
                customer { id displayName email phone }
                shippingAddress { name address1 address2 city province country zip phone }
                lineItems(first: 50) {
                  nodes {
                    id title sku quantity
                    originalUnitPriceSet { shopMoney { amount currencyCode } }
                    variant { id title }
                  }
                }
                fulfillments(first: 10) {
                  id status createdAt
                  trackingInfo { company number url }
                }
              }
            }
            """
            return await self.client.graphql(tenant, q, {"id": to_gid("Order", args["id"])})

        if tool_name == "shopify_update_order":
            q = """
            mutation($input: OrderInput!) {
              orderUpdate(input: $input) {
                order { id name note tags email updatedAt }
                userErrors { field message }
              }
            }
            """
            inp = dict(args["input"])
            inp["id"] = to_gid("Order", args["id"])
            return await self.client.graphql(tenant, q, {"input": inp})

        if tool_name == "shopify_cancel_order":
            q = """
            mutation($orderId: ID!, $reason: OrderCancelReason!, $refund: Boolean!, $restock: Boolean!, $notifyCustomer: Boolean, $staffNote: String) {
              orderCancel(orderId: $orderId, reason: $reason, refund: $refund, restock: $restock, notifyCustomer: $notifyCustomer, staffNote: $staffNote) {
                job { id done }
                orderCancelUserErrors { field message code }
              }
            }
            """
            return await self.client.graphql(
                tenant,
                q,
                {
                    "orderId": to_gid("Order", args["id"]),
                    "reason": (args.get("reason") or "OTHER").upper(),
                    "refund": bool(args.get("refund", False)),
                    "restock": bool(args.get("restock", True)),
                    "notifyCustomer": bool(args.get("notify_customer", False)),
                    "staffNote": args.get("staff_note"),
                },
            )

        if tool_name == "shopify_list_draft_orders":
            q = """
            query($first: Int!, $after: String, $query: String) {
              draftOrders(first: $first, after: $after, query: $query) {
                pageInfo { hasNextPage endCursor }
                nodes {
                  id name status createdAt updatedAt invoiceUrl
                  totalPriceSet { shopMoney { amount currencyCode } }
                  customer { id displayName email }
                }
              }
            }
            """
            return await self.client.graphql(
                tenant,
                q,
                {"first": _clamp_first(args.get("first"), 20), "after": args.get("after"), "query": args.get("query")},
            )

        if tool_name == "shopify_create_draft_order":
            q = """
            mutation($input: DraftOrderInput!) {
              draftOrderCreate(input: $input) {
                draftOrder { id name status invoiceUrl totalPriceSet { shopMoney { amount currencyCode } } }
                userErrors { field message }
              }
            }
            """
            return await self.client.graphql(tenant, q, {"input": args["input"]})

        # ---- Customers ----
        if tool_name == "shopify_list_customers":
            q = """
            query($first: Int!, $after: String, $query: String) {
              customers(first: $first, after: $after, query: $query) {
                pageInfo { hasNextPage endCursor }
                nodes {
                  id displayName firstName lastName email phone state tags
                  numberOfOrders createdAt updatedAt
                  amountSpent { amount currencyCode }
                }
              }
            }
            """
            return await self.client.graphql(
                tenant,
                q,
                {"first": _clamp_first(args.get("first"), 20), "after": args.get("after"), "query": args.get("query")},
            )

        if tool_name == "shopify_get_customer":
            q = """
            query($id: ID!) {
              customer(id: $id) {
                id displayName firstName lastName email phone state tags note
                numberOfOrders createdAt updatedAt
                amountSpent { amount currencyCode }
                defaultAddress { address1 address2 city province country zip phone }
                addressesV2(first: 10) { nodes { address1 address2 city province country zip phone } }
              }
            }
            """
            return await self.client.graphql(tenant, q, {"id": to_gid("Customer", args["id"])})

        if tool_name == "shopify_create_customer":
            q = """
            mutation($input: CustomerInput!) {
              customerCreate(input: $input) {
                customer { id displayName email phone tags }
                userErrors { field message }
              }
            }
            """
            return await self.client.graphql(tenant, q, {"input": args["input"]})

        if tool_name == "shopify_update_customer":
            q = """
            mutation($input: CustomerInput!) {
              customerUpdate(input: $input) {
                customer { id displayName email phone tags updatedAt }
                userErrors { field message }
              }
            }
            """
            inp = dict(args["input"])
            inp["id"] = to_gid("Customer", args["id"])
            return await self.client.graphql(tenant, q, {"input": inp})

        if tool_name == "shopify_delete_customer":
            q = """
            mutation($input: CustomerDeleteInput!) {
              customerDelete(input: $input) {
                deletedCustomerId
                userErrors { field message }
              }
            }
            """
            return await self.client.graphql(tenant, q, {"input": {"id": to_gid("Customer", args["id"])}})

        # ---- Inventory & Locations ----
        if tool_name == "shopify_list_locations":
            q = """
            query($first: Int!, $includeInactive: Boolean) {
              locations(first: $first, includeInactive: $includeInactive) {
                nodes {
                  id name isActive fulfillsOnlineOrders
                  address { address1 city province country zip }
                }
              }
            }
            """
            return await self.client.graphql(
                tenant,
                q,
                {
                    "first": _clamp_first(args.get("first"), 20),
                    "includeInactive": bool(args.get("include_inactive", False)),
                },
            )

        if tool_name == "shopify_list_inventory_items":
            q = """
            query($first: Int!, $after: String, $query: String) {
              inventoryItems(first: $first, after: $after, query: $query) {
                pageInfo { hasNextPage endCursor }
                nodes {
                  id sku tracked requiresShipping
                  inventoryLevels(first: 10) {
                    nodes {
                      id
                      location { id name }
                      quantities(names: ["available", "on_hand", "committed"]) { name quantity }
                    }
                  }
                }
              }
            }
            """
            return await self.client.graphql(
                tenant,
                q,
                {"first": _clamp_first(args.get("first"), 20), "after": args.get("after"), "query": args.get("query")},
            )

        if tool_name == "shopify_adjust_inventory":
            q = """
            mutation($input: InventoryAdjustQuantitiesInput!) {
              inventoryAdjustQuantities(input: $input) {
                inventoryAdjustmentGroup {
                  createdAt reason
                  changes { name delta quantityAfterChange }
                }
                userErrors { field message }
              }
            }
            """
            inp = {
                "reason": args.get("reason") or "correction",
                "name": args.get("name") or "available",
                "changes": [
                    {
                        "delta": int(args["delta"]),
                        "inventoryItemId": to_gid("InventoryItem", args["inventory_item_id"]),
                        "locationId": to_gid("Location", args["location_id"]),
                    }
                ],
            }
            return await self.client.graphql(tenant, q, {"input": inp})

        # ---- Discounts ----
        if tool_name == "shopify_list_discounts":
            q = """
            query($first: Int!, $after: String, $query: String) {
              discountNodes(first: $first, after: $after, query: $query) {
                pageInfo { hasNextPage endCursor }
                nodes {
                  id
                  discount {
                    __typename
                    ... on DiscountCodeBasic { title status startsAt endsAt asyncUsageCount }
                    ... on DiscountCodeBxgy { title status startsAt endsAt asyncUsageCount }
                    ... on DiscountCodeFreeShipping { title status startsAt endsAt asyncUsageCount }
                    ... on DiscountAutomaticBasic { title status startsAt endsAt asyncUsageCount }
                  }
                }
              }
            }
            """
            return await self.client.graphql(
                tenant,
                q,
                {"first": _clamp_first(args.get("first"), 20), "after": args.get("after"), "query": args.get("query")},
            )

        if tool_name == "shopify_create_basic_discount_code":
            q = """
            mutation($basicCodeDiscount: DiscountCodeBasicInput!) {
              discountCodeBasicCreate(basicCodeDiscount: $basicCodeDiscount) {
                codeDiscountNode {
                  id
                  codeDiscount {
                    ... on DiscountCodeBasic { title status startsAt endsAt }
                  }
                }
                userErrors { field message code }
              }
            }
            """
            return await self.client.graphql(tenant, q, {"basicCodeDiscount": args["basic_code_discount"]})

        # ---- Fulfillment Orders & Webhooks ----
        if tool_name == "shopify_list_fulfillment_orders":
            q = """
            query($id: ID!) {
              order(id: $id) {
                id name
                fulfillmentOrders(first: 20) {
                  nodes {
                    id status requestStatus fulfillAt
                    assignedLocation { name location { id } }
                    lineItems(first: 50) {
                      nodes { id totalQuantity remainingQuantity }
                    }
                  }
                }
              }
            }
            """
            return await self.client.graphql(tenant, q, {"id": to_gid("Order", args["order_id"])})

        if tool_name == "shopify_list_webhooks":
            q = """
            query($first: Int!) {
              webhookSubscriptions(first: $first) {
                nodes {
                  id topic format createdAt updatedAt
                  endpoint {
                    __typename
                    ... on WebhookHttpEndpoint { callbackUrl }
                  }
                }
              }
            }
            """
            return await self.client.graphql(tenant, q, {"first": _clamp_first(args.get("first"), 25)})

        if tool_name == "shopify_create_webhook":
            q = """
            mutation($topic: WebhookSubscriptionTopic!, $webhookSubscription: WebhookSubscriptionInput!) {
              webhookSubscriptionCreate(topic: $topic, webhookSubscription: $webhookSubscription) {
                webhookSubscription { id topic format }
                userErrors { field message }
              }
            }
            """
            return await self.client.graphql(
                tenant,
                q,
                {
                    "topic": args["topic"].upper(),
                    "webhookSubscription": {
                        "callbackUrl": args["callback_url"],
                        "format": (args.get("format") or "JSON").upper(),
                    },
                },
            )

        if tool_name == "shopify_delete_webhook":
            q = """
            mutation($id: ID!) {
              webhookSubscriptionDelete(id: $id) {
                deletedWebhookSubscriptionId
                userErrors { field message }
              }
            }
            """
            return await self.client.graphql(tenant, q, {"id": to_gid("WebhookSubscription", args["id"])})

        raise ValueError(f"Tool desconhecida: '{tool_name}'")
