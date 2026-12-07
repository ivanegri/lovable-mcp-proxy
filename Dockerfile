FROM python:3.11-slim

# Evita criação de arquivos .pyc e buffer de logs
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Instala dependências
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copia código da aplicação
COPY providers.py storage.py session_manager.py dashboard.py mcp_gateway.py meta_database.py meta_client.py meta_mcp_server.py meta_webhook.py yungas_client.py yungas_mcp_server.py sults_client.py sults_mcp_server.py omie_client.py omie_mcp_server.py rdstation_client.py rdstation_mcp_server.py whatsapp_client.py whatsapp_database.py whatsapp_webhook.py whatsapp_worker.py whatsapp_mcp_server.py pipedrive_client.py pipedrive_mcp_server.py shopify_client.py shopify_mcp_server.py proxy.py ./
COPY sults_specs/ ./sults_specs/
COPY omie_specs/ ./omie_specs/

# Expõe a porta da API
EXPOSE 8000

# Executa o Uvicorn
CMD ["uvicorn", "proxy:app", "--host", "0.0.0.0", "--port", "8000"]
