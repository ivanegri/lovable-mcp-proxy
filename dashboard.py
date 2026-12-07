"""
Web Dashboard para Gerenciamento Multi-Tenant e Autenticação OAuth do MCP Proxy Hub
"""

def get_dashboard_html() -> str:
    return r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>MCP Multi-Tenant Bridge | Lovable & Uscreen Hub</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
  <style>
    :root {
      --bg: #090d16;
      --card-bg: rgba(17, 24, 39, 0.7);
      --card-border: rgba(255, 255, 255, 0.08);
      --card-hover: rgba(255, 255, 255, 0.12);
      --text: #f3f4f6;
      --text-muted: #9ca3af;
      --lovable: #ec4899;
      --lovable-gradient: linear-gradient(135deg, #ec4899 0%, #8b5cf6 100%);
      --uscreen: #06b6d4;
      --uscreen-gradient: linear-gradient(135deg, #06b6d4 0%, #3b82f6 100%);
      --meta: #0081fb;
      --meta-gradient: linear-gradient(135deg, #0081fb 0%, #00c6ff 100%);
      --yungas: #f59e0b;
      --yungas-gradient: linear-gradient(135deg, #f59e0b 0%, #ef4444 100%);
      --sults: #06b6d4;
      --sults-gradient: linear-gradient(135deg, #06b6d4 0%, #3b82f6 100%);
      --omie: #10b981;
      --omie-gradient: linear-gradient(135deg, #10b981 0%, #059669 100%);
      --rdstation: #00b8d9;
      --rdstation-gradient: linear-gradient(135deg, #00b8d9 0%, #2563eb 100%);
      --whatsapp: #25d366;
      --whatsapp-gradient: linear-gradient(135deg, #25d366 0%, #128c7e 100%);
      --pipedrive: #017737;
      --pipedrive-gradient: linear-gradient(135deg, #017737 0%, #16a34a 100%);
      --shopify: #95bf47;
      --shopify-gradient: linear-gradient(135deg, #95bf47 0%, #5e8e3e 100%);
      --success: #10b981;
      --warning: #f59e0b;
      --danger: #ef4444;
      --radius: 14px;
    }

    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Outfit', -apple-system, BlinkMacSystemFont, sans-serif;
      background: var(--bg);
      background-image: 
        radial-gradient(at 0% 0%, rgba(236, 72, 153, 0.12) 0px, transparent 50%),
        radial-gradient(at 100% 100%, rgba(6, 182, 212, 0.12) 0px, transparent 50%);
      color: var(--text);
      min-height: 100vh;
      display: flex;
      flex-direction: column;
    }

    .container {
      max-width: 1200px;
      margin: 0 auto;
      padding: 28px 20px;
      width: 100%;
    }

    /* Header */
    header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding-bottom: 24px;
      border-bottom: 1px solid var(--card-border);
      margin-bottom: 32px;
      flex-wrap: wrap;
      gap: 16px;
    }

    .brand {
      display: flex;
      align-items: center;
      gap: 14px;
    }

    .logo-badge {
      width: 44px;
      height: 44px;
      border-radius: 12px;
      background: linear-gradient(135deg, #8b5cf6, #ec4899);
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 22px;
      box-shadow: 0 4px 20px rgba(139, 92, 246, 0.4);
    }

    .brand-title h1 {
      font-size: 22px;
      font-weight: 700;
      letter-spacing: -0.02em;
      background: linear-gradient(to right, #fff, #cbd5e1);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }

    .brand-title p {
      font-size: 13px;
      color: var(--text-muted);
    }

    .header-actions {
      display: flex;
      align-items: center;
      gap: 12px;
    }

    .btn {
      padding: 10px 18px;
      border-radius: 10px;
      font-size: 14px;
      font-weight: 600;
      cursor: pointer;
      border: none;
      display: inline-flex;
      align-items: center;
      gap: 8px;
      transition: all 0.2s ease;
      text-decoration: none;
    }

    .btn-primary {
      background: linear-gradient(135deg, #3b82f6, #6366f1);
      color: white;
      box-shadow: 0 4px 14px rgba(99, 102, 241, 0.3);
    }
    .btn-primary:hover {
      transform: translateY(-1px);
      box-shadow: 0 6px 20px rgba(99, 102, 241, 0.45);
    }

    .btn-secondary {
      background: rgba(255, 255, 255, 0.06);
      color: var(--text);
      border: 1px solid var(--card-border);
    }
    .btn-secondary:hover {
      background: rgba(255, 255, 255, 0.1);
      border-color: var(--card-hover);
    }

    .btn-sm {
      padding: 6px 12px;
      font-size: 12px;
      border-radius: 8px;
    }

    .btn-lovable {
      background: var(--lovable-gradient);
      color: white;
      box-shadow: 0 4px 14px rgba(236, 72, 153, 0.35);
    }
    .btn-lovable:hover {
      transform: translateY(-1px);
      box-shadow: 0 6px 20px rgba(236, 72, 153, 0.5);
    }

    .btn-uscreen {
      background: var(--uscreen-gradient);
      color: white;
      box-shadow: 0 4px 14px rgba(6, 182, 212, 0.35);
    }
    .btn-uscreen:hover {
      transform: translateY(-1px);
      box-shadow: 0 6px 20px rgba(6, 182, 212, 0.5);
    }

    .btn-meta {
      background: var(--meta-gradient);
      color: white;
      box-shadow: 0 4px 14px rgba(0, 129, 251, 0.35);
    }
    .btn-meta:hover {
      transform: translateY(-1px);
      box-shadow: 0 6px 20px rgba(0, 129, 251, 0.5);
    }

    .btn-danger-outline {
      background: transparent;
      color: #f87171;
      border: 1px solid rgba(239, 68, 68, 0.3);
    }
    .btn-danger-outline:hover {
      background: rgba(239, 68, 68, 0.15);
      border-color: var(--danger);
    }

    /* Toast Notification */
    .toast-banner {
      padding: 14px 20px;
      border-radius: 12px;
      margin-bottom: 24px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      animation: slideDown 0.3s ease;
    }
    .toast-success {
      background: rgba(16, 185, 129, 0.15);
      border: 1px solid rgba(16, 185, 129, 0.35);
      color: #34d399;
    }
    .toast-error {
      background: rgba(239, 68, 68, 0.15);
      border: 1px solid rgba(239, 68, 68, 0.35);
      color: #f87171;
    }

    /* Stats bar */
    .stats-bar {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 16px;
      margin-bottom: 32px;
    }

    .stat-card {
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      border-radius: var(--radius);
      padding: 18px 20px;
      backdrop-filter: blur(12px);
      display: flex;
      align-items: center;
      gap: 16px;
    }

    .stat-icon {
      width: 44px;
      height: 44px;
      border-radius: 10px;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 20px;
    }

    .stat-meta h3 {
      font-size: 20px;
      font-weight: 700;
    }
    .stat-meta p {
      font-size: 13px;
      color: var(--text-muted);
    }

    /* Tenant Grid */
    .tenants-grid {
      display: flex;
      flex-direction: column;
      gap: 24px;
    }

    .tenant-card {
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      border-radius: var(--radius);
      padding: 24px;
      backdrop-filter: blur(14px);
      transition: border-color 0.2s ease;
    }
    .tenant-card:hover {
      border-color: var(--card-hover);
    }

    .tenant-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 12px;
      padding-bottom: 18px;
      border-bottom: 1px solid var(--card-border);
      margin-bottom: 20px;
    }

    .tenant-info {
      display: flex;
      align-items: center;
      gap: 12px;
    }

    .tenant-title {
      font-size: 18px;
      font-weight: 700;
    }

    .tenant-badge {
      background: rgba(255, 255, 255, 0.08);
      color: #cbd5e1;
      padding: 4px 10px;
      border-radius: 20px;
      font-size: 12px;
      font-family: 'JetBrains Mono', monospace;
    }

    .api-key-box {
      display: flex;
      align-items: center;
      gap: 8px;
      background: rgba(0, 0, 0, 0.4);
      padding: 6px 12px;
      border-radius: 8px;
      border: 1px solid var(--card-border);
      font-family: 'JetBrains Mono', monospace;
      font-size: 12px;
      color: #94a3b8;
    }

    /* Services inside Tenant */
    .services-container {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
      gap: 20px;
    }

    .service-box {
      background: rgba(0, 0, 0, 0.25);
      border: 1px solid var(--card-border);
      border-radius: 12px;
      padding: 20px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      position: relative;
      overflow: hidden;
    }

    .service-box::before {
      content: '';
      position: absolute;
      top: 0;
      left: 0;
      right: 0;
      height: 3px;
    }

    .service-lovable::before {
      background: var(--lovable-gradient);
    }

    .service-uscreen::before {
      background: var(--uscreen-gradient);
    }

    .service-meta::before {
      background: var(--meta-gradient);
    }

    .service-yungas::before {
      background: var(--yungas-gradient);
    }

    .btn-yungas {
      background: var(--yungas-gradient);
      color: #fff;
      border: none;
      cursor: pointer;
    }
    .btn-yungas:hover {
      filter: brightness(1.1);
    }

    .service-sults::before {
      background: var(--sults-gradient);
    }

    .btn-sults {
      background: var(--sults-gradient);
      color: #fff;
      border: none;
      cursor: pointer;
    }
    .btn-sults:hover {
      filter: brightness(1.1);
    }

    .service-omie::before {
      background: var(--omie-gradient);
    }

    .btn-omie {
      background: var(--omie-gradient);
      color: #fff;
      border: none;
      cursor: pointer;
    }
    .btn-omie:hover {
      filter: brightness(1.1);
    }

    .service-rdstation::before {
      background: var(--rdstation-gradient);
    }

    .btn-rdstation {
      background: var(--rdstation-gradient);
      color: #fff;
      border: none;
      cursor: pointer;
    }
    .btn-rdstation:hover {
      filter: brightness(1.1);
    }

    .service-whatsapp::before {
      background: var(--whatsapp-gradient);
    }

    .btn-whatsapp {
      background: var(--whatsapp-gradient);
      color: #fff;
      border: none;
      cursor: pointer;
    }
    .btn-whatsapp:hover {
      filter: brightness(1.1);
    }

    .service-pipedrive::before {
      background: var(--pipedrive-gradient);
    }

    .btn-pipedrive {
      background: var(--pipedrive-gradient);
      color: #fff;
      border: none;
      cursor: pointer;
    }
    .btn-pipedrive:hover {
      filter: brightness(1.1);
    }

    .service-shopify::before {
      background: var(--shopify-gradient);
    }

    .btn-shopify {
      background: var(--shopify-gradient);
      color: #fff;
      border: none;
      cursor: pointer;
    }
    .btn-shopify:hover {
      filter: brightness(1.1);
    }

    .service-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 14px;
    }

    .service-name {
      display: flex;
      align-items: center;
      gap: 10px;
      font-size: 16px;
      font-weight: 600;
    }

    .status-pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 4px 10px;
      border-radius: 20px;
      font-size: 12px;
      font-weight: 500;
    }

    .status-connected {
      background: rgba(16, 185, 129, 0.15);
      color: #34d399;
      border: 1px solid rgba(16, 185, 129, 0.3);
    }
    .status-connected::before {
      content: '';
      width: 7px;
      height: 7px;
      background: #10b981;
      border-radius: 50%;
      box-shadow: 0 0 8px #10b981;
    }

    .status-disconnected {
      background: rgba(239, 68, 68, 0.12);
      color: #f87171;
      border: 1px solid rgba(239, 68, 68, 0.25);
    }
    .status-disconnected::before {
      content: '';
      width: 7px;
      height: 7px;
      background: #ef4444;
      border-radius: 50%;
    }

    .service-details {
      font-size: 13px;
      color: var(--text-muted);
      margin-bottom: 18px;
      line-height: 1.6;
    }

    .service-actions {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
    }

    /* Modal */
    .modal-overlay {
      position: fixed;
      top: 0; left: 0; right: 0; bottom: 0;
      background: rgba(0, 0, 0, 0.75);
      backdrop-filter: blur(8px);
      display: none;
      align-items: center;
      justify-content: center;
      z-index: 1000;
      padding: 20px;
    }

    .modal-card {
      background: #111827;
      border: 1px solid var(--card-border);
      border-radius: var(--radius);
      max-width: 650px;
      width: 100%;
      padding: 28px;
      box-shadow: 0 20px 40px rgba(0,0,0,0.6);
      max-height: 85vh;
      overflow-y: auto;
    }

    .modal-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 20px;
    }

    .modal-header h2 {
      font-size: 20px;
      font-weight: 700;
    }

    .close-btn {
      background: none;
      border: none;
      color: var(--text-muted);
      font-size: 20px;
      cursor: pointer;
    }

    .form-group {
      margin-bottom: 16px;
    }

    .form-group label {
      display: block;
      font-size: 13px;
      font-weight: 500;
      color: #cbd5e1;
      margin-bottom: 6px;
    }

    .form-control {
      width: 100%;
      padding: 10px 14px;
      background: rgba(0, 0, 0, 0.4);
      border: 1px solid var(--card-border);
      border-radius: 8px;
      color: white;
      font-size: 14px;
      font-family: inherit;
    }
    .form-control:focus {
      outline: none;
      border-color: #6366f1;
    }

    /* Code Snippet Box */
    .code-block {
      background: #060911;
      border: 1px solid var(--card-border);
      border-radius: 8px;
      padding: 14px;
      font-family: 'JetBrains Mono', monospace;
      font-size: 12px;
      color: #e2e8f0;
      overflow-x: auto;
      position: relative;
      margin-top: 10px;
      white-space: pre-wrap;
      word-break: break-all;
    }

    .copy-snippet-btn {
      position: absolute;
      top: 8px;
      right: 8px;
      background: rgba(255, 255, 255, 0.1);
      border: none;
      color: #fff;
      padding: 4px 8px;
      border-radius: 6px;
      font-size: 11px;
      cursor: pointer;
    }

    @keyframes slideDown {
      from { opacity: 0; transform: translateY(-10px); }
      to { opacity: 1; transform: translateY(0); }
    }

    @keyframes spin {
      to { transform: rotate(360deg); }
    }
  </style>
</head>
<body>

  <div class="container">
    <!-- Header -->
    <header>
      <div class="brand">
        <div class="logo-badge">⚡</div>
        <div class="brand-title">
          <h1>MCP Multi-Tenant Bridge</h1>
          <p>Gateway unificado Lovable, Uscreen, Meta Ads, Yungas, Sults, Omie ERP, RD Station &amp; WhatsApp com isolamento total</p>
        </div>
      </div>
      <div class="header-actions">
        <button class="btn btn-secondary" onclick="openApiKeyModal()">🔑 Trocar API Key</button>
        <button id="btn-logout" class="btn btn-danger-outline" style="display: none;" onclick="logoutDashboard()">🚪 Sair</button>
        <button id="btn-new-tenant" class="btn btn-primary" onclick="openNewTenantModal()">+ Novo Tenant</button>
      </div>
    </header>

    <!-- Notification Toast if redirected from OAuth -->
    <div id="toast-container"></div>

    <!-- Stats Bar -->
    <div class="stats-bar">
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(236, 72, 153, 0.15); color: #ec4899;">💖</div>
        <div class="stat-meta">
          <h3 id="stat-lovable-connected">0</h3>
          <p>Contas Lovable Ativas</p>
        </div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(6, 182, 212, 0.15); color: #06b6d4;">📺</div>
        <div class="stat-meta">
          <h3 id="stat-uscreen-connected">0</h3>
          <p>Contas Uscreen Ativas</p>
        </div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(0, 129, 251, 0.15); color: #0081fb;">📢</div>
        <div class="stat-meta">
          <h3 id="stat-meta-connected">0</h3>
          <p>Contas Meta Ads Ativas</p>
        </div>
      </div>
      <div id="stat-card-tenants" class="stat-card">
        <div class="stat-icon" style="background: rgba(16, 185, 129, 0.15); color: #10b981;">🛡️</div>
        <div class="stat-meta">
          <h3 id="stat-total-tenants">0</h3>
          <p>Tenants Registrados</p>
        </div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(245, 158, 11, 0.15); color: #f59e0b;">🏢</div>
        <div class="stat-meta">
          <h3 id="stat-yungas-connected">0</h3>
          <p>Contas Yungas Ativas</p>
        </div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(6, 182, 212, 0.15); color: #06b6d4;">🧩</div>
        <div class="stat-meta">
          <h3 id="stat-sults-connected">0</h3>
          <p>Contas Sults Ativas</p>
        </div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(16, 185, 129, 0.15); color: #10b981;">📊</div>
        <div class="stat-meta">
          <h3 id="stat-omie-connected">0</h3>
          <p>Contas Omie Ativas</p>
        </div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(0, 184, 217, 0.15); color: #00b8d9;">🚀</div>
        <div class="stat-meta">
          <h3 id="stat-rdstation-connected">0</h3>
          <p>Contas RD Station Ativas</p>
        </div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(37, 211, 102, 0.15); color: #25d366;">💬</div>
        <div class="stat-meta">
          <h3 id="stat-whatsapp-connected">0</h3>
          <p>Contas WhatsApp Ativas</p>
        </div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(22, 163, 74, 0.15); color: #22c55e;">🎯</div>
        <div class="stat-meta">
          <h3 id="stat-pipedrive-connected">0</h3>
          <p>Contas Pipedrive Ativas</p>
        </div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(149, 191, 71, 0.18); color: #95bf47;">🛍️</div>
        <div class="stat-meta">
          <h3 id="stat-shopify-connected">0</h3>
          <p>Lojas Shopify Ativas</p>
        </div>
      </div>
    </div>

    <!-- Tenants Section -->
    <h2 id="section-tenants-title" style="font-size: 18px; margin-bottom: 16px; font-weight: 600;">Seus Tenants &amp; Conexões</h2>
    <div id="tenants-list" class="tenants-grid">
      <div style="text-align: center; padding: 40px; color: var(--text-muted);">
        Carregando status dos tenants...
      </div>
    </div>
  </div>

  <!-- Modal: Novo Tenant -->
  <div id="modal-new-tenant" class="modal-overlay">
    <div class="modal-card">
      <div class="modal-header">
        <h2>Criar Novo Tenant</h2>
        <button class="close-btn" onclick="closeModal('modal-new-tenant')">&times;</button>
      </div>
      <form id="form-new-tenant" onsubmit="handleCreateTenant(event)">
        <div class="form-group">
          <label>Identificador Único (Slug)</label>
          <input type="text" id="new-tenant-id" class="form-control" placeholder="ex: cliente_acme ou filial_sp" required>
        </div>
        <div class="form-group">
          <label>Nome Amigável</label>
          <input type="text" id="new-tenant-name" class="form-control" placeholder="ex: Acme Corp" required>
        </div>
        <div class="form-group">
          <label>API Key Personalizada (Opcional - deixe vazio para gerar automático)</label>
          <input type="text" id="new-tenant-key" class="form-control" placeholder="sk_...">
        </div>
        <div style="display: flex; justify-content: flex-end; gap: 10px; margin-top: 24px;">
          <button type="button" class="btn btn-secondary" onclick="closeModal('modal-new-tenant')">Cancelar</button>
          <button type="submit" class="btn btn-primary">Salvar Tenant</button>
        </div>
      </form>
    </div>
  </div>

  <!-- Modal: Login Yungas -->
  <div id="modal-yungas" class="modal-overlay">
    <div class="modal-card">
      <div class="modal-header">
        <h2 id="yungas-modal-title">Login Yungas</h2>
        <button class="close-btn" onclick="closeModal('modal-yungas')">&times;</button>
      </div>
      <p style="font-size: 13px; color: var(--text-muted); margin-bottom: 16px;">
        Credenciais fornecidas pelo suporte da Yungas (suporte@yungas.com.br). O token é gerado e renovado automaticamente.
      </p>
      <form id="form-yungas" onsubmit="handleYungasLogin(event)">
        <input type="hidden" id="yungas-tenant">
        <div class="form-group">
          <label>Client ID</label>
          <input type="text" id="yungas-client-id" class="form-control" autocomplete="off" required>
        </div>
        <div class="form-group">
          <label>Client Secret</label>
          <input type="password" id="yungas-client-secret" class="form-control" autocomplete="new-password" required>
        </div>
        <div class="form-group">
          <label>Ambiente</label>
          <select id="yungas-env" class="form-control">
            <option value="production">Production (app.yungas.com.br)</option>
            <option value="staging">Staging (staging.yungas.com.br)</option>
          </select>
        </div>
        <div class="form-group">
          <label>Scopes (opcional - vazio = todos, separados por espaço)</label>
          <input type="text" id="yungas-scopes" class="form-control" placeholder="ticket.all user.all franchise.all ...">
        </div>
        <div class="form-group">
          <label>PEX API Key (opcional - habilita as tools yungas_pex_*)</label>
          <input type="password" id="yungas-pex-key" class="form-control" autocomplete="new-password">
        </div>
        <div style="display: flex; justify-content: flex-end; gap: 10px; margin-top: 24px;">
          <button type="button" class="btn btn-secondary" onclick="closeModal('modal-yungas')">Cancelar</button>
          <button type="submit" class="btn btn-yungas">Entrar / Validar</button>
        </div>
      </form>
    </div>
  </div>

  <!-- Modal: Credenciais Sults -->
  <div id="modal-sults" class="modal-overlay">
    <div class="modal-card">
      <div class="modal-header">
        <h2 id="sults-modal-title">Credenciais Sults</h2>
        <button class="close-btn" onclick="closeModal('modal-sults')">&times;</button>
      </div>
      <p style="font-size: 13px; color: var(--text-muted); margin-bottom: 16px;">
        Tokens gerados em <strong>Segurança &gt; API &gt; Gestão de Tokens</strong> na Sults. Informe ao menos um dos dois tokens (v1 e v2 são independentes).
      </p>
      <form id="form-sults" onsubmit="handleSultsLogin(event)">
        <input type="hidden" id="sults-tenant">
        <div class="form-group">
          <label>Token API v1 (opcional - habilita as 27 tools sults_v1_*)</label>
          <input type="password" id="sults-token-v1" class="form-control" autocomplete="new-password" placeholder="Token estático da API v1">
        </div>
        <div class="form-group">
          <label>Token API v2 (opcional - habilita as 61 tools sults_v2_*)</label>
          <input type="password" id="sults-token-v2" class="form-control" autocomplete="new-password" placeholder="Token estático da API v2">
        </div>
        <div style="display: flex; justify-content: flex-end; gap: 10px; margin-top: 24px;">
          <button type="button" class="btn btn-secondary" onclick="closeModal('modal-sults')">Cancelar</button>
          <button type="submit" class="btn btn-sults">Validar &amp; Salvar</button>
        </div>
      </form>
    </div>
  </div>

  <!-- Modal: Credenciais Omie ERP -->
  <div id="modal-omie" class="modal-overlay">
    <div class="modal-card">
      <div class="modal-header">
        <h2 id="omie-modal-title">Credenciais Omie ERP</h2>
        <button class="close-btn" onclick="closeModal('modal-omie')">&times;</button>
      </div>
      <p style="font-size: 13px; color: var(--text-muted); margin-bottom: 16px;">
        Credenciais geradas em <strong>Meus Aplicativos</strong> no Portal do Desenvolvedor Omie (<code>developer.omie.com.br</code>).
      </p>
      <form id="form-omie" onsubmit="handleOmieLogin(event)">
        <input type="hidden" id="omie-tenant">
        <div class="form-group">
          <label>APP_KEY</label>
          <input type="text" id="omie-app-key" class="form-control" autocomplete="off" placeholder="Chave do aplicativo Omie" required>
        </div>
        <div class="form-group">
          <label>APP_SECRET</label>
          <input type="password" id="omie-app-secret" class="form-control" autocomplete="new-password" placeholder="Segredo do aplicativo Omie" required>
        </div>
        <div style="display: flex; justify-content: flex-end; gap: 10px; margin-top: 24px;">
          <button type="button" class="btn btn-secondary" onclick="closeModal('modal-omie')">Cancelar</button>
          <button type="submit" class="btn btn-omie">Validar &amp; Salvar</button>
        </div>
      </form>
    </div>
  </div>

  <!-- Modal: Credenciais RD Station -->
  <div id="modal-rdstation" class="modal-overlay">
    <div class="modal-card">
      <div class="modal-header">
        <h2 id="rdstation-modal-title">Configurar App RD Station</h2>
        <button class="close-btn" onclick="closeModal('modal-rdstation')">&times;</button>
      </div>
      <p style="font-size: 13px; color: var(--text-muted); margin-bottom: 14px;">
        Informe <strong>Client ID</strong> e <strong>Client Secret</strong> do aplicativo na RD Station App Store (ou deixe em branco se já estiverem no <code>.env</code>).<br>
        URL de Callback deste tenant: <code id="rdstation-callback-url" style="color: #7dd3fc;"></code>
        <button type="button" class="copy-snippet-btn" style="margin-left: 6px;" onclick="copyText(document.getElementById('rdstation-callback-url').innerText)">Copiar</button>
      </p>
      <form id="form-rdstation" onsubmit="handleRdStationSave(event)">
        <input type="hidden" id="rdstation-tenant">
        <div class="form-group">
          <label>Client ID (opcional se definido em RDSTATION_CLIENT_ID)</label>
          <input type="text" id="rdstation-client-id" class="form-control" autocomplete="off" placeholder="Client ID do app RD Station">
        </div>
        <div class="form-group">
          <label>Client Secret (opcional se definido em RDSTATION_CLIENT_SECRET)</label>
          <input type="password" id="rdstation-client-secret" class="form-control" autocomplete="new-password" placeholder="Client Secret do app RD Station">
        </div>
        <div class="form-group">
          <label>Redirect URI customizada (opcional — padrão: /oauth/callback/{tenant})</label>
          <input type="text" id="rdstation-redirect-uri" class="form-control" autocomplete="off" placeholder="Deixe vazio para usar a URL de callback do tenant acima">
        </div>
        <div class="form-group">
          <label>Refresh Token (opcional — conecte direto sem abrir o OAuth no navegador)</label>
          <input type="password" id="rdstation-refresh-token" class="form-control" autocomplete="new-password" placeholder="Deixe vazio para autorizar via OAuth 1-Click">
        </div>
        <div style="display: flex; justify-content: flex-end; gap: 10px; margin-top: 24px;">
          <button type="button" class="btn btn-secondary" onclick="closeModal('modal-rdstation')">Cancelar</button>
          <button type="submit" class="btn btn-rdstation">Salvar &amp; Autorizar</button>
        </div>
      </form>
    </div>
  </div>

  <!-- Modal: Credenciais WhatsApp (Evolution API v2) -->
  <div id="modal-whatsapp" class="modal-overlay">
    <div class="modal-card">
      <div class="modal-header">
        <h2 id="whatsapp-modal-title">Configurar WhatsApp (Evolution API)</h2>
        <button class="close-btn" onclick="closeModal('modal-whatsapp')">&times;</button>
      </div>
      <p style="font-size: 13px; color: var(--text-muted); margin-bottom: 14px;">
        Vincule uma instância da sua <strong>Evolution API v2</strong>. Deixe URL e API Key em branco se já estiverem configuradas globalmente no <code>.env</code>.<br>
        Webhook para configurar na Evolution API: <code id="whatsapp-webhook-url" style="color: #86efac;"></code>
        <button type="button" class="copy-snippet-btn" style="margin-left: 6px;" onclick="copyText(document.getElementById('whatsapp-webhook-url').innerText)">Copiar</button>
      </p>
      <form id="form-whatsapp" onsubmit="handleWhatsAppSave(event)">
        <input type="hidden" id="whatsapp-tenant">
        <div class="form-group">
          <label>Nome da Instância na Evolution API</label>
          <input type="text" id="whatsapp-instance" class="form-control" autocomplete="off" placeholder="ex: cliente_acme" required>
        </div>
        <div class="form-group">
          <label>URL da Evolution API (opcional se definida em EVOLUTION_API_URL)</label>
          <input type="url" id="whatsapp-url" class="form-control" autocomplete="off" placeholder="https://evolution.seudominio.com">
        </div>
        <div class="form-group">
          <label>API Key da Evolution API (opcional se definida em EVOLUTION_API_KEY)</label>
          <input type="password" id="whatsapp-apikey" class="form-control" autocomplete="new-password" placeholder="API Key global ou da instância">
        </div>
        <div style="display: flex; justify-content: flex-end; gap: 10px; margin-top: 24px;">
          <button type="button" class="btn btn-secondary" onclick="closeModal('modal-whatsapp')">Cancelar</button>
          <button type="submit" class="btn btn-whatsapp">Validar &amp; Salvar</button>
        </div>
      </form>
    </div>
  </div>

  <!-- Modal: QR Code WhatsApp -->
  <div id="modal-whatsapp-qr" class="modal-overlay">
    <div class="modal-card" style="max-width: 440px; text-align: center;">
      <div class="modal-header">
        <h2 id="whatsapp-qr-title">Parear WhatsApp (QR Code)</h2>
        <button class="close-btn" onclick="closeModal('modal-whatsapp-qr')">&times;</button>
      </div>
      <div id="whatsapp-qr-body" style="padding: 16px 0; color: var(--text-muted);">
        Consultando Evolution API...
      </div>
      <div style="display: flex; justify-content: flex-end; gap: 10px; margin-top: 12px;">
        <button type="button" class="btn btn-secondary" onclick="closeModal('modal-whatsapp-qr')">Fechar</button>
      </div>
    </div>
  </div>

  <!-- Modal: Credenciais Pipedrive -->
  <div id="modal-pipedrive" class="modal-overlay">
    <div class="modal-card">
      <div class="modal-header">
        <h2 id="pipedrive-modal-title">Configurar Pipedrive CRM</h2>
        <button class="close-btn" onclick="closeModal('modal-pipedrive')">&times;</button>
      </div>
      <p style="font-size: 13px; color: var(--text-muted); margin-bottom: 14px;">
        <strong>Modo rápido (API Token):</strong> gere em <em>Configurações &gt; Preferências pessoais &gt; API</em> no Pipedrive.<br>
        <strong>Modo OAuth 2.0 (opcional):</strong> deixe o API Token vazio e informe <code>Client ID</code> + <code>Client Secret</code> do Pipedrive Developer Hub.<br>
        Callback URL OAuth: <code id="pipedrive-callback-url" style="color: #86efac;"></code>
        <button type="button" class="copy-snippet-btn" style="margin-left: 6px;" onclick="copyText(document.getElementById('pipedrive-callback-url').innerText)">Copiar</button>
      </p>
      <form id="form-pipedrive" onsubmit="handlePipedriveSave(event)">
        <input type="hidden" id="pipedrive-tenant">
        <div class="form-group">
          <label>API Token Pessoal (recomendado — conexão instantânea)</label>
          <input type="password" id="pipedrive-api-token" class="form-control" autocomplete="new-password" placeholder="Seu Personal API Token do Pipedrive">
        </div>
        <div class="form-group">
          <label>Domínio da Empresa (opcional — detectado automaticamente)</label>
          <input type="text" id="pipedrive-api-domain" class="form-control" autocomplete="off" placeholder="ex: suaempresa.pipedrive.com">
        </div>
        <div style="border-top: 1px solid rgba(255,255,255,0.08); margin: 16px 0 12px; padding-top: 12px; font-size: 12px; color: var(--text-muted);">
          Ou use OAuth 2.0 (caso queira conectar via App do Developer Hub):
        </div>
        <div class="form-group">
          <label>OAuth Client ID (opcional)</label>
          <input type="text" id="pipedrive-client-id" class="form-control" autocomplete="off" placeholder="Client ID do app Pipedrive">
        </div>
        <div class="form-group">
          <label>OAuth Client Secret (opcional)</label>
          <input type="password" id="pipedrive-client-secret" class="form-control" autocomplete="new-password" placeholder="Client Secret do app Pipedrive">
        </div>
        <div style="display: flex; justify-content: flex-end; gap: 10px; margin-top: 24px;">
          <button type="button" class="btn btn-secondary" onclick="closeModal('modal-pipedrive')">Cancelar</button>
          <button type="submit" class="btn btn-pipedrive">Validar &amp; Conectar</button>
        </div>
      </form>
    </div>
  </div>

  <!-- Modal: Credenciais Shopify -->
  <div id="modal-shopify" class="modal-overlay">
    <div class="modal-card">
      <div class="modal-header">
        <h2 id="shopify-modal-title">Configurar Shopify Admin API</h2>
        <button class="close-btn" onclick="closeModal('modal-shopify')">&times;</button>
      </div>
      <p style="font-size: 13px; color: var(--text-muted); margin-bottom: 14px;">
        <strong>Modo 1 (Access Token):</strong> cole o Admin API Access Token (<code>shpat_...</code>).<br>
        <strong>Modo 2 (Dev Dashboard — Client Credentials):</strong> informe <code>Client ID</code> e <code>Client Secret</code>; o proxy renova automaticamente o token de 24h.<br>
        Versionamento trimestral: <a href="https://shopify.dev/docs/api/usage/versioning" target="_blank" style="color: #bef264;">shopify.dev/docs/api/usage/versioning</a>.
      </p>
      <form id="form-shopify" onsubmit="handleShopifySave(event)">
        <input type="hidden" id="shopify-tenant">
        <div class="form-group">
          <label>Domínio da Loja Shopify</label>
          <input type="text" id="shopify-shop-domain" class="form-control" autocomplete="off" placeholder="ex: minhaloja.myshopify.com" required>
        </div>
        <div class="form-group">
          <label>Versão da API (trimestral YYYY-MM)</label>
          <input type="text" id="shopify-api-version" class="form-control" autocomplete="off" value="2026-10" placeholder="ex: 2026-10, 2026-07, 2026-04">
        </div>
        <div class="form-group">
          <label>Admin API Access Token (opcional se usar Client Credentials)</label>
          <input type="password" id="shopify-access-token" class="form-control" autocomplete="new-password" placeholder="shpat_...">
        </div>
        <div style="border-top: 1px solid rgba(255,255,255,0.08); margin: 16px 0 12px; padding-top: 12px; font-size: 12px; color: var(--text-muted);">
          Ou use Client Credentials Grant (Shopify Dev Dashboard — renovação automática 24h):
        </div>
        <div class="form-group">
          <label>Client ID (opcional)</label>
          <input type="text" id="shopify-client-id" class="form-control" autocomplete="off" placeholder="Client ID do app Shopify">
        </div>
        <div class="form-group">
          <label>Client Secret (opcional)</label>
          <input type="password" id="shopify-client-secret" class="form-control" autocomplete="new-password" placeholder="Client Secret do app Shopify">
        </div>
        <div style="display: flex; justify-content: flex-end; gap: 10px; margin-top: 24px;">
          <button type="button" class="btn btn-secondary" onclick="closeModal('modal-shopify')">Cancelar</button>
          <button type="submit" class="btn btn-shopify">Validar &amp; Conectar</button>
        </div>
      </form>
    </div>
  </div>

  <!-- Modal: Setup / Configuração do Agente -->
  <div id="modal-agent-setup" class="modal-overlay">
    <div class="modal-card">
      <div class="modal-header">
        <h2 id="setup-modal-title">Configurar Agente de IA</h2>
        <button class="close-btn" onclick="closeModal('modal-agent-setup')">&times;</button>
      </div>
      <p style="font-size: 14px; color: var(--text-muted); margin-bottom: 16px;">
        Use estes detalhes no seu framework de agentes (N8N, Flowise, LangChain, Cursor ou cURL). As requisições serão roteadas com total isolamento.
      </p>

      <div class="form-group">
        <label>⭐ URL MCP nativa (Streamable HTTP) — use com token fixo:</label>
        <div class="code-block" id="setup-mcp-url"></div>
      </div>

      <div class="form-group">
        <label>Config para clientes MCP (Claude / Cursor / VS Code):</label>
        <div class="code-block" id="setup-mcp-json"></div>
      </div>

      <div class="form-group">
        <label>URL para Listar Ferramentas (GET):</label>
        <div class="code-block" id="setup-url-list"></div>
      </div>

      <div class="form-group">
        <label>URL para Executar Ferramenta (POST):</label>
        <div class="code-block" id="setup-url-call"></div>
      </div>

      <div class="form-group">
        <label>Header de Autenticação Necessário:</label>
        <div class="code-block" id="setup-header"></div>
      </div>

      <div class="form-group">
        <label>Exemplo de Chamada cURL:</label>
        <div class="code-block" id="setup-curl"></div>
      </div>

      <div style="display: flex; justify-content: flex-end; margin-top: 20px;">
        <button class="btn btn-secondary" onclick="closeModal('modal-agent-setup')">Fechar</button>
      </div>
    </div>
  </div>

  <!-- Modal: Login / API Key -->
  <div id="modal-login" class="modal-overlay">
    <div class="modal-card" style="max-width: 440px;">
      <div class="modal-header">
        <h2>🔑 Acessar Painel</h2>
        <button class="close-btn" onclick="closeModal('modal-login')">&times;</button>
      </div>
      <p style="font-size: 13px; color: var(--text-muted); margin-bottom: 16px;">
        Informe sua <strong>API Key do Tenant</strong> para gerenciar apenas suas conexões, ou a <strong>Master Key</strong> para acesso administrativo.
      </p>
      <div id="login-error" style="display: none; background: rgba(239, 68, 68, 0.12); border: 1px solid rgba(239, 68, 68, 0.35); color: #fca5a5; padding: 10px 12px; border-radius: 8px; font-size: 13px; margin-bottom: 14px;"></div>
      <form id="form-login" onsubmit="handleLoginSubmit(event)">
        <div class="form-group">
          <label>API Key</label>
          <input type="password" id="login-api-key" class="form-control" autocomplete="off" placeholder="sk_... ou Master Key" required>
        </div>
        <div style="display: flex; justify-content: flex-end; gap: 10px; margin-top: 20px;">
          <button type="button" class="btn btn-secondary" onclick="closeModal('modal-login')">Cancelar</button>
          <button type="submit" class="btn btn-primary">Entrar</button>
        </div>
      </form>
    </div>
  </div>

  <!-- Modal: Visualizador de Ferramentas -->
  <div id="modal-tools" class="modal-overlay">
    <div class="modal-card" style="max-width: 750px;">
      <div class="modal-header">
        <h2 id="tools-modal-title">Ferramentas Disponíveis</h2>
        <button class="close-btn" onclick="closeModal('modal-tools')">&times;</button>
      </div>
      <div id="tools-modal-content" style="max-height: 60vh; overflow-y: auto;">
        <p style="color: var(--text-muted);">Consultando ferramentas no servidor MCP oficial...</p>
      </div>
      <div style="display: flex; justify-content: flex-end; margin-top: 20px;">
        <button class="btn btn-secondary" onclick="closeModal('modal-tools')">Fechar</button>
      </div>
    </div>
  </div>

  <script>
    // Recupera Master Key salva no navegador se houver
    let masterKey = localStorage.getItem('mcp_master_key') || '';

    // Verifica parâmetros de URL (?key=... para acesso direto do tenant e feedback pós-OAuth)
    window.addEventListener('DOMContentLoaded', () => {
      const urlParams = new URLSearchParams(window.location.search);
      const urlKey = urlParams.get('key') || urlParams.get('api_key');
      const connected = urlParams.get('connected');
      const tenant = urlParams.get('tenant');
      const error = urlParams.get('error');

      if (urlKey) {
        masterKey = urlKey.trim();
        localStorage.setItem('mcp_master_key', masterKey);
        window.history.replaceState({}, document.title, window.location.pathname);
      }

      if (connected) {
        showToast(`🎉 Sucesso! Serviço ${connected.toUpperCase()} conectado para o tenant "${tenant}".`, 'success');
        window.history.replaceState({}, document.title, window.location.pathname);
      } else if (error) {
        showToast(`❌ Falha na autorização: ${error}`, 'error');
        window.history.replaceState({}, document.title, window.location.pathname);
      }

      loadTenantsData();
    });

    function showToast(message, type = 'success') {
      const container = document.getElementById('toast-container');
      container.innerHTML = `
        <div class="toast-banner ${type === 'success' ? 'toast-success' : 'toast-error'}">
          <span>${message}</span>
          <button style="background:none; border:none; color:inherit; cursor:pointer;" onclick="this.parentElement.remove()">&times;</button>
        </div>
      `;
    }

    function getAuthHeaders() {
      const headers = { 'Content-Type': 'application/json' };
      if (masterKey) headers['x-api-key'] = masterKey;
      return headers;
    }

    function clearDashboardView() {
      ['stat-lovable-connected', 'stat-uscreen-connected', 'stat-meta-connected', 'stat-yungas-connected', 'stat-sults-connected', 'stat-omie-connected', 'stat-rdstation-connected', 'stat-whatsapp-connected', 'stat-pipedrive-connected', 'stat-shopify-connected', 'stat-total-tenants'].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.innerText = '0';
      });
      const btnNewTenant = document.getElementById('btn-new-tenant');
      if (btnNewTenant) btnNewTenant.style.display = 'none';
      const btnLogout = document.getElementById('btn-logout');
      if (btnLogout) btnLogout.style.display = 'none';
      const container = document.getElementById('tenants-list');
      if (container) {
        container.innerHTML = `
          <div style="text-align: center; padding: 48px 20px; color: var(--text-muted);">
            <p style="margin-bottom: 16px;">Sessão encerrada. Informe sua API Key (do tenant ou Master Key) para acessar o painel.</p>
            <button class="btn btn-primary" onclick="openApiKeyModal()">🔑 Entrar com API Key</button>
          </div>
        `;
      }
    }

    async function loadTenantsData() {
      if (!masterKey) {
        clearDashboardView();
        openApiKeyModal();
        return;
      }
      try {
        const resp = await fetch('/api/tenants', { headers: getAuthHeaders() });
        if (resp.status === 401) {
          masterKey = '';
          localStorage.removeItem('mcp_master_key');
          clearDashboardView();
          openApiKeyModal('API Key inválida ou não autorizada. Tente novamente.');
          return;
        }
        const data = await resp.json();
        closeModal('modal-login');
        const btnLogout = document.getElementById('btn-logout');
        if (btnLogout) btnLogout.style.display = '';
        renderDashboard(data);
      } catch (err) {
        console.error(err);
        document.getElementById('tenants-list').innerHTML = `
          <div style="padding: 30px; text-align: center; color: var(--danger);">
            Erro ao carregar dados do servidor: ${err.message}
          </div>
        `;
      }
    }

    function renderDashboard(data) {
      const isMaster = data.is_master !== false;
      const tenants = data.tenants || {};
      const tokensStatus = data.tokens_status || [];

      const btnNewTenant = document.getElementById('btn-new-tenant');
      if (btnNewTenant) btnNewTenant.style.display = isMaster ? '' : 'none';
      const statCardTenants = document.getElementById('stat-card-tenants');
      if (statCardTenants) statCardTenants.style.display = isMaster ? '' : 'none';
      const sectionTitle = document.getElementById('section-tenants-title');
      if (sectionTitle) sectionTitle.innerText = isMaster ? 'Seus Tenants & Conexões' : 'Suas Conexões';

      let lovableCount = 0;
      let uscreenCount = 0;
      let metaCount = 0;
      let yungasCount = 0;
      let sultsCount = 0;
      let omieCount = 0;
      let rdstationCount = 0;
      let whatsappCount = 0;
      let pipedriveCount = 0;
      let shopifyCount = 0;
      const tenantKeys = Object.keys(tenants);

      tokensStatus.forEach(t => {
        if (t.connected) {
          if (t.service === 'lovable') lovableCount++;
          if (t.service === 'uscreen') uscreenCount++;
          if (t.service === 'meta') metaCount++;
          if (t.service === 'yungas') yungasCount++;
          if (t.service === 'sults') sultsCount++;
          if (t.service === 'omie') omieCount++;
          if (t.service === 'rdstation') rdstationCount++;
          if (t.service === 'whatsapp') whatsappCount++;
          if (t.service === 'pipedrive') pipedriveCount++;
          if (t.service === 'shopify') shopifyCount++;
        }
      });

      document.getElementById('stat-lovable-connected').innerText = lovableCount;
      document.getElementById('stat-uscreen-connected').innerText = uscreenCount;
      document.getElementById('stat-meta-connected').innerText = metaCount;
      document.getElementById('stat-yungas-connected').innerText = yungasCount;
      document.getElementById('stat-sults-connected').innerText = sultsCount;
      document.getElementById('stat-omie-connected').innerText = omieCount;
      document.getElementById('stat-rdstation-connected').innerText = rdstationCount;
      document.getElementById('stat-whatsapp-connected').innerText = whatsappCount;
      document.getElementById('stat-pipedrive-connected').innerText = pipedriveCount;
      document.getElementById('stat-shopify-connected').innerText = shopifyCount;
      document.getElementById('stat-total-tenants').innerText = tenantKeys.length;

      const container = document.getElementById('tenants-list');
      if (tenantKeys.length === 0) {
        container.innerHTML = '<div style="text-align: center; color: var(--text-muted); padding: 40px;">Nenhum tenant cadastrado.</div>';
        return;
      }

      container.innerHTML = tenantKeys.map(tId => {
        const tenant = tenants[tId];
        const lovableStatus = tokensStatus.find(s => s.tenant_id === tId && s.service === 'lovable') || {};
        const uscreenStatus = tokensStatus.find(s => s.tenant_id === tId && s.service === 'uscreen') || {};
        const metaStatus = tokensStatus.find(s => s.tenant_id === tId && s.service === 'meta') || {};
        const yungasStatus = tokensStatus.find(s => s.tenant_id === tId && s.service === 'yungas') || {};
        const sultsStatus = tokensStatus.find(s => s.tenant_id === tId && s.service === 'sults') || {};
        const sultsVersions = [sultsStatus.has_v1 ? 'v1' : null, sultsStatus.has_v2 ? 'v2' : null].filter(Boolean);
        const omieStatus = tokensStatus.find(s => s.tenant_id === tId && s.service === 'omie') || {};
        const rdStatus = tokensStatus.find(s => s.tenant_id === tId && s.service === 'rdstation') || {};
        const waStatus = tokensStatus.find(s => s.tenant_id === tId && s.service === 'whatsapp') || {};
        const pdStatus = tokensStatus.find(s => s.tenant_id === tId && s.service === 'pipedrive') || {};
        const shopifyStatus = tokensStatus.find(s => s.tenant_id === tId && s.service === 'shopify') || {};

        return `
          <div class="tenant-card">
            <div class="tenant-header">
              <div class="tenant-info">
                <span class="tenant-title">${escapeHtml(tenant.name)}</span>
                <span class="tenant-badge">ID: ${escapeHtml(tId)}</span>
              </div>
              <div style="display: flex; align-items: center; gap: 12px;">
                <div class="api-key-box">
                  <span>API Key:</span>
                  <span id="key-${tId}">${escapeHtml(tenant.api_key)}</span>
                  <button class="btn btn-secondary btn-sm" onclick="copyText('${escapeHtml(tenant.api_key)}')">Copiar</button>
                </div>
                ${isMaster ? `<button class="btn btn-secondary btn-sm" onclick="copyText('${window.location.origin}/?key=${encodeURIComponent(tenant.api_key)}')">🔗 Link do Painel</button>` : ''}
                ${isMaster && tId !== 'default' ? `<button class="btn btn-danger-outline btn-sm" onclick="deleteTenant('${tId}')">Excluir</button>` : ''}
              </div>
            </div>

            <div class="services-container">
              <!-- Lovable Service -->
              <div class="service-box service-lovable">
                <div class="service-header">
                  <div class="service-name">
                    <span style="color: var(--lovable); font-size: 18px;">💖</span> Lovable MCP
                  </div>
                  <span class="status-pill ${lovableStatus.connected ? 'status-connected' : 'status-disconnected'}">
                    ${lovableStatus.connected ? (lovableStatus.is_expired ? 'Token Expirado' : 'Conectado') : 'Desconectado'}
                  </span>
                </div>
                <div class="service-details">
                  ${lovableStatus.connected ? `
                    Token ativo. Auto-renovação: <strong>${lovableStatus.has_refresh_token ? 'Ligada' : 'Sem Refresh Token'}</strong>.<br>
                    Expira em: <strong>${formatSeconds(lovableStatus.expires_in_seconds)}</strong>
                  ` : 'Nenhuma conta do Lovable vinculada a este tenant.'}
                </div>
                <div class="service-actions">
                  <a href="/oauth/login?service=lovable&tenant=${tId}" class="btn btn-lovable btn-sm">
                    ${lovableStatus.connected ? '🔄 Reconectar / Trocar' : '🚀 Conectar Lovable'}
                  </a>
                  ${lovableStatus.connected ? `
                    ${lovableStatus.has_refresh_token ? `<button class="btn btn-secondary btn-sm" onclick="forceRefreshToken('lovable', '${tId}')">⚡ Renovar Token</button>` : ''}
                    <button class="btn btn-secondary btn-sm" onclick="inspectTools('lovable', '${tId}')">🛠️ Ver Tools</button>
                    <button class="btn btn-secondary btn-sm" onclick="showAgentSetup('lovable', '${tId}', '${tenant.api_key}')">🤖 Setup Agente</button>
                    <button class="btn btn-danger-outline btn-sm" onclick="disconnectService('lovable', '${tId}')">Desconectar</button>
                  ` : ''}
                </div>
              </div>

              <!-- Uscreen Service -->
              <div class="service-box service-uscreen">
                <div class="service-header">
                  <div class="service-name">
                    <span style="color: var(--uscreen); font-size: 18px;">📺</span> Uscreen MCP
                  </div>
                  <span class="status-pill ${uscreenStatus.connected ? 'status-connected' : 'status-disconnected'}">
                    ${uscreenStatus.connected ? (uscreenStatus.is_expired ? 'Token Expirado' : 'Conectado') : 'Desconectado'}
                  </span>
                </div>
                <div class="service-details">
                  ${uscreenStatus.connected ? `
                    Token ativo. Auto-renovação: <strong>${uscreenStatus.has_refresh_token ? 'Ligada' : 'Sem Refresh Token'}</strong>.<br>
                    Expira em: <strong>${formatSeconds(uscreenStatus.expires_in_seconds)}</strong>
                  ` : 'Nenhuma conta do Uscreen vinculada a este tenant.'}
                </div>
                <div class="service-actions">
                  <a href="/oauth/login?service=uscreen&tenant=${tId}" class="btn btn-uscreen btn-sm">
                    ${uscreenStatus.connected ? '🔄 Reconectar / Trocar' : '🚀 Conectar Uscreen'}
                  </a>
                  ${uscreenStatus.connected ? `
                    ${uscreenStatus.has_refresh_token ? `<button class="btn btn-secondary btn-sm" onclick="forceRefreshToken('uscreen', '${tId}')">⚡ Renovar Token</button>` : ''}
                    <button class="btn btn-secondary btn-sm" onclick="inspectTools('uscreen', '${tId}')">🛠️ Ver Tools</button>
                    <button class="btn btn-secondary btn-sm" onclick="showAgentSetup('uscreen', '${tId}', '${tenant.api_key}')">🤖 Setup Agente</button>
                    <button class="btn btn-danger-outline btn-sm" onclick="disconnectService('uscreen', '${tId}')">Desconectar</button>
                  ` : ''}
                </div>
              </div>

              <!-- Meta Ads Service -->
              <div class="service-box service-meta">
                <div class="service-header">
                  <div class="service-name">
                    <span style="color: var(--meta); font-size: 18px;">📢</span> Meta Ads MCP
                  </div>
                  <span class="status-pill ${metaStatus.connected ? 'status-connected' : 'status-disconnected'}">
                    ${metaStatus.connected ? (metaStatus.is_expired ? 'Token Expirado' : 'Conectado') : 'Desconectado'}
                  </span>
                </div>
                <div class="service-details">
                  ${metaStatus.connected ? `
                    Token de Acesso ativo (Long-Lived). Webhooks integrados.<br>
                    Expira em: <strong>${formatSeconds(metaStatus.expires_in_seconds)}</strong>
                  ` : 'Nenhuma conta Meta Ads conectada a este tenant.'}
                </div>
                <div class="service-actions">
                  <a href="/oauth/login?service=meta&tenant=${tId}" class="btn btn-meta btn-sm">
                    ${metaStatus.connected ? '🔄 Reconectar Meta' : '🚀 Conectar Meta Ads'}
                  </a>
                  ${metaStatus.connected ? `
                    <button class="btn btn-secondary btn-sm" onclick="inspectTools('meta', '${tId}')">🛠️ Ver Tools</button>
                    <button class="btn btn-secondary btn-sm" onclick="showAgentSetup('meta', '${tId}', '${tenant.api_key}')">🤖 Setup Agente</button>
                    <button class="btn btn-danger-outline btn-sm" onclick="showMetaWebhookInfo('${tId}')">🔗 Webhook URL</button>
                    <button class="btn btn-danger-outline btn-sm" onclick="disconnectService('meta', '${tId}')">Desconectar</button>
                  ` : `
                    <button class="btn btn-secondary btn-sm" onclick="showMetaWebhookInfo('${tId}')">🔗 Webhook URL</button>
                  `}
                </div>
              </div>

              <!-- Yungas Service -->
              <div class="service-box service-yungas">
                <div class="service-header">
                  <div class="service-name">
                    <span style="color: var(--yungas); font-size: 18px;">🏢</span> Yungas MCP
                  </div>
                  <span class="status-pill ${yungasStatus.connected ? 'status-connected' : 'status-disconnected'}">
                    ${yungasStatus.connected ? 'Conectado' : 'Desconectado'}
                  </span>
                </div>
                <div class="service-details">
                  ${yungasStatus.connected ? `
                    Credenciais salvas. Token gerado e <strong>renovado automaticamente</strong> (client_credentials).<br>
                    APIs: Public v3 + PEX.
                  ` : 'Nenhuma credencial Yungas cadastrada neste tenant.'}
                </div>
                <div class="service-actions">
                  <button class="btn btn-yungas btn-sm" onclick="openYungasModal('${tId}')">
                    ${yungasStatus.connected ? '🔄 Trocar credenciais' : '🔐 Login Yungas'}
                  </button>
                  ${yungasStatus.connected ? `
                    <button class="btn btn-secondary btn-sm" onclick="forceRefreshToken('yungas', '${tId}')">⚡ Testar / Renovar Token</button>
                    <button class="btn btn-secondary btn-sm" onclick="inspectTools('yungas', '${tId}')">🛠️ Ver Tools</button>
                    <button class="btn btn-secondary btn-sm" onclick="showAgentSetup('yungas', '${tId}', '${tenant.api_key}')">🤖 Setup Agente</button>
                    <button class="btn btn-danger-outline btn-sm" onclick="disconnectService('yungas', '${tId}')">Desconectar</button>
                  ` : ''}
                </div>
              </div>

              <!-- Sults Service -->
              <div class="service-box service-sults">
                <div class="service-header">
                  <div class="service-name">
                    <span style="color: var(--sults); font-size: 18px;">🧩</span> Sults MCP
                  </div>
                  <span class="status-pill ${sultsStatus.connected ? 'status-connected' : 'status-disconnected'}">
                    ${sultsStatus.connected ? 'Conectado' : 'Desconectado'}
                  </span>
                </div>
                <div class="service-details">
                  ${sultsStatus.connected ? `
                    Versões ativas: <strong>${sultsVersions.join(' + ')}</strong>.<br>
                    88 tools (27 v1 + 61 v2) + sults_request. Limitador global: 2 req/s.
                  ` : 'Nenhum token Sults cadastrado neste tenant.'}
                </div>
                <div class="service-actions">
                  <button class="btn btn-sults btn-sm" onclick="openSultsModal('${tId}')">
                    ${sultsStatus.connected ? '🔄 Atualizar Tokens' : '🔑 Configurar Sults'}
                  </button>
                  ${sultsStatus.connected ? `
                    <button class="btn btn-secondary btn-sm" onclick="forceRefreshToken('sults', '${tId}')">⚡ Testar Tokens</button>
                    <button class="btn btn-secondary btn-sm" onclick="inspectTools('sults', '${tId}')">🛠️ Ver Tools</button>
                    <button class="btn btn-secondary btn-sm" onclick="showAgentSetup('sults', '${tId}', '${tenant.api_key}')">🤖 Setup Agente</button>
                    <button class="btn btn-danger-outline btn-sm" onclick="disconnectService('sults', '${tId}')">Desconectar</button>
                  ` : ''}
                </div>
              </div>

              <!-- Omie ERP Service -->
              <div class="service-box service-omie">
                <div class="service-header">
                  <div class="service-name">
                    <span style="color: var(--omie); font-size: 18px;">📊</span> Omie ERP MCP
                  </div>
                  <span class="status-pill ${omieStatus.connected ? 'status-connected' : 'status-disconnected'}">
                    ${omieStatus.connected ? 'Conectado' : 'Desconectado'}
                  </span>
                </div>
                <div class="service-details">
                  ${omieStatus.connected ? `
                    Credenciais APP_KEY / APP_SECRET ativas.<br>
                    25 tools (catálogo completo dos 138 serviços / 500 métodos + 21 atalhos ERP).
                  ` : 'Nenhuma credencial Omie ERP cadastrada neste tenant.'}
                </div>
                <div class="service-actions">
                  <button class="btn btn-omie btn-sm" onclick="openOmieModal('${tId}')">
                    ${omieStatus.connected ? '🔄 Trocar Credenciais' : '🔑 Configurar Omie'}
                  </button>
                  ${omieStatus.connected ? `
                    <button class="btn btn-secondary btn-sm" onclick="forceRefreshToken('omie', '${tId}')">⚡ Testar Conexão</button>
                    <button class="btn btn-secondary btn-sm" onclick="inspectTools('omie', '${tId}')">🛠️ Ver Tools</button>
                    <button class="btn btn-secondary btn-sm" onclick="showAgentSetup('omie', '${tId}', '${tenant.api_key}')">🤖 Setup Agente</button>
                    <button class="btn btn-danger-outline btn-sm" onclick="disconnectService('omie', '${tId}')">Desconectar</button>
                  ` : ''}
                </div>
              </div>

              <!-- RD Station Service -->
              <div class="service-box service-rdstation">
                <div class="service-header">
                  <div class="service-name">
                    <span style="color: var(--rdstation); font-size: 18px;">🚀</span> RD Station MCP
                  </div>
                  <span class="status-pill ${rdStatus.connected ? 'status-connected' : 'status-disconnected'}">
                    ${rdStatus.connected ? (rdStatus.is_expired ? 'Token Expirado' : 'Conectado') : 'Desconectado'}
                  </span>
                </div>
                <div class="service-details">
                  ${rdStatus.connected ? `
                    OAuth ativo (Marketing v2 + CRM v2). Auto-renovação: <strong>${rdStatus.has_refresh_token ? 'Ligada' : 'Sem Refresh'}</strong>.<br>
                    Expira em: <strong>${formatSeconds(rdStatus.expires_in_seconds)}</strong>${rdStatus.uses_custom_app ? ' · App próprio do tenant' : ' · App global (.env)'}
                  ` : (rdStatus.has_client_creds ? 'Client ID/Secret configurados. Clique em Conectar RD Station para autorizar via OAuth.' : 'Configure Client ID / Client Secret (no painel ou .env) para conectar a RD Station.')}
                </div>
                <div class="service-actions">
                  ${rdStatus.has_client_creds ? `
                    <a href="/oauth/login?service=rdstation&tenant=${tId}" class="btn btn-rdstation btn-sm">
                      ${rdStatus.connected ? '🔄 Reconectar OAuth' : '🚀 Conectar RD Station'}
                    </a>
                  ` : ''}
                  <button class="btn btn-secondary btn-sm" onclick="openRdStationModal('${tId}')">
                    ⚙️ ${rdStatus.uses_custom_app ? 'Editar App' : 'Configurar App'}
                  </button>
                  ${rdStatus.connected ? `
                    <button class="btn btn-secondary btn-sm" onclick="forceRefreshToken('rdstation', '${tId}')">⚡ Renovar Token</button>
                    <button class="btn btn-secondary btn-sm" onclick="inspectTools('rdstation', '${tId}')">🛠️ Ver Tools</button>
                    <button class="btn btn-secondary btn-sm" onclick="showAgentSetup('rdstation', '${tId}', '${tenant.api_key}')">🤖 Setup Agente</button>
                    <button class="btn btn-danger-outline btn-sm" onclick="disconnectService('rdstation', '${tId}')">Desconectar</button>
                  ` : ''}
                </div>
              </div>

              <!-- WhatsApp (Evolution API) Service -->
              <div class="service-box service-whatsapp">
                <div class="service-header">
                  <div class="service-name">
                    <span style="color: var(--whatsapp); font-size: 18px;">💬</span> WhatsApp MCP
                  </div>
                  <span class="status-pill ${waStatus.connected ? 'status-connected' : 'status-disconnected'}">
                    ${waStatus.connected ? 'Configurado' : 'Desconectado'}
                  </span>
                </div>
                <div class="service-details">
                  ${waStatus.connected ? `
                    Instância Evolution API: <strong>${escapeHtml(waStatus.instance_name || 'default')}</strong>.<br>
                    12 tools (chats, grupos, contatos, agendamentos, campanhas, audiências, webhooks e tarefas).
                  ` : 'Nenhuma instância Evolution API vinculada a este tenant.'}
                </div>
                <div class="service-actions">
                  <button class="btn btn-whatsapp btn-sm" onclick="openWhatsAppModal('${tId}')">
                    ${waStatus.connected ? '🔄 Editar Instância' : '💬 Configurar WhatsApp'}
                  </button>
                  ${waStatus.connected ? `
                    <button class="btn btn-secondary btn-sm" onclick="openWhatsAppQr('${tId}')">📱 QR Code / Status</button>
                    <button class="btn btn-secondary btn-sm" onclick="inspectTools('whatsapp', '${tId}')">🛠️ Ver Tools</button>
                    <button class="btn btn-secondary btn-sm" onclick="showAgentSetup('whatsapp', '${tId}', '${tenant.api_key}')">🤖 Setup Agente</button>
                    <button class="btn btn-danger-outline btn-sm" onclick="disconnectService('whatsapp', '${tId}')">Desconectar</button>
                  ` : ''}
                </div>
              </div>

              <!-- Pipedrive CRM Service -->
              <div class="service-box service-pipedrive">
                <div class="service-header">
                  <div class="service-name">
                    <span style="color: var(--pipedrive); font-size: 18px;">🎯</span> Pipedrive MCP
                  </div>
                  <span class="status-pill ${pdStatus.connected ? 'status-connected' : 'status-disconnected'}">
                    ${pdStatus.connected ? 'Conectado' : 'Desconectado'}
                  </span>
                </div>
                <div class="service-details">
                  ${pdStatus.connected ? `
                    Modo: <strong>${pdStatus.auth_mode === 'oauth' ? 'OAuth 2.0' : 'API Token'}</strong>${pdStatus.company_name ? ` — <strong>${escapeHtml(pdStatus.company_name)}</strong>` : ''}.<br>
                    Deals, Persons, Organizations, Leads, Activities, Notes, Pipelines, Stages, Products e Webhooks (API v2 + v1).
                  ` : 'Nenhuma conta Pipedrive vinculada a este tenant. Configure com API Token ou OAuth 2.0.'}
                </div>
                <div class="service-actions">
                  <button class="btn btn-pipedrive btn-sm" onclick="openPipedriveModal('${tId}')">
                    ${pdStatus.connected ? '🔄 Editar Credenciais' : '🎯 Conectar Pipedrive'}
                  </button>
                  ${pdStatus.has_client_creds && !pdStatus.connected ? `
                    <a href="/oauth/login?service=pipedrive&tenant=${tId}" class="btn btn-secondary btn-sm">🔐 Autorizar OAuth</a>
                  ` : ''}
                  ${pdStatus.connected ? `
                    <button class="btn btn-secondary btn-sm" onclick="forceRefreshToken('pipedrive', '${tId}')">⚡ Validar / Renovar</button>
                    <button class="btn btn-secondary btn-sm" onclick="inspectTools('pipedrive', '${tId}')">🛠️ Ver Tools</button>
                    <button class="btn btn-secondary btn-sm" onclick="showAgentSetup('pipedrive', '${tId}', '${tenant.api_key}')">🤖 Setup Agente</button>
                    <button class="btn btn-danger-outline btn-sm" onclick="disconnectService('pipedrive', '${tId}')">Desconectar</button>
                  ` : ''}
                </div>
              </div>

              <!-- Shopify Admin Service -->
              <div class="service-box service-shopify">
                <div class="service-header">
                  <div class="service-name">
                    <span style="color: var(--shopify); font-size: 18px;">🛍️</span> Shopify MCP
                  </div>
                  <span class="status-pill ${shopifyStatus.connected ? 'status-connected' : 'status-disconnected'}">
                    ${shopifyStatus.connected ? 'Conectado' : 'Desconectado'}
                  </span>
                </div>
                <div class="service-details">
                  ${shopifyStatus.connected ? `
                    Loja: <strong>${escapeHtml(shopifyStatus.shop_name || shopifyStatus.shop_domain || 'Shopify')}</strong> — API <strong>${escapeHtml(shopifyStatus.api_version || '2026-10')}</strong> (${shopifyStatus.auth_mode === 'client_credentials' ? 'Client Credentials' : 'Access Token'}).<br>
                    30 tools GraphQL &amp; REST (Produtos, Coleções, Pedidos, Clientes, Estoque, Descontos e Webhooks).
                  ` : 'Nenhuma loja Shopify vinculada a este tenant. Configure com Access Token ou Client Credentials.'}
                </div>
                <div class="service-actions">
                  <button class="btn btn-shopify btn-sm" onclick="openShopifyModal('${tId}')">
                    ${shopifyStatus.connected ? '🔄 Editar Loja' : '🛍️ Conectar Shopify'}
                  </button>
                  ${shopifyStatus.connected ? `
                    <button class="btn btn-secondary btn-sm" onclick="forceRefreshToken('shopify', '${tId}')">⚡ Validar / Renovar</button>
                    <button class="btn btn-secondary btn-sm" onclick="inspectTools('shopify', '${tId}')">🛠️ Ver Tools</button>
                    <button class="btn btn-secondary btn-sm" onclick="showAgentSetup('shopify', '${tId}', '${tenant.api_key}')">🤖 Setup Agente</button>
                    <button class="btn btn-danger-outline btn-sm" onclick="disconnectService('shopify', '${tId}')">Desconectar</button>
                  ` : ''}
                </div>
              </div>
            </div>
          </div>
        `;
      }).join('');
    }

    function openWhatsAppModal(tenant) {
      document.getElementById('form-whatsapp').reset();
      document.getElementById('whatsapp-tenant').value = tenant;
      document.getElementById('whatsapp-modal-title').innerText = `Configurar WhatsApp (${tenant})`;
      document.getElementById('whatsapp-webhook-url').innerText = `${window.location.origin}/webhooks/whatsapp/${tenant}`;
      document.getElementById('modal-whatsapp').style.display = 'flex';
    }

    function openPipedriveModal(tenant) {
      document.getElementById('form-pipedrive').reset();
      document.getElementById('pipedrive-tenant').value = tenant;
      document.getElementById('pipedrive-modal-title').innerText = `Configurar Pipedrive (${tenant})`;
      document.getElementById('pipedrive-callback-url').innerText = `${window.location.origin}/oauth/callback`;
      document.getElementById('modal-pipedrive').style.display = 'flex';
    }

    async function handlePipedriveSave(e) {
      e.preventDefault();
      const tenant = document.getElementById('pipedrive-tenant').value;
      const api_token = document.getElementById('pipedrive-api-token').value.trim();
      const api_domain = document.getElementById('pipedrive-api-domain').value.trim();
      const client_id = document.getElementById('pipedrive-client-id').value.trim();
      const client_secret = document.getElementById('pipedrive-client-secret').value.trim();
      try {
        const resp = await fetch(`/api/tenants/${tenant}/pipedrive/credentials`, {
          method: 'POST',
          headers: getAuthHeaders(),
          body: JSON.stringify({
            api_token: api_token || null,
            api_domain: api_domain || null,
            client_id: client_id || null,
            client_secret: client_secret || null
          })
        });
        const data = await resp.json();
        if (!resp.ok) {
          showToast(`❌ Falha ao configurar Pipedrive: ${escapeHtml(data.detail || JSON.stringify(data))}`, 'error');
          return;
        }
        closeModal('modal-pipedrive');
        if (data.oauth_url && !data.connected) {
          showToast('🔐 Credenciais OAuth salvas! Redirecionando para o Pipedrive...');
          window.location.href = data.oauth_url;
          return;
        }
        showToast(`🎉 ${data.message || 'Pipedrive conectado!'}`);
        loadTenantsData();
      } catch (err) {
        showToast(`Erro: ${err.message}`, 'error');
      }
    }

    function openShopifyModal(tenant) {
      document.getElementById('form-shopify').reset();
      document.getElementById('shopify-tenant').value = tenant;
      document.getElementById('shopify-api-version').value = '2026-10';
      document.getElementById('shopify-modal-title').innerText = `Configurar Shopify (${tenant})`;
      document.getElementById('modal-shopify').style.display = 'flex';
    }

    async function handleShopifySave(e) {
      e.preventDefault();
      const tenant = document.getElementById('shopify-tenant').value;
      const shop_domain = document.getElementById('shopify-shop-domain').value.trim();
      const api_version = document.getElementById('shopify-api-version').value.trim();
      const access_token = document.getElementById('shopify-access-token').value.trim();
      const client_id = document.getElementById('shopify-client-id').value.trim();
      const client_secret = document.getElementById('shopify-client-secret').value.trim();
      try {
        const resp = await fetch(`/api/tenants/${tenant}/shopify/credentials`, {
          method: 'POST',
          headers: getAuthHeaders(),
          body: JSON.stringify({
            shop_domain,
            api_version: api_version || null,
            access_token: access_token || null,
            client_id: client_id || null,
            client_secret: client_secret || null
          })
        });
        const data = await resp.json();
        if (!resp.ok) {
          showToast(`❌ Falha ao configurar Shopify: ${escapeHtml(data.detail || JSON.stringify(data))}`, 'error');
          return;
        }
        closeModal('modal-shopify');
        showToast(`🎉 ${data.message || 'Shopify conectada!'}`);
        loadTenantsData();
      } catch (err) {
        showToast(`Erro: ${err.message}`, 'error');
      }
    }

    async function handleWhatsAppSave(e) {
      e.preventDefault();
      const tenant = document.getElementById('whatsapp-tenant').value;
      const instance_name = document.getElementById('whatsapp-instance').value.trim();
      const evolution_url = document.getElementById('whatsapp-url').value.trim();
      const evolution_api_key = document.getElementById('whatsapp-apikey').value.trim();
      try {
        const resp = await fetch(`/api/tenants/${tenant}/whatsapp/credentials`, {
          method: 'POST',
          headers: getAuthHeaders(),
          body: JSON.stringify({
            instance_name,
            evolution_url: evolution_url || null,
            evolution_api_key: evolution_api_key || null
          })
        });
        const data = await resp.json();
        if (!resp.ok) {
          showToast(`❌ Falha ao configurar WhatsApp: ${escapeHtml(data.detail || JSON.stringify(data))}`, 'error');
          return;
        }
        closeModal('modal-whatsapp');
        showToast(`🎉 ${data.message || 'WhatsApp configurado!'}`);
        loadTenantsData();
      } catch (err) {
        showToast(`Erro: ${err.message}`, 'error');
      }
    }

    let whatsappQrInterval = null;

    function stopWhatsAppQrPolling() {
      if (whatsappQrInterval) {
        clearInterval(whatsappQrInterval);
        whatsappQrInterval = null;
      }
    }

    async function fetchWhatsAppQr(tenant, isPoll = false) {
      try {
        const resp = await fetch(`/api/tenants/${tenant}/whatsapp/qr`, { headers: getAuthHeaders() });
        const data = await resp.json();
        if (!resp.ok) {
          if (!isPoll) {
            document.getElementById('whatsapp-qr-body').innerHTML = `<p style="color: var(--danger);">${escapeHtml(data.detail || JSON.stringify(data))}</p>`;
          }
          return;
        }
        if (data.connected) {
          stopWhatsAppQrPolling();
          document.getElementById('whatsapp-qr-body').innerHTML = `
            <div style="padding: 12px 0;">
              <p style="color: #4ade80; font-weight: 700; font-size: 18px; margin-bottom: 8px;">✅ Conectado com Sucesso!</p>
              <p style="font-size: 14px; color: var(--text-muted); margin-bottom: 12px;">Estado da sessão: <strong>${escapeHtml(data.state)}</strong></p>
              <p style="font-size: 13px;">O número de WhatsApp já está pareado e pronto para o agente MCP executar comandos em tempo real.</p>
            </div>
          `;
          loadTenantsData();
          return;
        }
        const qr = data.qr || {};
        const base64Img = qr.base64 || (qr.qrcode && qr.qrcode.base64) || '';
        const pairingCode = qr.pairingCode || '';
        if (base64Img) {
          const src = base64Img.startsWith('data:') ? base64Img : `data:image/png;base64,${base64Img}`;
          document.getElementById('whatsapp-qr-body').innerHTML = `
            <p style="margin-bottom: 10px; font-weight: 500;">Escaneie o QR Code no WhatsApp (Aparelhos Conectados):</p>
            <div style="display: inline-block; background: #ffffff; padding: 12px; border-radius: 12px; box-shadow: 0 4px 14px rgba(0,0,0,0.3); margin: 6px auto;">
              <img src="${src}" alt="QR Code WhatsApp" style="display: block; width: 230px; height: 230px; object-fit: contain;">
            </div>
            ${pairingCode ? `<p style="margin-top: 10px; font-size: 13px;">Código de pareamento: <strong style="color: #60a5fa;">${escapeHtml(pairingCode)}</strong></p>` : ''}
            <div style="margin-top: 12px; font-size: 12px; color: var(--text-muted); display: flex; align-items: center; justify-content: center; gap: 8px;">
              <span class="spinner" style="display: inline-block; width: 14px; height: 14px; border: 2px solid rgba(255,255,255,0.2); border-top-color: #22c55e; border-radius: 50%; animation: spin 1s linear infinite;"></span>
              Aguardando leitura pelo celular...
            </div>
            <div style="margin-top: 14px;">
              <button class="btn btn-secondary btn-sm" onclick="fetchWhatsAppQr('${tenant}')">🔄 Atualizar QR Code</button>
            </div>
          `;
        } else {
          document.getElementById('whatsapp-qr-body').innerHTML = `
            <p>Estado atual: <strong>${escapeHtml(data.state || 'desconhecido')}</strong></p>
            <p style="font-size: 12px; color: var(--text-muted); margin-top: 8px;">Nenhum QR Code gerado no momento (a instância pode estar conectando ou desconectada).</p>
            <div style="margin-top: 14px;">
              <button class="btn btn-secondary btn-sm" onclick="fetchWhatsAppQr('${tenant}')">🔄 Tentar Novamente</button>
            </div>
            <pre style="text-align: left; font-size: 11px; background: #090d16; padding: 10px; border-radius: 8px; overflow-x: auto; margin-top: 10px;">${escapeHtml(JSON.stringify(qr, null, 2))}</pre>
          `;
        }
      } catch (err) {
        if (!isPoll) {
          document.getElementById('whatsapp-qr-body').innerHTML = `<p style="color: var(--danger);">Erro: ${escapeHtml(err.message)}</p>`;
        }
      }
    }

    async function openWhatsAppQr(tenant) {
      stopWhatsAppQrPolling();
      document.getElementById('whatsapp-qr-title').innerText = `WhatsApp (${tenant})`;
      document.getElementById('whatsapp-qr-body').innerHTML = '<p>Consultando status/QR Code na Evolution API...</p>';
      document.getElementById('modal-whatsapp-qr').style.display = 'flex';
      await fetchWhatsAppQr(tenant, false);
      whatsappQrInterval = setInterval(() => {
        const modal = document.getElementById('modal-whatsapp-qr');
        if (!modal || modal.style.display === 'none') {
          stopWhatsAppQrPolling();
          return;
        }
        fetchWhatsAppQr(tenant, true);
      }, 4000);
    }

    function openRdStationModal(tenant) {
      document.getElementById('form-rdstation').reset();
      document.getElementById('rdstation-tenant').value = tenant;
      document.getElementById('rdstation-modal-title').innerText = `Configurar App RD Station (${tenant})`;
      document.getElementById('rdstation-callback-url').innerText = `${window.location.origin}/oauth/callback/${tenant}`;
      document.getElementById('modal-rdstation').style.display = 'flex';
    }

    async function handleRdStationSave(e) {
      e.preventDefault();
      const tenant = document.getElementById('rdstation-tenant').value;
      const client_id = document.getElementById('rdstation-client-id').value.trim();
      const client_secret = document.getElementById('rdstation-client-secret').value.trim();
      const redirect_uri = document.getElementById('rdstation-redirect-uri').value.trim();
      const refresh_token = document.getElementById('rdstation-refresh-token').value.trim();
      try {
        const resp = await fetch(`/api/tenants/${tenant}/rdstation/credentials`, {
          method: 'POST',
          headers: getAuthHeaders(),
          body: JSON.stringify({
            client_id: client_id || null,
            client_secret: client_secret || null,
            redirect_uri: redirect_uri || null,
            refresh_token: refresh_token || null
          })
        });
        const data = await resp.json();
        if (!resp.ok) {
          showToast(`❌ Falha ao configurar RD Station: ${escapeHtml(data.detail || JSON.stringify(data))}`, 'error');
          return;
        }
        closeModal('modal-rdstation');
        if (data.connected) {
          showToast(`🎉 ${data.message || 'RD Station conectada!'}`);
          loadTenantsData();
        } else if (data.oauth_url) {
          window.location.href = data.oauth_url;
        } else {
          showToast(`✅ ${data.message || 'Credenciais salvas!'}`);
          loadTenantsData();
        }
      } catch (err) {
        showToast(`Erro: ${err.message}`, 'error');
      }
    }

    function openOmieModal(tenant) {
      document.getElementById('form-omie').reset();
      document.getElementById('omie-tenant').value = tenant;
      document.getElementById('omie-modal-title').innerText = `Credenciais Omie ERP (${tenant})`;
      document.getElementById('modal-omie').style.display = 'flex';
    }

    async function handleOmieLogin(e) {
      e.preventDefault();
      const tenant = document.getElementById('omie-tenant').value;
      const app_key = document.getElementById('omie-app-key').value.trim();
      const app_secret = document.getElementById('omie-app-secret').value.trim();
      try {
        const resp = await fetch(`/api/tenants/${tenant}/omie/credentials`, {
          method: 'POST',
          headers: getAuthHeaders(),
          body: JSON.stringify({ app_key, app_secret })
        });
        const data = await resp.json();
        if (!resp.ok) {
          showToast(`❌ Falha ao validar Omie: ${escapeHtml(data.detail || JSON.stringify(data))}`, 'error');
          return;
        }
        closeModal('modal-omie');
        showToast(`🎉 ${data.message || 'Omie conectada!'}`);
        loadTenantsData();
      } catch (err) {
        showToast(`Erro: ${err.message}`, 'error');
      }
    }

    function openSultsModal(tenant) {
      document.getElementById('form-sults').reset();
      document.getElementById('sults-tenant').value = tenant;
      document.getElementById('sults-modal-title').innerText = `Credenciais Sults (${tenant})`;
      document.getElementById('modal-sults').style.display = 'flex';
    }

    async function handleSultsLogin(e) {
      e.preventDefault();
      const tenant = document.getElementById('sults-tenant').value;
      const token_v1 = document.getElementById('sults-token-v1').value.trim();
      const token_v2 = document.getElementById('sults-token-v2').value.trim();
      if (!token_v1 && !token_v2) {
        showToast('❌ Informe ao menos um token (Token v1 e/ou Token v2).', 'error');
        return;
      }
      try {
        const resp = await fetch(`/api/tenants/${tenant}/sults/credentials`, {
          method: 'POST',
          headers: getAuthHeaders(),
          body: JSON.stringify({ token_v1: token_v1 || null, token_v2: token_v2 || null })
        });
        const data = await resp.json();
        if (!resp.ok) {
          showToast(`❌ Falha ao validar Sults: ${escapeHtml(data.detail || JSON.stringify(data))}`, 'error');
          return;
        }
        closeModal('modal-sults');
        showToast(`🎉 ${data.message || 'Sults conectada!'}`);
        loadTenantsData();
      } catch (err) {
        showToast(`Erro: ${err.message}`, 'error');
      }
    }

    function openYungasModal(tenant) {
      document.getElementById('form-yungas').reset();
      document.getElementById('yungas-tenant').value = tenant;
      document.getElementById('yungas-modal-title').innerText = `Login Yungas (${tenant})`;
      document.getElementById('modal-yungas').style.display = 'flex';
    }

    async function handleYungasLogin(e) {
      e.preventDefault();
      const tenant = document.getElementById('yungas-tenant').value;
      const body = {
        client_id: document.getElementById('yungas-client-id').value.trim(),
        client_secret: document.getElementById('yungas-client-secret').value.trim(),
        env: document.getElementById('yungas-env').value,
        scopes: document.getElementById('yungas-scopes').value.trim() || null,
        pex_api_key: document.getElementById('yungas-pex-key').value.trim() || null
      };
      try {
        const resp = await fetch(`/api/tenants/${tenant}/yungas/credentials`, {
          method: 'POST',
          headers: getAuthHeaders(),
          body: JSON.stringify(body)
        });
        const data = await resp.json();
        if (!resp.ok) {
          showToast(`❌ Falha no login Yungas: ${escapeHtml(data.detail || JSON.stringify(data))}`, 'error');
          return;
        }
        closeModal('modal-yungas');
        showToast(`🎉 Yungas conectada para o tenant "${tenant}".`);
        loadTenantsData();
      } catch (err) {
        showToast(`Erro: ${err.message}`, 'error');
      }
    }

    function openNewTenantModal() {
      document.getElementById('modal-new-tenant').style.display = 'flex';
    }

    function closeModal(id) {
      if (id === 'modal-whatsapp-qr') {
        stopWhatsAppQrPolling();
      }
      document.getElementById(id).style.display = 'none';
    }

    function openApiKeyModal(errorMsg = '') {
      const form = document.getElementById('form-login');
      if (form) form.reset();
      const errBox = document.getElementById('login-error');
      if (errBox) {
        errBox.innerText = errorMsg || '';
        errBox.style.display = errorMsg ? 'block' : 'none';
      }
      document.getElementById('modal-login').style.display = 'flex';
      setTimeout(() => {
        const input = document.getElementById('login-api-key');
        if (input) input.focus();
      }, 50);
    }

    function askForMasterKey() {
      openApiKeyModal();
    }

    function handleLoginSubmit(e) {
      e.preventDefault();
      const key = document.getElementById('login-api-key').value.trim();
      if (!key) return;
      masterKey = key;
      localStorage.setItem('mcp_master_key', masterKey);
      loadTenantsData();
    }

    function logoutDashboard() {
      masterKey = '';
      localStorage.removeItem('mcp_master_key');
      clearDashboardView();
      showToast('Sessão encerrada com sucesso.');
      openApiKeyModal();
    }

    async function handleCreateTenant(e) {
      e.preventDefault();
      const id = document.getElementById('new-tenant-id').value.trim();
      const name = document.getElementById('new-tenant-name').value.trim();
      const apiKey = document.getElementById('new-tenant-key').value.trim();

      try {
        const resp = await fetch('/api/tenants', {
          method: 'POST',
          headers: getAuthHeaders(),
          body: JSON.stringify({ id, name, api_key: apiKey || null })
        });
        if (!resp.ok) {
          const err = await resp.json();
          alert('Erro ao criar tenant: ' + (err.detail || JSON.stringify(err)));
          return;
        }
        closeModal('modal-new-tenant');
        document.getElementById('form-new-tenant').reset();
        showToast(`Tenant "${name}" adicionado com sucesso!`);
        loadTenantsData();
      } catch (err) {
        alert('Erro ao salvar tenant: ' + err.message);
      }
    }

    async function deleteTenant(id) {
      if (!confirm(`Tem certeza que deseja excluir o tenant "${id}" e desconectar suas contas?`)) return;
      try {
        const resp = await fetch(`/api/tenants/${id}`, {
          method: 'DELETE',
          headers: getAuthHeaders()
        });
        if (!resp.ok) {
          const err = await resp.json();
          alert('Erro ao excluir: ' + err.detail);
          return;
        }
        showToast(`Tenant "${id}" excluído.`);
        loadTenantsData();
      } catch (err) {
        alert('Erro: ' + err.message);
      }
    }

    async function disconnectService(service, tenant) {
      if (!confirm(`Deseja revogar a conexão de ${service.toUpperCase()} para "${tenant}"?`)) return;
      try {
        const resp = await fetch(`/api/tokens/${service}/${tenant}`, {
          method: 'DELETE',
          headers: getAuthHeaders()
        });
        showToast(`Conexão de ${service.toUpperCase()} removida.`);
        loadTenantsData();
      } catch (err) {
        alert('Erro: ' + err.message);
      }
    }

    async function forceRefreshToken(service, tenant) {
      showToast(`Tentando renovar token de ${service.toUpperCase()}...`);
      try {
        const resp = await fetch(`/${service}/${tenant}/reconnect`, {
          method: 'POST',
          headers: getAuthHeaders()
        });
        if (!resp.ok) {
          const err = await resp.json();
          showToast(`Falha ao renovar: ${err.detail || JSON.stringify(err)}`, 'error');
          return;
        }
        showToast(`Token de ${service.toUpperCase()} renovado com sucesso!`);
        loadTenantsData();
      } catch (err) {
        showToast(`Erro: ${err.message}`, 'error');
      }
    }

    function showAgentSetup(service, tenant, apiKey) {
      const base = window.location.origin;
      const listUrl = `${base}/${service}/${tenant}/tools`;
      const callUrl = `${base}/${service}/${tenant}/tools/{tool_name}`;
      const header = `x-api-key: ${apiKey}`;
      const curlSample = `curl -X POST "${base}/${service}/${tenant}/tools/NOME_DA_TOOL" \\\\
  -H "Content-Type: application/json" \\\\
  -H "x-api-key: ${apiKey}" \\\\
  -d '{"parametro": "valor"}'`;

      document.getElementById('setup-modal-title').innerText = `Setup Agente: ${service.toUpperCase()} (${tenant})`;
      const mcpUrl = `${base}/${service}/mcp`;
      const mcpJson = JSON.stringify({ mcpServers: { [`${service}-${tenant}`]: { type: 'http', url: mcpUrl, headers: { Authorization: `Bearer ${apiKey}` } } } }, null, 2);
      document.getElementById('setup-mcp-url').innerHTML = `<code>${mcpUrl}</code> <button class="copy-snippet-btn" onclick="copyText('${mcpUrl}')">Copiar</button>`;
      document.getElementById('setup-mcp-json').innerHTML = `<code>${escapeHtml(mcpJson)}</code>`;
      document.getElementById('setup-mcp-json').onclick = () => copyText(mcpJson);
      document.getElementById('setup-url-list').innerHTML = `<code>${listUrl}</code> <button class="copy-snippet-btn" onclick="copyText('${listUrl}')">Copiar</button>`;
      document.getElementById('setup-url-call').innerHTML = `<code>${callUrl}</code> <button class="copy-snippet-btn" onclick="copyText('${callUrl}')">Copiar</button>`;
      document.getElementById('setup-header').innerHTML = `<code>${header}</code> <button class="copy-snippet-btn" onclick="copyText('${header}')">Copiar</button>`;
      document.getElementById('setup-curl').innerHTML = `<code>${curlSample}</code> <button class="copy-snippet-btn" onclick="copyText(\`${curlSample}\`)">Copiar</button>`;

      document.getElementById('modal-agent-setup').style.display = 'flex';
    }

    async function inspectTools(service, tenant) {
      document.getElementById('tools-modal-title').innerText = `Ferramentas MCP: ${service.toUpperCase()} (${tenant})`;
      document.getElementById('tools-modal-content').innerHTML = '<p style="color: var(--text-muted); padding: 20px;">Consultando ferramentas em tempo real...</p>';
      document.getElementById('modal-tools').style.display = 'flex';

      try {
        const resp = await fetch(`/${service}/${tenant}/tools`, { headers: getAuthHeaders() });
        if (!resp.ok) {
          const err = await resp.json();
          document.getElementById('tools-modal-content').innerHTML = `<p style="color: var(--danger);">Erro ao listar ferramentas: ${err.detail || JSON.stringify(err)}</p>`;
          return;
        }
        const data = await resp.json();
        const tools = data.tools || [];
        if (tools.length === 0) {
          document.getElementById('tools-modal-content').innerHTML = '<p style="color: var(--text-muted);">Nenhuma ferramenta retornada pelo servidor.</p>';
          return;
        }

        document.getElementById('tools-modal-content').innerHTML = tools.map(t => `
          <div style="background: rgba(0,0,0,0.3); border: 1px solid var(--card-border); border-radius: 8px; padding: 14px; margin-bottom: 12px;">
            <div style="font-weight: 700; color: #fff; margin-bottom: 4px; font-family: 'JetBrains Mono', monospace;">${escapeHtml(t.name)}</div>
            <div style="font-size: 13px; color: var(--text-muted); margin-bottom: 8px;">${escapeHtml(t.description || 'Sem descrição')}</div>
            <details style="font-size: 12px; color: #94a3b8;">
              <summary style="cursor: pointer; color: #60a5fa;">Ver Schema de Argumentos (JSON)</summary>
              <pre style="background: #090d16; padding: 8px; border-radius: 6px; margin-top: 6px; overflow-x: auto;">${escapeHtml(JSON.stringify(t.inputSchema || {}, null, 2))}</pre>
            </details>
          </div>
        `).join('');
      } catch (err) {
        document.getElementById('tools-modal-content').innerHTML = `<p style="color: var(--danger);">Falha de comunicação: ${err.message}</p>`;
      }
    }

    function showMetaWebhookInfo(tenant) {
      const base = window.location.origin;
      const callbackUrl = `${base}/webhooks/meta`;
      const tenantCallbackUrl = `${base}/${tenant}/webhooks/meta`;
      const verifyToken = "meta_mcp_hub_token (ou o valor de META_VERIFY_TOKEN no seu .env)";
      
      const infoMsg = `📋 Configuração do Webhook no Meta for Developers:

1. Callback URL:
${callbackUrl}
(ou com tenant: ${tenantCallbackUrl})

2. Verify Token:
${verifyToken}

3. Assinatura de Campos:
- Objeto 'ad_account': with_issues_ad_objects, in_process_ad_objects, creative_fatigue
- Objeto 'page': leadgen`;

      alert(infoMsg);
    }

    function copyText(str) {
      navigator.clipboard.writeText(str).then(() => {
        showToast('Copiado para a área de transferência!');
      }).catch(err => {
        alert('Texto: ' + str);
      });
    }

    function formatSeconds(secs) {
      if (secs === null || secs === undefined) return 'N/D';
      if (secs <= 0) return 'Expirado';
      const m = Math.floor(secs / 60);
      const s = secs % 60;
      if (m > 60) {
        const h = Math.floor(m / 60);
        return `${h}h ${m % 60}m`;
      }
      return `${m}m ${s}s`;
    }

    function escapeHtml(str) {
      if (!str) return '';
      return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
    }
  </script>
</body>
</html>
"""
