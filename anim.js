// anim.js — Counter-current / co-current tube-in-tube calculation animation
(function () {
  const CSS = `
    #heAnimModal { position:fixed; inset:0; background:rgba(15,23,42,.55);
      display:none; align-items:center; justify-content:center; z-index:9999;
      backdrop-filter:blur(2px); font-family:system-ui,sans-serif; }
    #heAnimCard { background:#fff; border-radius:12px; width:540px; max-width:92vw;
      padding:20px 24px; box-shadow:0 20px 45px rgba(0,0,0,.28); border:1px solid #cbd5e1; }
    .he-anim-hdr { display:flex; justify-content:space-between; align-items:center;
      margin-bottom:10px; font-weight:600; color:#1e293b; font-size:15px; }
    .he-anim-sub { display:flex; justify-content:space-between; font-size:12px;
      color:#64748b; margin-top:8px; }
    @keyframes flowRight { to { stroke-dashoffset: -36; } }
    @keyframes flowLeft  { to { stroke-dashoffset:  36; } }
    @keyframes pulseGrad { 0%,100% { opacity:.88; } 50% { opacity:1; } }
    .flow-r { stroke-dasharray:10 8; animation:flowRight .65s linear infinite; }
    .flow-l { stroke-dasharray:10 8; animation:flowLeft  .65s linear infinite; }
    .grad-pulse { animation:pulseGrad 1.2s ease-in-out infinite; }
  `;

  function buildHTML(isCoCurrent) {
    const cClass = isCoCurrent ? 'flow-r' : 'flow-l';
    const cGrad  = isCoCurrent ? 'url(#coldCo)' : 'url(#coldCounter)';
    const cLabel = isCoCurrent ? 'Cold → (Co-current)' : '← Cold (Counter-current)';
    return `<div id="heAnimCard">
      <div class="he-anim-hdr">
        <span id="heAnimTitle">Sizing — Screening 178 units...</span>
        <span id="heAnimPct">0%</span>
      </div>
      <svg viewBox="0 0 500 130" width="100%" height="130">
        <defs>
          <linearGradient id="hotGrad" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stop-color="#991b1b"/><stop offset="55%" stop-color="#ef4444"/>
            <stop offset="100%" stop-color="#fecaca"/>
          </linearGradient>
          <linearGradient id="coldCounter" x1="100%" y1="0%" x2="0%" y2="0%">
            <stop offset="0%" stop-color="#1e3a8a"/><stop offset="55%" stop-color="#3b82f6"/>
            <stop offset="100%" stop-color="#bae6fd"/>
          </linearGradient>
          <linearGradient id="coldCo" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stop-color="#1e3a8a"/><stop offset="55%" stop-color="#3b82f6"/>
            <stop offset="100%" stop-color="#bae6fd"/>
          </linearGradient>
        </defs>`;
  }
  function buildSVGInner(isCoCurrent) {
    const cClass = isCoCurrent ? 'flow-r' : 'flow-l';
    const cGrad  = isCoCurrent ? 'url(#coldCo)' : 'url(#coldCounter)';
    const cLabel = isCoCurrent ? 'Cold → (Co-current)' : '← Cold (Counter-current)';
    return buildHTML(isCoCurrent) + `
        <rect x="20" y="20" width="460" height="86" rx="14" fill="url(#hotGrad)" class="grad-pulse" stroke="#7f1d1d" stroke-width="2"/>
        <line x1="35" y1="33" x2="465" y2="33" stroke="#fff" stroke-width="2.5" stroke-opacity=".75" class="flow-r"/>
        <line x1="35" y1="93" x2="465" y2="93" stroke="#fff" stroke-width="2.5" stroke-opacity=".75" class="flow-r"/>
        <rect x="10" y="46" width="480" height="34" rx="6" fill="${cGrad}" class="grad-pulse" stroke="#1e3a8a" stroke-width="2"/>
        <line x1="25" y1="63" x2="475" y2="63" stroke="#fff" stroke-width="3" stroke-opacity=".85" class="${cClass}"/>
        <text x="32" y="14" font-size="11" font-weight="600" fill="#991b1b">Hot Inlet →</text>
        <text x="405" y="14" font-size="11" font-weight="600" fill="#b91c1c">→ Hot Outlet</text>
        <text x="190" y="122" font-size="11" font-weight="600" fill="#1e40af">${cLabel}</text>
      </svg>
      <div class="he-anim-sub">
        <span id="heAnimStep">1/3 CoolProp fluid properties...</span>
        <span id="heAnimTime">Elapsed: 0.00 s</span>
      </div></div>`;
  }

  let timer = null, startTs = 0;
  window.HEAnim = {
    start(isCoCurrent = false) {
      if (!document.getElementById('heAnimStyle')) {
        const s = document.createElement('style'); s.id = 'heAnimStyle';
        s.textContent = CSS; document.head.appendChild(s);
      }
      let m = document.getElementById('heAnimModal');
      if (!m) { m = document.createElement('div'); m.id = 'heAnimModal'; document.body.appendChild(m); }
      m.innerHTML = buildSVGInner(isCoCurrent);
      m.style.display = 'flex';
      startTs = performance.now();
      const steps = ['1/3 Fluid properties (CoolProp)...', '2/3 Dytnerskiy / Bell-Delaware Re loop...', '3/3 Pressure drop & Δt_allow check...'];
      clearInterval(timer);
      timer = setInterval(() => {
        const dt = (performance.now() - startTs) / 1000;
        const pct = Math.min(96, Math.round((1 - Math.exp(-dt * 2.4)) * 100));
        document.getElementById('heAnimPct').textContent = pct + '%';
        document.getElementById('heAnimTime').textContent = `Elapsed: ${dt.toFixed(2)} s`;
        document.getElementById('heAnimStep').textContent = steps[Math.min(2, Math.floor(pct / 34))];
      }, 60);
    },
    async stop() {
      const elapsed = performance.now() - startTs;
      if (elapsed < 950) await new Promise(r => setTimeout(r, 950 - elapsed));
      clearInterval(timer);
      const pctEl = document.getElementById('heAnimPct');
      if (pctEl) pctEl.textContent = '100%';
      setTimeout(() => { const m = document.getElementById('heAnimModal'); if (m) m.style.display = 'none'; }, 180);
    }
  };
  // Auto-intercept POST /calc so any UI button triggers the tube-in-tube animation
  const _origFetch = window.fetch.bind(window);
  window.fetch = async function (input, init) {
    const url = typeof input === 'string' ? input : (input?.url || '');
    if (url.includes('/calc')) {
      let isCo = false;
      try {
        const body = init?.body ? JSON.parse(init.body) : {};
        isCo = (body.flow === 'co' || body.flow_type === 'cocurrent' || body.scheme === 'co');
      } catch (_) {}
      window.HEAnim.start(isCo);
      try {
        return await _origFetch(input, init);
      } finally {
        await window.HEAnim.stop();
      }
    }
    return _origFetch(input, init);
  };
})();
