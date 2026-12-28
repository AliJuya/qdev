from __future__ import annotations

import html


def build_live_dashboard_page(*, profile: str) -> str:
    title = f"QuantVisus Live | {profile}"
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(title)}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;700&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet" />
  <style>
    :root {{
      --bg: #07111d;
      --paper: rgba(13, 24, 42, 0.78);
      --paper-strong: rgba(8, 17, 32, 0.92);
      --border: rgba(141, 168, 204, 0.16);
      --text: #eff6ff;
      --muted: #8fa7c3;
      --accent: #36cfc9;
      --accent-2: #ffb44d;
      --positive: #23d18b;
      --negative: #ff6b7a;
      --shadow: 0 24px 80px rgba(0, 0, 0, 0.35);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      color: var(--text);
      font-family: "Space Grotesk", sans-serif;
      background:
        radial-gradient(circle at 15% 15%, rgba(54, 207, 201, 0.18), transparent 20%),
        radial-gradient(circle at 85% 10%, rgba(255, 180, 77, 0.14), transparent 18%),
        radial-gradient(circle at 75% 80%, rgba(35, 209, 139, 0.12), transparent 20%),
        linear-gradient(180deg, #050b14 0%, #091525 38%, #07111d 100%);
    }}
    .shell {{
      max-width: 1560px;
      margin: 0 auto;
      padding: 24px 18px 40px;
    }}
    .hero {{
      position: relative;
      overflow: hidden;
      padding: 22px 24px;
      border-radius: 24px;
      border: 1px solid var(--border);
      background: linear-gradient(135deg, rgba(54, 207, 201, 0.12), rgba(8, 17, 32, 0.88) 35%, rgba(255, 180, 77, 0.08));
      box-shadow: var(--shadow);
    }}
    .hero::after {{
      content: "";
      position: absolute;
      inset: auto -10% -60% auto;
      width: 320px;
      height: 320px;
      background: radial-gradient(circle, rgba(54, 207, 201, 0.18), transparent 60%);
      filter: blur(10px);
      pointer-events: none;
    }}
    .eyebrow {{
      font-family: "IBM Plex Mono", monospace;
      color: var(--accent);
      text-transform: uppercase;
      letter-spacing: 0.12em;
      font-size: 12px;
    }}
    h1 {{
      margin: 8px 0 10px;
      font-size: clamp(34px, 5vw, 54px);
      line-height: 0.95;
    }}
    .subline {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px 16px;
      align-items: center;
      color: var(--muted);
      font-size: 14px;
    }}
    .mono {{
      font-family: "IBM Plex Mono", monospace;
    }}
    .status-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin-top: 18px;
    }}
    .pill {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 10px 14px;
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.05);
      border: 1px solid rgba(255, 255, 255, 0.08);
      font-size: 13px;
      color: var(--text);
    }}
    .dot {{
      width: 9px;
      height: 9px;
      border-radius: 50%;
      background: var(--muted);
      box-shadow: 0 0 0 0 rgba(143, 167, 195, 0.45);
      animation: pulse 1.8s infinite;
    }}
    .dot.connected {{
      background: var(--positive);
      box-shadow: 0 0 0 0 rgba(35, 209, 139, 0.48);
    }}
    .dot.disconnected {{
      background: var(--negative);
      box-shadow: 0 0 0 0 rgba(255, 107, 122, 0.48);
    }}
    @keyframes pulse {{
      0% {{ box-shadow: 0 0 0 0 rgba(255,255,255,0.2); }}
      70% {{ box-shadow: 0 0 0 10px rgba(255,255,255,0); }}
      100% {{ box-shadow: 0 0 0 0 rgba(255,255,255,0); }}
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(12, minmax(0, 1fr));
      gap: 16px;
      margin-top: 18px;
    }}
    .card {{
      grid-column: span 12;
      border: 1px solid var(--border);
      border-radius: 22px;
      background: var(--paper);
      backdrop-filter: blur(14px);
      box-shadow: var(--shadow);
      padding: 18px;
    }}
    .metric {{
      min-height: 142px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }}
    .metric-label {{
      color: var(--muted);
      font-size: 12px;
      letter-spacing: 0.1em;
      text-transform: uppercase;
    }}
    .metric-value {{
      font-size: clamp(28px, 4vw, 42px);
      font-weight: 700;
      line-height: 1;
    }}
    .metric-foot {{
      color: var(--muted);
      font-size: 12px;
    }}
    .section-title {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      margin-bottom: 14px;
    }}
    .section-title h2 {{
      margin: 0;
      font-size: 18px;
    }}
    .section-title span {{
      color: var(--muted);
      font-size: 13px;
    }}
    .exposure-stack {{
      display: grid;
      gap: 10px;
    }}
    .exposure-row {{
      display: grid;
      grid-template-columns: 120px 1fr 88px;
      gap: 12px;
      align-items: center;
    }}
    .bar-track {{
      height: 12px;
      border-radius: 999px;
      overflow: hidden;
      background: rgba(255, 255, 255, 0.06);
      border: 1px solid rgba(255, 255, 255, 0.05);
    }}
    .bar-fill {{
      height: 100%;
      border-radius: 999px;
      background: linear-gradient(90deg, var(--accent), var(--accent-2));
    }}
    .positions-wrap {{
      overflow-x: auto;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      min-width: 1080px;
    }}
    th, td {{
      text-align: left;
      padding: 13px 10px;
      border-bottom: 1px solid rgba(255, 255, 255, 0.07);
      font-size: 14px;
      white-space: nowrap;
    }}
    th {{
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.08em;
      font-size: 11px;
    }}
    .side {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 6px 10px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 700;
    }}
    .side.long {{
      background: rgba(35, 209, 139, 0.12);
      color: var(--positive);
    }}
    .side.short {{
      background: rgba(255, 107, 122, 0.12);
      color: var(--negative);
    }}
    .pnl-positive {{
      color: var(--positive);
      font-weight: 700;
    }}
    .pnl-negative {{
      color: var(--negative);
      font-weight: 700;
    }}
    .empty {{
      padding: 32px 12px;
      color: var(--muted);
      text-align: center;
      font-size: 15px;
    }}
    .warning {{
      margin-top: 14px;
      padding: 12px 14px;
      border-radius: 16px;
      border: 1px solid rgba(255, 107, 122, 0.24);
      background: rgba(255, 107, 122, 0.1);
      color: #ffd6db;
      display: none;
    }}
    @media (min-width: 960px) {{
      .span-3 {{ grid-column: span 3; }}
      .span-4 {{ grid-column: span 4; }}
      .span-6 {{ grid-column: span 6; }}
      .span-8 {{ grid-column: span 8; }}
    }}
    @media (max-width: 959px) {{
      .span-3, .span-4, .span-6, .span-8 {{ grid-column: span 12; }}
      .hero {{ padding: 18px; }}
      .shell {{ padding-inline: 12px; }}
      .exposure-row {{ grid-template-columns: 92px 1fr 66px; }}
    }}
  </style>
