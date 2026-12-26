"""Interactive Multi-Pane HTML5 Canvas UI & Hardened Schwab Data Configurator Modal for Charts v1.0.1 (Made by Clobr)."""
from __future__ import annotations

from .schwab_configurator import DEFAULT_CALLBACK_URL
_CHARTS_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width,initial-scale=1"/>
  <title>Charts · Made by Clobr</title>
  <style>
    :root {
      --bg: #0a0d13; --panel: #111622; --in: #0d111a; --fg: #e6ecf5; --mut: #8491a6;
      --cyan: #38bdf8; --grn: #22c55e; --red: #ef4444; --amb: #f59e0b; --purp: #a855f7;
      --bdr: rgba(255,255,255,0.08);
    }
    * { box-sizing: border-box; }
    body { margin: 0; background: var(--bg); color: var(--fg); font-family: -apple-system, BlinkMacSystemFont, "Inter", system-ui, sans-serif; font-size: 12.5px; height: 100vh; display: flex; flex-direction: column; overflow: hidden; }
    .tnum, code, td, th { font-variant-numeric: tabular-nums lining-nums; }
    header { height: 48px; padding: 0 14px; border-bottom: 1px solid var(--bdr); background: #0e131d; display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-shrink: 0; }
    .brand { display: flex; align-items: center; gap: 9px; font-weight: 720; letter-spacing: 0.02em; }
    .dot { width: 8px; height: 8px; border-radius: 99px; background: var(--cyan); box-shadow: 0 0 9px var(--cyan); }
    .toolbar { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
    .btn { height: 28px; padding: 0 10px; border-radius: 6px; border: 1px solid var(--bdr); background: #182030; color: var(--fg); font-size: 11.8px; font-weight: 600; cursor: pointer; }
    .btn.act { background: rgba(56,189,248,0.18); border-color: rgba(56,189,248,0.55); color: var(--cyan); }
    .btn.pri { background: var(--cyan); color: #041019; border-color: transparent; font-weight: 700; }
    .inp { height: 28px; padding: 0 9px; border-radius: 6px; border: 1px solid var(--bdr); background: var(--in); color: var(--fg); font-family: ui-monospace, SFMono-Regular, monospace; font-size: 12px; }
    .pill { height: 28px; padding: 0 11px; border-radius: 999px; border: 1px solid var(--bdr); display: inline-flex; align-items: center; gap: 7px; font-size: 11.3px; font-weight: 680; cursor: pointer; background: #151c29; }
    .pill.live { border-color: rgba(34,197,94,0.45); color: var(--grn); }
    .pill.demo { border-color: rgba(245,158,11,0.45); color: var(--amb); }
    .workspace { flex: 1; display: flex; min-height: 0; }
    aside { width: 196px; border-right: 1px solid var(--bdr); background: var(--panel); display: flex; flex-direction: column; flex-shrink: 0; }
    .side-hdr { padding: 10px 12px 7px; font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: var(--mut); border-bottom: 1px solid var(--bdr); }
    .w-item { padding: 9px 12px; border-bottom: 1px solid rgba(255,255,255,0.04); display: flex; justify-content: space-between; align-items: center; cursor: pointer; }
    .w-item:hover, .w-item.act { background: rgba(56,189,248,0.10); }
    .stage { flex: 1; display: flex; flex-direction: column; min-width: 0; position: relative; }
    .hud-bar { padding: 7px 14px; border-bottom: 1px solid var(--bdr); display: flex; justify-content: space-between; align-items: center; gap: 12px; background: rgba(17,22,34,0.65); font-family: ui-monospace, SFMono-Regular, monospace; font-size: 11.8px; }
    #chart-wrap { flex: 1; position: relative; min-height: 0; }
    canvas { display: block; width: 100%; height: 100%; cursor: crosshair; }
    #parity-wrap { flex: 1; overflow: auto; padding: 16px 20px; display: none; }
    table { width: 100%; border-collapse: collapse; font-size: 12px; }
    th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--bdr); }
    th { font-size: 10.2px; text-transform: uppercase; color: var(--mut); }
    .backdrop { position: fixed; inset: 0; background: rgba(3,6,12,0.74); backdrop-filter: blur(6px); display: none; align-items: center; justify-content: center; z-index: 900; padding: 16px; }
    .backdrop.open { display: flex; }
    .modal { width: min(560px, 100%); background: #131926; border: 1px solid rgba(255,255,255,0.13); border-radius: 12px; padding: 18px 20px; box-shadow: 0 24px 64px rgba(0,0,0,0.6); }
    .field { margin-bottom: 11px; display: flex; flex-direction: column; gap: 4px; }
    .field label { font-size: 11px; font-weight: 650; color: var(--mut); }
    .field input { width: 100%; height: 33px; }
    .step-box { padding: 10px 12px; border-radius: 8px; background: rgba(0,0,0,0.24); border: 1px solid var(--bdr); margin-bottom: 10px; font-size: 11.8px; line-height: 1.48; }
  </style>
</head>
<body>
  <header>
    <div class="brand">
      <span class="dot"></span>
      <span>CHARTS</span>
      <span style="color:var(--mut);font-weight:500;font-size:11.5px">Made by Clobr</span>
    </div>
    <div class="toolbar">
      <input id="sym-in" class="inp" style="width:78px;text-transform:uppercase;font-weight:700" value="SPY" onkeydown="if(event.key==='Enter')setSymbol(this.value)"/>
      <button class="btn" onclick="setSymbol(document.getElementById('sym-in').value)">Load</button>
      <span style="width:1px;height:18px;background:var(--bdr)"></span>
      <button class="btn tf-btn" data-tf="1m" onclick="setTf('1m')">1m</button>
      <button class="btn tf-btn act" data-tf="5m" onclick="setTf('5m')">5m</button>
      <button class="btn tf-btn" data-tf="15m" onclick="setTf('15m')">15m</button>
      <button class="btn tf-btn" data-tf="1H" onclick="setTf('1H')">1H</button>
      <button class="btn tf-btn" data-tf="1D" onclick="setTf('1D')">1D</button>
      <span style="width:1px;height:18px;background:var(--bdr)"></span>
      <button class="btn ind-btn act" id="tog-ema" onclick="toggleInd('ema')">EMA 9/21/50</button>
      <button class="btn ind-btn act" id="tog-vwap" onclick="toggleInd('vwap')">VWAP</button>
      <button class="btn ind-btn" id="tog-bb" onclick="toggleInd('bb')">Bollinger</button>
      <button class="btn ind-btn act" id="tog-osc" onclick="cycleOsc()">Lower: RSI-14</button>
      <span style="width:1px;height:18px;background:var(--bdr)"></span>
      <button class="btn act" id="tab-chart" onclick="setTab('chart')">Candles</button>
      <button class="btn" id="tab-parity" onclick="setTab('parity')">Put-Call Parity</button>
    </div>
    <div style="display:flex;align-items:center;gap:8px">
      <div id="src-pill" class="pill demo" onclick="openConfigModal()" title="Configure Charles Schwab Market Data">
        <span id="src-dot" style="width:7px;height:7px;border-radius:99px;background:currentColor"></span>
        <span id="src-lbl">DEMO FEED · Configure Schwab</span>
      </div>
    </div>
  </header>

  <div class="workspace">
    <aside>
      <div class="side-hdr">Watchlist</div>
      <div id="wlist" style="overflow-y:auto;flex:1"></div>
      <div style="padding:10px 12px;border-top:1px solid var(--bdr);font-size:11px;color:var(--mut)">
        Scroll wheel: Zoom bars<br/>Click + drag: Pan history<br/><code>clobr.org</code> · MIT Open Source
      </div>
    </aside>

    <section class="stage">
      <div class="hud-bar">
        <div id="ohlc-hud">Loading...</div>
        <div id="ind-hud" style="color:var(--mut)"></div>
      </div>
      <div id="chart-wrap"><canvas id="cv"></canvas></div>
      <div id="parity-wrap">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
          <div><b id="par-title" style="font-size:15px">Options Put-Call Parity &amp; Implied Forward</b> <span id="par-sub" style="color:var(--mut);margin-left:8px"></span></div>
          <button class="btn" onclick="loadParity()">Refresh Chain</button>
        </div>
        <div class="step-box" style="margin-bottom:12px;border-left:3px solid var(--amb);color:var(--mut)"><b style="color:var(--fg)">Non-Affiliation &amp; Non-Investment-Advice Notice:</b> Clobr Charts is an independent open-source software tool maintained by the Clobr project and is <b>not affiliated with, endorsed by, or sponsored by The Charles Schwab Corporation</b>. Put-Call Parity and implied forward metrics are theoretical educational calculations and do not constitute investment, brokerage, or options-trading advice.</div>
        <table>
          <thead><tr><th>Strike</th><th>Call Mid</th><th>Put Mid</th><th>C - P</th><th>Theo (S - PV(K))</th><th>Parity Residual</th><th>Implied Forward</th><th>Basis (bps)</th></tr></thead>
          <tbody id="par-tb"></tbody>
        </table>
      </div>
    </section>
  </div>

  <div id="cfg-modal" class="backdrop" onclick="if(event.target===this)closeConfigModal()">
    <div class="modal">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
        <div>
          <div style="font-size:15px;font-weight:720">Charles Schwab Data Configurator</div>
          <div style="font-size:11.3px;color:var(--mut)">Bring-your-own-credentials OAuth2 setup · Stored locally with <code>0600</code> permissions</div>
        </div>
        <button class="btn" onclick="closeConfigModal()">Close</button>
      </div>

      <div class="step-box">
        <b>Step 1 — Save Developer App Credentials</b><br/>
        Create an Individual Developer app on the Charles Schwab Developer Portal (<i>Market Data Production</i>) using your local loopback callback URI (<code>__DEFAULT_CB__</code>).
        <div class="field" style="margin-top:8px">
          <label>Schwab App Key (Client ID) <span id="cur-key" style="color:var(--cyan)"></span></label>
          <input id="cfg-key" class="inp" placeholder="Paste your Schwab App Key"/>
        </div>
        <div class="field">
          <label>Schwab App Secret <span id="cur-sec" style="color:var(--cyan)"></span></label>
          <input id="cfg-sec" class="inp" type="password" placeholder="Paste your Schwab App Secret"/>
        </div>
        <div class="field">
          <label>Callback Redirect URI</label>
          <input id="cfg-cb" class="inp" value="__DEFAULT_CB__"/>
        </div>
        <button class="btn pri" onclick="saveSchwabCreds()">Save App Credentials Locally</button>
      </div>

      <div class="step-box">
        <b>Step 2 — Authorize in Browser &amp; Paste Redirect URL</b><br/>
        Click <b>Open Schwab Login Tab</b>, sign in, approve access, and copy the full redirected callback URL (containing <code>?code=...</code>) from your browser's address bar.
        <div style="margin:8px 0">
          <button class="btn" onclick="openSchwabAuth()">Open Schwab Login Tab</button>
        </div>
        <div class="field">
          <label>Pasted Callback Redirect URL (or Raw Authorization Code)</label>
          <input id="cfg-code" class="inp" placeholder="Paste full redirected callback URL (?code=...)"/>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn pri" onclick="exchangeSchwabCode()">Exchange Code &amp; Activate Live Feed</button>
          <button class="btn" onclick="toggleFeedMode()">Toggle Live / Offline Demo</button>
          <button class="btn" style="color:var(--red)" onclick="wipeSchwab()">Wipe Local Credentials</button>
        </div>
      </div>

      <div class="step-box" style="margin-bottom:8px"><b>7-Day Schwab Refresh Token Status:</b> <span id="cfg-refresh-ttl" style="color:var(--amb)">Not yet authorized</span><br/><span style="color:var(--mut);font-size:11px">Not affiliated with or endorsed by The Charles Schwab Corporation. Credentials remain strictly on this machine.</span></div>
      <div id="cfg-msg" style="font-family:ui-monospace,monospace;font-size:11.5px;color:var(--cyan);min-height:18px"></div>
    </div>
  </div>

  <script>
    var CLOBR_CSRF = "__CLOBR_CSRF__";
    var WATCH = ["SPY", "QQQ", "NVDA", "AAPL", "MSFT", "AMD", "TSLA", "IBIT"];
    var STATE = {
      symbol: "SPY", tf: "5m", tab: "chart",
      showEma: true, showVwap: true, showBb: false, osc: "rsi",
      candles: [], ind: {}, source: "demo_offline", note: null,
      viewCount: 100, panRight: 0, hoverIdx: -1, cfg: {}
    };

    function esc(s){ return String(s==null?"":s).replace(/[&<>"']/g,function(c){return ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c];}); }

    function renderWatchlist() {
      var el = document.getElementById("wlist");
      el.innerHTML = WATCH.map(function(sym) {
        var act = sym === STATE.symbol ? " act" : "";
        return '<div class="w-item' + act + '" onclick="setSymbol(\'' + sym + '\')"><b>' + sym + '</b><span style="color:var(--mut);font-size:11px">' + STATE.tf + '</span></div>';
      }).join("");
    }

    async function refreshCfgStatus() {
      var r = await fetch("/api/schwab/status", {cache:"no-store"});
      var d = await r.json();
      STATE.cfg = d;
      var pill = document.getElementById("src-pill");
      var lbl = document.getElementById("src-lbl");
      if (d.active_source === "schwab_live") {
        pill.className = "pill live";
        lbl.textContent = "SCHWAB LIVE · Connected";
      } else {
        pill.className = "pill demo";
        lbl.textContent = d.configured_credentials ? "DEMO MODE · Schwab Key Saved" : "DEMO FEED · Configure Schwab";
      }
      document.getElementById("cur-key").textContent = d.app_key_masked ? ("(" + d.app_key_masked + ")") : "";
      document.getElementById("cur-sec").textContent = d.app_secret_masked ? ("(" + d.app_secret_masked + ")") : "";
      if (d.callback_url) document.getElementById("cfg-cb").value = d.callback_url;
      var ttlEl = document.getElementById("cfg-refresh-ttl");
      if (ttlEl && d.refresh_countdown_label) ttlEl.textContent = d.refresh_countdown_label;
    }

    async function loadChart() {
      var r = await fetch("/api/candles?symbol=" + encodeURIComponent(STATE.symbol) + "&tf=" + encodeURIComponent(STATE.tf), {cache:"no-store"});
      var d = await r.json();
      STATE.candles = d.candles || [];
      STATE.ind = d.indicators || {};
      STATE.source = d.source || "demo_offline";
      STATE.note = d.note || null;
      STATE.panRight = 0;
      STATE.hoverIdx = STATE.candles.length - 1;
      renderWatchlist();
      drawChart();
      if (STATE.tab === "parity") await loadParity();
    }

    async function loadParity() {
      var r = await fetch("/api/options/parity?symbol=" + encodeURIComponent(STATE.symbol), {cache:"no-store"});
      var d = await r.json();
      var p = d.parity || {};
      document.getElementById("par-title").textContent = STATE.symbol + " Put-Call Parity (" + (p.dte_days || 21) + " DTE)";
      document.getElementById("par-sub").textContent = "Spot $" + p.spot + " \u00b7 Theo Fwd $" + p.theoretical_forward + " \u00b7 Implied Fwd $" + p.consensus_implied_forward + " (" + d.source + ")";
      document.getElementById("par-tb").innerHTML = (p.rows || []).map(function(x) {
        var col = Math.abs(x.basis_bps) > 15 ? "var(--amb)" : "var(--grn)";
        return '<tr><td><b>$' + x.strike.toFixed(2) + '</b></td><td>$' + x.call_mid.toFixed(2) + '</td><td>$' + x.put_mid.toFixed(2) + '</td><td>' + x.c_minus_p.toFixed(3) + '</td><td>' + x.theo_s_minus_pv_k.toFixed(3) + '</td><td>' + x.parity_residual.toFixed(3) + '</td><td><b>$' + x.implied_forward.toFixed(2) + '</b></td><td style="color:' + col + '">' + x.basis_bps.toFixed(2) + ' bps</td></tr>';
      }).join("");
    }

    function setSymbol(s) {
      var clean = String(s || "").trim().toUpperCase();
      if (!clean) return;
      STATE.symbol = clean;
      document.getElementById("sym-in").value = clean;
      if (WATCH.indexOf(clean) === -1) WATCH.unshift(clean);
      loadChart();
    }

    function setTf(tf) {
      STATE.tf = tf;
      var btns = document.querySelectorAll(".tf-btn");
      for (var i = 0; i < btns.length; i++) btns[i].classList.toggle("act", btns[i].getAttribute("data-tf") === tf);
      loadChart();
    }

    function toggleInd(which) {
      if (which === "ema") { STATE.showEma = !STATE.showEma; document.getElementById("tog-ema").classList.toggle("act", STATE.showEma); }
      if (which === "vwap") { STATE.showVwap = !STATE.showVwap; document.getElementById("tog-vwap").classList.toggle("act", STATE.showVwap); }
      if (which === "bb") { STATE.showBb = !STATE.showBb; document.getElementById("tog-bb").classList.toggle("act", STATE.showBb); }
      drawChart();
    }

    function cycleOsc() {
      STATE.osc = STATE.osc === "rsi" ? "macd" : "rsi";
      document.getElementById("tog-osc").textContent = STATE.osc === "rsi" ? "Lower: RSI-14" : "Lower: MACD";
      drawChart();
    }

    function setTab(tab) {
      STATE.tab = tab;
      document.getElementById("tab-chart").classList.toggle("act", tab === "chart");
      document.getElementById("tab-parity").classList.toggle("act", tab === "parity");
      document.getElementById("chart-wrap").style.display = tab === "chart" ? "block" : "none";
      document.getElementById("parity-wrap").style.display = tab === "parity" ? "block" : "none";
      if (tab === "parity") loadParity(); else drawChart();
    }

    function drawLineSeries(ctx, arr, i0, i1, xOf, yOf, color, width, dash) {
      if (!arr) return;
      ctx.save();
      ctx.strokeStyle = color;
      ctx.lineWidth = width || 1.35;
      if (dash) ctx.setLineDash(dash);
      ctx.beginPath();
      var started = false;
      for (var i = i0; i <= i1; i++) {
        var v = arr[i];
        if (v == null) continue;
        var px = xOf(i), py = yOf(v);
        if (!started) { ctx.moveTo(px, py); started = true; } else { ctx.lineTo(px, py); }
      }
      ctx.stroke();
      ctx.restore();
    }

    function drawChart() {
      var wrap = document.getElementById("chart-wrap");
      var cv = document.getElementById("cv");
      if (!wrap || !cv || STATE.tab !== "chart") return;
      var dpr = window.devicePixelRatio || 1;
      var W = wrap.clientWidth, H = wrap.clientHeight;
      if (W < 40 || H < 40) return;
      cv.width = Math.floor(W * dpr);
      cv.height = Math.floor(H * dpr);
      var ctx = cv.getContext("2d");
      ctx.scale(dpr, dpr);
      ctx.fillStyle = "#0a0d13";
      ctx.fillRect(0, 0, W, H);

      var cs = STATE.candles;
      if (!cs.length) return;
      var n = cs.length;
      var count = Math.max(24, Math.min(n, STATE.viewCount));
      var i1 = Math.max(count - 1, n - 1 - STATE.panRight);
      var i0 = Math.max(0, i1 - count + 1);
      var vis = i1 - i0 + 1;

      var padL = 12, padR = 64, padT = 14, padB = 24;
      var chartW = W - padL - padR;
      var mainH = Math.floor((H - padT - padB) * 0.70);
      var oscTop = padT + mainH + 14;
      var oscH = H - oscTop - padB;

      var hi = -Infinity, lo = Infinity, maxV = 1;
      for (var i = i0; i <= i1; i++) {
        if (cs[i].h > hi) hi = cs[i].h;
        if (cs[i].l < lo) lo = cs[i].l;
        if (cs[i].v > maxV) maxV = cs[i].v;
        if (STATE.showBb && STATE.ind.bollinger) {
          var bu = STATE.ind.bollinger.upper[i], bl = STATE.ind.bollinger.lower[i];
          if (bu != null && bu > hi) hi = bu;
          if (bl != null && bl < lo) lo = bl;
        }
      }
      var span = Math.max(0.01, (hi - lo) * 1.08);
      var pMax = hi + span * 0.04, pMin = lo - span * 0.04;
      var stepX = chartW / vis;
      function xOf(idx) { return padL + (idx - i0 + 0.5) * stepX; }
      function yOf(px) { return padT + (1.0 - (px - pMin) / (pMax - pMin)) * mainH; }

      ctx.strokeStyle = "rgba(255,255,255,0.05)";
      ctx.fillStyle = "#8491a6";
      ctx.font = "10.5px ui-monospace, SFMono-Regular, monospace";
      for (var g = 0; g <= 5; g++) {
        var gy = padT + (mainH * g) / 5;
        var gp = pMax - ((pMax - pMin) * g) / 5;
        ctx.beginPath(); ctx.moveTo(padL, gy); ctx.lineTo(W - padR, gy); ctx.stroke();
        ctx.fillText(gp.toFixed(2), W - padR + 6, gy + 3.5);
      }

      var bw = Math.max(2.0, Math.min(14.0, stepX * 0.68));
      for (var j = i0; j <= i1; j++) {
        var c = cs[j], cx = xOf(j);
        var up = c.c >= c.o;
        var vh = (c.v / maxV) * (mainH * 0.20);
        ctx.fillStyle = up ? "rgba(34,197,94,0.16)" : "rgba(239,68,68,0.16)";
        ctx.fillRect(cx - bw * 0.5, padT + mainH - vh, bw, vh);

        ctx.strokeStyle = up ? "#22c55e" : "#ef4444";
        ctx.fillStyle = up ? "#22c55e" : "#ef4444";
        ctx.lineWidth = 1.2;
        ctx.beginPath(); ctx.moveTo(cx, yOf(c.h)); ctx.lineTo(cx, yOf(c.l)); ctx.stroke();
        var yo = yOf(c.o), yc = yOf(c.c);
        var top = Math.min(yo, yc), bh = Math.max(1.5, Math.abs(yc - yo));
        ctx.fillRect(cx - bw * 0.5, top, bw, bh);
      }

      if (STATE.showEma) {
        drawLineSeries(ctx, STATE.ind.ema9, i0, i1, xOf, yOf, "#38bdf8", 1.3);
        drawLineSeries(ctx, STATE.ind.ema21, i0, i1, xOf, yOf, "#f59e0b", 1.3);
        drawLineSeries(ctx, STATE.ind.ema50, i0, i1, xOf, yOf, "#a855f7", 1.3);
      }
      if (STATE.showVwap) {
        drawLineSeries(ctx, STATE.ind.vwap, i0, i1, xOf, yOf, "#eab308", 1.3, [4, 3]);
      }
      if (STATE.showBb && STATE.ind.bollinger) {
        drawLineSeries(ctx, STATE.ind.bollinger.upper, i0, i1, xOf, yOf, "rgba(148,163,184,0.55)", 1.1);
        drawLineSeries(ctx, STATE.ind.bollinger.lower, i0, i1, xOf, yOf, "rgba(148,163,184,0.55)", 1.1);
      }

      ctx.strokeStyle = "rgba(255,255,255,0.09)";
      ctx.beginPath(); ctx.moveTo(padL, oscTop - 6); ctx.lineTo(W - padR, oscTop - 6); ctx.stroke();
      if (STATE.osc === "rsi" && STATE.ind.rsi14) {
        function yRsi(v) { return oscTop + (1.0 - v / 100.0) * oscH; }
        ctx.strokeStyle = "rgba(255,255,255,0.07)";
        ctx.setLineDash([3, 3]);
        ctx.beginPath(); ctx.moveTo(padL, yRsi(70)); ctx.lineTo(W - padR, yRsi(70)); ctx.moveTo(padL, yRsi(30)); ctx.lineTo(W - padR, yRsi(30)); ctx.stroke();
        ctx.setLineDash([]);
        ctx.fillText("70", W - padR + 6, yRsi(70) + 3);
        ctx.fillText("30", W - padR + 6, yRsi(30) + 3);
        drawLineSeries(ctx, STATE.ind.rsi14, i0, i1, xOf, yRsi, "#38bdf8", 1.4);
      } else if (STATE.ind.macd) {
        var mc = STATE.ind.macd;
        var mAbs = 0.01;
        for (var k = i0; k <= i1; k++) {
          mAbs = Math.max(mAbs, Math.abs(mc.macd[k] || 0), Math.abs(mc.signal[k] || 0), Math.abs(mc.hist[k] || 0));
        }
        function yMacd(v) { return oscTop + (0.5 - v / (2.2 * mAbs)) * oscH; }
        var yZero = yMacd(0);
        for (var m = i0; m <= i1; m++) {
          var hv = mc.hist[m] || 0, yh = yMacd(hv);
          ctx.fillStyle = hv >= 0 ? "rgba(34,197,94,0.42)" : "rgba(239,68,68,0.42)";
          ctx.fillRect(xOf(m) - bw * 0.4, Math.min(yZero, yh), bw * 0.8, Math.max(1, Math.abs(yh - yZero)));
        }
        drawLineSeries(ctx, mc.macd, i0, i1, xOf, yMacd, "#38bdf8", 1.3);
        drawLineSeries(ctx, mc.signal, i0, i1, xOf, yMacd, "#f59e0b", 1.2);
      }

      var hIdx = (STATE.hoverIdx >= i0 && STATE.hoverIdx <= i1) ? STATE.hoverIdx : i1;
      var hc = cs[hIdx];
      if (STATE.hoverIdx >= i0 && STATE.hoverIdx <= i1) {
        var hx = xOf(hIdx), hy = yOf(hc.c);
        ctx.strokeStyle = "rgba(255,255,255,0.22)";
        ctx.setLineDash([4, 4]);
        ctx.beginPath(); ctx.moveTo(hx, padT); ctx.lineTo(hx, H - padB); ctx.moveTo(padL, hy); ctx.lineTo(W - padR, hy); ctx.stroke();
        ctx.setLineDash([]);
      }
      var chg = ((hc.c - hc.o) / Math.max(hc.o, 1e-6)) * 100.0;
      var dtStr = new Date(hc.t * 1000).toISOString().replace("T", " ").slice(0, 16);
      document.getElementById("ohlc-hud").innerHTML =
        "<b>" + esc(STATE.symbol) + "</b> (" + esc(STATE.tf) + ") \u00b7 " + dtStr +
        " \u00b7 O <b>" + hc.o.toFixed(2) + "</b> H <b>" + hc.h.toFixed(2) + "</b> L <b>" + hc.l.toFixed(2) +
        "</b> C <b style='color:" + (chg >= 0 ? "var(--grn)" : "var(--red)") + "'>" + hc.c.toFixed(2) + " (" + (chg >= 0 ? "+" : "") + chg.toFixed(2) + "%)</b> Vol " + hc.v.toLocaleString();
      var e9 = STATE.ind.ema9 && STATE.ind.ema9[hIdx], vw = STATE.ind.vwap && STATE.ind.vwap[hIdx], rs = STATE.ind.rsi14 && STATE.ind.rsi14[hIdx];
      document.getElementById("ind-hud").textContent =
        "EMA9 " + (e9 != null ? e9.toFixed(2) : "--") + " \u00b7 VWAP " + (vw != null ? vw.toFixed(2) : "--") +
        " \u00b7 RSI14 " + (rs != null ? rs.toFixed(1) : "--") + (STATE.note ? (" \u00b7 " + STATE.note) : "");
    }

    (function bindCanvasEvents() {
      var cv = document.getElementById("cv");
      var dragging = false, startX = 0, startPan = 0;
      cv.addEventListener("mousemove", function(e) {
        var rect = cv.getBoundingClientRect();
        var cs = STATE.candles;
        if (!cs.length) return;
        var count = Math.max(24, Math.min(cs.length, STATE.viewCount));
        var i1 = Math.max(count - 1, cs.length - 1 - STATE.panRight);
        var i0 = Math.max(0, i1 - count + 1);
        var vis = i1 - i0 + 1;
        var chartW = rect.width - 76;
        if (dragging) {
          var dxBars = Math.round(((e.clientX - startX) / Math.max(chartW, 1)) * vis);
          STATE.panRight = Math.max(0, Math.min(cs.length - count, startPan + dxBars));
        } else {
          var rel = Math.max(0, Math.min(0.999, (e.clientX - rect.left - 12) / Math.max(chartW, 1)));
          STATE.hoverIdx = i0 + Math.floor(rel * vis);
        }
        drawChart();
      });
      cv.addEventListener("mousedown", function(e) { dragging = true; startX = e.clientX; startPan = STATE.panRight; });
      window.addEventListener("mouseup", function() { dragging = false; });
      cv.addEventListener("wheel", function(e) {
        e.preventDefault();
        var delta = e.deltaY > 0 ? 14 : -14;
        STATE.viewCount = Math.max(28, Math.min(240, STATE.viewCount + delta));
        drawChart();
      }, {passive: false});
      window.addEventListener("resize", drawChart);
    })();

    function openConfigModal() { document.getElementById("cfg-modal").classList.add("open"); refreshCfgStatus(); }
    function closeConfigModal() { document.getElementById("cfg-modal").classList.remove("open"); }

    async function saveSchwabCreds() {
      var msg = document.getElementById("cfg-msg");
      var r = await fetch("/api/schwab/save-credentials", {
        method: "POST", headers: {"Content-Type":"application/json", "X-Clobr-CSRF": CLOBR_CSRF},
        body: JSON.stringify({
          app_key: document.getElementById("cfg-key").value,
          app_secret: document.getElementById("cfg-sec").value,
          callback_url: document.getElementById("cfg-cb").value
        })
      });
      var d = await r.json();
      msg.textContent = d.ok ? "Saved App Key & Secret locally (0600). Click Open Schwab Login Tab next." : ("Error: " + d.error);
      document.getElementById("cfg-key").value = "";
      document.getElementById("cfg-sec").value = "";
      await refreshCfgStatus();
    }

    async function openSchwabAuth() {
      await refreshCfgStatus();
      if (STATE.cfg && STATE.cfg.authorize_url) {
        window.open(STATE.cfg.authorize_url, "_blank", "noopener");
      } else {
        document.getElementById("cfg-msg").textContent = "Save your Schwab App Key & Secret in Step 1 first.";
      }
    }

    async function exchangeSchwabCode() {
      var msg = document.getElementById("cfg-msg");
      msg.textContent = "Exchanging authorization code with Schwab OAuth2...";
      var r = await fetch("/api/schwab/exchange-code", {
        method: "POST", headers: {"Content-Type":"application/json", "X-Clobr-CSRF": CLOBR_CSRF},
        body: JSON.stringify({callback_url_or_code: document.getElementById("cfg-code").value})
      });
      var d = await r.json();
      msg.textContent = d.ok ? "Connected! Live Schwab Market Data feed activated." : ("OAuth Error: " + d.error);
      document.getElementById("cfg-code").value = "";
      await refreshCfgStatus();
      await loadChart();
    }

    async function toggleFeedMode() {
      var nextLive = !(STATE.cfg && STATE.cfg.prefer_live);
      await fetch("/api/schwab/mode", {
        method: "POST", headers: {"Content-Type":"application/json", "X-Clobr-CSRF": CLOBR_CSRF},
        body: JSON.stringify({prefer_live: nextLive})
      });
      await refreshCfgStatus();
      await loadChart();
    }

    async function wipeSchwab() {
      await fetch("/api/schwab/wipe", {method: "POST", headers: {"X-Clobr-CSRF": CLOBR_CSRF}});
      document.getElementById("cfg-msg").textContent = "Local Schwab credentials wiped. Reverted to Offline Demo Feed.";
      await refreshCfgStatus();
      await loadChart();
    }

    refreshCfgStatus().then(loadChart);
  </script>
</body>
</html>
"""

CHARTS_HTML = _CHARTS_TEMPLATE.replace("__DEFAULT_CB__", DEFAULT_CALLBACK_URL)


def render_charts_html(csrf_token: str = "") -> str:
    return CHARTS_HTML.replace("__CLOBR_CSRF__", csrf_token)

