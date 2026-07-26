/* ================================================================
   common.js — Shared utilities, auth, controls, toast
================================================================ */

// ── Auth ─────────────────────────────────────────────────────────
function checkAuth() {
  if (!localStorage.getItem('bms_auth')) {
    window.location.href = '/login';
    return false;
  }
  return true;
}

// ── Toast Notification System ────────────────────────────────────
let _toastWrap = null;

function _ensureToast() {
  if (_toastWrap) return;
  _toastWrap = document.createElement('div');
  _toastWrap.className = 'toast-container';
  document.body.appendChild(_toastWrap);
}

function showToast(msg, type = 'info', ms = 3500) {
  _ensureToast();
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  el.textContent = msg;
  _toastWrap.appendChild(el);
  setTimeout(() => {
    el.style.opacity = '0';
    el.style.transform = 'translateX(16px)';
    setTimeout(() => el.remove(), 300);
  }, ms);
}

// ── Simulation Controls ──────────────────────────────────────────
async function startSim() {
  try {
    const r = await fetch('/api/simulation/start', { method: 'POST' });
    const d = await r.json();
    if (d.error) throw new Error(d.error);
    showToast('Autonomous 30s loop started ▶', 'success');
    _refreshStatus();
    syncGlobalSavings();
    if (typeof refreshDashboard === 'function') refreshDashboard();
  } catch(e) {
    showToast('Failed to start: ' + e.message, 'error');
  }
}

async function stopSim() {
  try {
    await fetch('/api/simulation/stop', { method: 'POST' });
    showToast('Simulation loop paused ⏹', 'info');
    _refreshStatus();
    syncGlobalSavings();
    if (typeof refreshDashboard === 'function') refreshDashboard();
  } catch(e) {
    showToast('Failed to stop', 'error');
  }
}

async function stepSim() {
  const btn = document.getElementById('btn-step');
  if (btn) { btn.disabled = true; btn.textContent = '⏳ Executing'; }
  try {
    const r = await fetch('/api/simulation/step', { method: 'POST' });
    const d = await r.json();
    if (d.error) throw new Error(d.error);
    showToast(`Ran Cycle #${d.cycle_count || 1} ✓`, 'success');
    _refreshStatus();
    syncGlobalSavings();
    if (typeof refreshDashboard === 'function') refreshDashboard();
    if (typeof window.onCycleComplete === 'function') window.onCycleComplete(d);
  } catch(e) {
    showToast('Step error: ' + e.message, 'error');
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = '⏭ STEP'; }
  }
}

// ── Status Refresh ───────────────────────────────────────────────
async function _refreshStatus() {
  try {
    const r = await fetch('/api/health');
    const d = await r.json();

    const dot  = document.getElementById('sys-dot');
    const text = document.getElementById('sys-text');
    const cyc  = document.getElementById('cycle-display');

    if (dot)  { dot.className  = `s-dot ${d.running ? 'running' : 'stopped'}`; }
    if (text) { text.textContent = d.running ? 'Running' : 'Ready'; }
    if (cyc)  { cyc.textContent  = `Cycle ${d.cycle_count || 0}`; }

    // Fault badge
    const fBadge = document.getElementById('fault-badge');
    if (fBadge) {
      const fc = d.active_faults || 0;
      fBadge.textContent = fc;
      fBadge.classList.toggle('show', fc > 0);
    }
  } catch (_) {}
}

// ── Active Nav Highlight ─────────────────────────────────────────
function _setActiveNav() {
  const path = window.location.pathname;
  document.querySelectorAll('.nav-item[href]').forEach(el => {
    el.classList.remove('active');
    const href = el.getAttribute('href');
    if (!href) return;
    if (path === href || (href !== '/' && path.startsWith(href))) {
      el.classList.add('active');
    }
  });
}