</head>
<body>
  <div class="shell">
    <section class="hero">
      <div class="eyebrow">QuantVisus Live</div>
      <h1 id="hero-title">Loading broker state...</h1>
      <div class="subline">
        <span id="hero-account" class="mono">Waiting for QuantBridge</span>
        <span id="hero-updated">No snapshot yet</span>
      </div>
      <div class="status-row">
        <div class="pill"><span id="status-dot" class="dot"></span><span id="status-label">Connecting</span></div>
        <div class="pill">Venue <span id="venue-label" class="mono">-</span></div>
        <div class="pill">Profile <span id="profile-label" class="mono">{html.escape(profile)}</span></div>
      </div>
      <div id="warning-box" class="warning"></div>
    </section>

    <section class="grid">
      <article class="card metric span-3">
        <div class="metric-label">Equity</div>
        <div id="equity-value" class="metric-value">-</div>
        <div class="metric-foot">Current margin balance</div>
      </article>
      <article class="card metric span-3">
        <div class="metric-label">Available Balance</div>
        <div id="available-value" class="metric-value">-</div>
        <div class="metric-foot">Capital currently free</div>
      </article>
      <article class="card metric span-3">
        <div class="metric-label">Unrealized PnL</div>
        <div id="unpnl-value" class="metric-value">-</div>
        <div class="metric-foot">Mark-to-market across open positions</div>
      </article>
      <article class="card metric span-3">
        <div class="metric-label">Open Positions</div>
        <div id="positions-count" class="metric-value">0</div>
        <div class="metric-foot">Current active Binance positions</div>
      </article>

      <article class="card span-4">
        <div class="section-title">
          <h2>Connection</h2>
          <span>Bridge health</span>
        </div>
        <div class="exposure-stack">
          <div class="pill">Connected <span id="health-connected" class="mono">-</span></div>
          <div class="pill">Last update <span id="health-updated" class="mono">-</span></div>
          <div class="pill">Open orders <span id="orders-count" class="mono">0</span></div>
        </div>
      </article>

      <article class="card span-8">
        <div class="section-title">
          <h2>Exposure By Symbol</h2>
          <span>Share of open notional</span>
        </div>
        <div id="exposure-stack" class="exposure-stack">
          <div class="empty">Waiting for live exposure data.</div>
        </div>
      </article>

      <article class="card span-12">
        <div class="section-title">
          <h2>Open Positions</h2>
          <span id="positions-caption">Streaming from QuantBridge</span>
        </div>
        <div class="positions-wrap">
          <table>
            <thead>
              <tr>
                <th>Symbol</th>
                <th>Side</th>
                <th>Quantity</th>
                <th>Entry</th>
                <th>Mark</th>
                <th>Notional</th>
                <th>Unrealized PnL</th>
                <th>Realized PnL</th>
                <th>Leverage</th>
                <th>Liq</th>
                <th>SL</th>
                <th>TP</th>
                <th>Strategy</th>
                <th>Signal</th>
              </tr>
            </thead>
            <tbody id="positions-body">
              <tr><td colspan="14" class="empty">Waiting for live positions.</td></tr>
            </tbody>
          </table>
        </div>
      </article>
    </section>
  </div>

  <script>
    const byId = (id) => document.getElementById(id);
    const escapeHtml = (value) => String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");

    function setText(id, value) {{
      byId(id).textContent = value ?? "-";
    }}

    function renderExposure(exposures) {{
      const root = byId("exposure-stack");
      if (!exposures || exposures.length === 0) {{
        root.innerHTML = '<div class="empty">No open exposures.</div>';
        return;
      }}
      root.innerHTML = exposures.map((row) => `
        <div class="exposure-row">
          <div><strong>${{escapeHtml(row.symbol)}}</strong></div>
          <div class="bar-track"><div class="bar-fill" style="width:${{Math.max(3, row.share_pct)}}%"></div></div>
          <div class="mono">${{escapeHtml(row.share_pct.toFixed(2))}}%</div>
        </div>
      `).join("");
    }}

    function renderPositions(rows) {{
      const body = byId("positions-body");
      if (!rows || rows.length === 0) {{
        body.innerHTML = '<tr><td colspan="14" class="empty">No open Binance positions.</td></tr>';
        return;
      }}
      body.innerHTML = rows.map((row) => {{
        const pnlClass = row.pnl_positive ? "pnl-positive" : "pnl-negative";
        const sideClass = row.side && row.side.toLowerCase().includes("short") ? "short" : "long";
        return `
          <tr>
            <td><strong>${{escapeHtml(row.symbol)}}</strong></td>
            <td><span class="side ${{sideClass}}">${{escapeHtml(row.side)}}</span></td>
            <td class="mono">${{escapeHtml(row.quantity)}}</td>
            <td class="mono">${{escapeHtml(row.entry_price)}}</td>
            <td class="mono">${{escapeHtml(row.mark_price)}}</td>
            <td class="mono">${{escapeHtml(row.notional)}}</td>
            <td class="mono ${{pnlClass}}">${{escapeHtml(row.unrealized_pnl)}}</td>
            <td class="mono">${{escapeHtml(row.realized_pnl)}}</td>
            <td class="mono">${{escapeHtml(row.leverage)}}</td>
            <td class="mono">${{escapeHtml(row.liquidation_price)}}</td>
            <td class="mono">${{escapeHtml(row.stop_loss)}}</td>
            <td class="mono">${{escapeHtml(row.take_profit)}}</td>
            <td class="mono">${{escapeHtml(row.strategy_id)}}</td>
            <td class="mono">${{escapeHtml(row.signal_id)}}</td>
          </tr>
        `;
      }}).join("");
    }}

    function render(payload) {{
      const connected = Boolean(payload?.profile?.connected);
      document.title = `QuantVisus Live | ${{payload?.profile?.profile_id || "unknown"}}`;
      setText("hero-title", `${{payload?.profile?.profile_id || "unknown"}} Open Positions`);
      setText("hero-account", `${{payload?.profile?.account_id || "-"}} • ${{payload?.profile?.account_type || "-"}}`);
      setText("hero-updated", `Last update: ${{payload?.summary?.last_update_ts || "-"}}`);
      setText("status-label", connected ? "Connected" : "Degraded");
      setText("venue-label", payload?.profile?.venue || "-");
      setText("profile-label", payload?.profile?.profile_id || "-");
      setText("equity-value", payload?.summary?.equity || "-");
      setText("available-value", payload?.summary?.available_balance || "-");
      setText("unpnl-value", payload?.summary?.unrealized_pnl || "-");
      setText("positions-count", String(payload?.summary?.open_positions ?? 0));
      setText("orders-count", String(payload?.summary?.open_orders ?? 0));
      setText("health-connected", connected ? "yes" : "no");
      setText("health-updated", payload?.summary?.last_update_ts || "-");
      setText("positions-caption", connected ? "Streaming live from QuantBridge" : "Awaiting healthy bridge connection");
      const dot = byId("status-dot");
      dot.className = `dot ${{connected ? "connected" : "disconnected"}}`;

      const warningBox = byId("warning-box");
      const warnings = [...(payload?.health?.warnings || [])];
      if (payload?.error) {{
        warnings.unshift(payload.error);
      }}
      if (warnings.length > 0) {{
        warningBox.style.display = "block";
        warningBox.innerHTML = warnings.map((item) => `<div>${{escapeHtml(item)}}</div>`).join("");
      }} else {{
        warningBox.style.display = "none";
        warningBox.innerHTML = "";
      }}
      renderExposure(payload?.exposures || []);
      renderPositions(payload?.positions || []);
    }}

    async function fetchInitial() {{
      const response = await fetch("/api/state", {{ cache: "no-store" }});
      const payload = await response.json();
      render(payload);
    }}

    function connectStream() {{
      const source = new EventSource("/api/stream");
      source.onmessage = (event) => {{
        render(JSON.parse(event.data));
      }};
      source.onerror = () => {{
        byId("status-dot").className = "dot disconnected";
        setText("status-label", "Reconnecting");
      }};
      return source;
    }}

    fetchInitial().catch(() => {{}});
    connectStream();
  </script>
</body>
</html>"""