// ── Format Helpers ───────────────────────────────────────────────
const fmt = (v, d = 1) => { const n = parseFloat(v); return isNaN(n) ? '—' : n.toFixed(d); };
const fmtKw  = v => `${fmt(v)} kW`;
const fmtC   = v => `${fmt(v)}°C`;
const fmtPct = v => `${fmt(v, 0)}%`;
const fmtUsd = v => `$${parseFloat(v).toFixed(2)}`;
const esc    = t => String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');

// Time ago helper
function timeAgo(iso) {
  const s = Math.floor((Date.now() - new Date(iso)) / 1000);
  if (s < 60) return `${s}s ago`;
  if (s < 3600) return `${Math.floor(s/60)}m ago`;
  return `${Math.floor(s/3600)}h ago`;
}

// ── Sidebar Toggle ───────────────────────────────────────────────
function initSidebarToggle() {
  const topbar = document.querySelector('.topbar-left');
  if (topbar && !document.getElementById('menu-toggle-btn')) {
    const toggleBtn = document.createElement('button');
    toggleBtn.id = 'menu-toggle-btn';
    toggleBtn.className = 'menu-toggle-btn';
    toggleBtn.innerHTML = '☰';
    toggleBtn.title = 'Toggle Navigation Menu';
    toggleBtn.onclick = (e) => {
      e.stopPropagation();
      document.body.classList.toggle('sidebar-open');
    };
    topbar.insertBefore(toggleBtn, topbar.firstChild);
  }

  const main = document.querySelector('.main-area');
  if (main) {
    main.addEventListener('click', () => {
      if (document.body.classList.contains('sidebar-open')) {
        document.body.classList.remove('sidebar-open');
      }
    });
  }
}

// ── Global Real-Time Energy & Cost Savings Synchronizer ────────────────
async function syncGlobalSavings() {
  try {
    const r = await fetch('/api/counterfactual');
    if (!r.ok) return;
    const d = await r.json();

    const historyKwh = (d.history && d.history.length) ? d.history.reduce((sum, h) => sum + Math.max(0, Number(h.kwh_saved || 0)), 0) : 0;
    const kwh = Math.max(
      Number(d.cumulative_kwh_saved || 0),
      Number(d.running_totals?.kwh_saved || 0),
      Number(d.saved_kw || 0),
      historyKwh
    );
    const cost = Math.max(
      Number(d.cumulative_cost_saved || 0),
      Number(d.running_totals?.cost_saved_usd || 0),
      kwh * 0.12
    );

    // Overview Page elements (#dash-saved)
    const dashSaved = document.getElementById('dash-saved');
    if (dashSaved) {
      dashSaved.textContent = `${kwh.toFixed(1)} kWh`;
      const trendEl = dashSaved.nextElementSibling;
      if (trendEl) {
        trendEl.textContent = cost > 0 ? `$${cost.toFixed(2)} cost saved vs baseline` : 'vs baseline simulation';
      }
    }

    // Energy Monitor Page elements (#stat-kwh, #kwh-saved-big)
    const statKwh = document.getElementById('stat-kwh');
    if (statKwh) statKwh.textContent = kwh.toFixed(2);
    const statCost = document.getElementById('stat-cost');
    if (statCost) statCost.textContent = '$' + cost.toFixed(2);

    const kwhBig = document.getElementById('kwh-saved-big');
    if (kwhBig) kwhBig.textContent = `${kwh.toFixed(2)} kWh`;
    const costBig = document.getElementById('cost-saved-big');
    if (costBig) costBig.textContent = '$' + cost.toFixed(2);
  } catch(e) { console.warn('Global savings sync error:', e); }
}

// ── On DOM Ready ─────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  _ensureToast();
  _setActiveNav();
  initSidebarToggle();
  _refreshStatus();
  setInterval(_refreshStatus, 8000);
  
  // Start savings sync immediately and poll every 1 second
  syncGlobalSavings();
  setInterval(syncGlobalSavings, 1000);
});

