/* ═══════════════════════════════════════════════════════════════════════
   AI Smart Building — Main Dashboard JavaScript
   Handles: SocketIO, Charts, Zone Updates, Cycle Processing
   ═══════════════════════════════════════════════════════════════════════ */

'use strict';

// ── State ─────────────────────────────────────────────────────────────────
const APP = {
  socket: null,
  charts: {},
  energyHistory: { labels: [], baseline: [], optimized: [] },
  pmvHistory:    { labels: [], zones: {} },
  kalmanHistory: { labels: [], predicted: [], actual: [], errors: [] },
  kalmanCorrectionCount: 0,
  cycleCount: 0,
  isRunning: false,
  ZONE_NAMES: ['PERIMETER_ZN_1','PERIMETER_ZN_2','PERIMETER_ZN_3','PERIMETER_ZN_4','CORE_ZN'],
  ZONE_LABELS: {'PERIMETER_ZN_1':'Perimeter N','PERIMETER_ZN_2':'Perimeter E','PERIMETER_ZN_3':'Perimeter S','PERIMETER_ZN_4':'Perimeter W','CORE_ZN':'Core Zone'},
  AGENT_COLORS: {agent1:'#3b82f6',agent2:'#10b981',agent3:'#f97316',agent4:'#ef4444',agent5:'#8b5cf6'},
  AGENT_NAMES:  {agent1:'PERCEPTION',agent2:'COMFORT',agent3:'CARBON',agent4:'ARBITER',agent5:'EXECUTION'},
};

// ── Initialize ─────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  initSocket();
  initCharts();
  fetchSnapshot();
});

// ── Socket.IO ──────────────────────────────────────────────────────────────
function initSocket() {
  APP.socket = io({ transports: ['websocket', 'polling'], reconnectionDelay: 1000 });

  APP.socket.on('connect', () => {
    setStatus('Connected', 'green');
    showToast('🟢 Connected to Building BMS', 'success');
  });

  APP.socket.on('disconnect', () => {
    setStatus('Disconnected', 'red');
    showToast('🔴 Connection lost — reconnecting...', 'error');
  });

  APP.socket.on('initial_snapshot', (data) => {
    applySnapshot(data);
  });

  APP.socket.on('cycle_complete', (data) => {
    processCycleResult(data);
  });

  APP.socket.on('agent_thought', (thought) => {
    appendThought(thought);
  });

  APP.socket.on('fault_injected', (fault) => {
    showToast(`⚡ FAULT INJECTED: ${fault.fault_type} in ${fault.zone_id}`, 'warning');
    updateActiveFaults();
    markZoneFaulty(fault.zone_id, true);
  });

  APP.socket.on('error', (data) => {
    showToast(`❌ Error: ${data.message}`, 'error');
  });
}

// ── Fetch initial data ─────────────────────────────────────────────────────
async function fetchSnapshot() {
  try {
    const res = await fetch('/api/snapshot');
    const data = await res.json();
    if (data && !data.error) {
      applySnapshot(data);
    }
  } catch(e) {
    console.warn('Snapshot fetch failed:', e);
  }

  // Also check health
  try {
    const res = await fetch('/api/health');
    const data = await res.json();
    if (data.status === 'healthy') {
      document.getElementById('llm-provider').textContent = `LLM: ${data.llm_provider?.provider || '—'}`;
      document.getElementById('sim-mode').textContent = `Mode: ${data.simulation_mode || '—'}`;
      APP.isRunning = data.running;
      setStatus(data.running ? 'Running' : 'Ready', data.running ? 'green' : 'blue');
    }
  } catch(e) { console.warn('Health check failed:', e); }
}

function applySnapshot(data) {
  if (data.current_state) updateZoneDisplay(data.current_state);
  if (data.savings)       updateSavingsDisplay(data.savings);
  if (data.kalman_confidence !== undefined) updateKalmanDisplay({ model_confidence: data.kalman_confidence });
  if (data.cycle_count !== undefined) {
    APP.cycleCount = data.cycle_count;
    document.getElementById('cycle-counter').textContent = `Cycle ${APP.cycleCount}`;
  }
  if (data.active_faults?.length > 0) {
    data.active_faults.forEach(f => markZoneFaulty(f.zone_id, true));
  }
  if (data.recent_thoughts) {
    data.recent_thoughts.forEach(t => appendThought(t));
  }
}

// ── Cycle Processing ───────────────────────────────────────────────────────
function processCycleResult(data) {
  APP.cycleCount = data.cycle_count || APP.cycleCount + 1;
  document.getElementById('cycle-counter').textContent = `Cycle ${APP.cycleCount}`;

  // Update zone display
  if (data.state) updateZoneDisplay(data.state);

  // Update savings
  if (data.savings) updateSavingsDisplay(data.savings);

  // Update Kalman
  if (data.kalman_confidence !== undefined) {
    updateKalmanDisplay({ model_confidence: data.kalman_confidence });
  }

  // Update energy chart
  const hour = data.state?.simulation_hour ?? APP.cycleCount;
  if (data.savings) {
    addEnergyChartPoint(hour, data.savings.baseline_kw, data.savings.optimized_kw);
  }

  // Process agent results
  if (data.agents) {
    data.agents.forEach(a => appendThought(a));
  }

  // Handle fault / maintenance ticket
  if (data.maintenance_ticket) {
    appendTicket(data.maintenance_ticket);
    showToast(`🚨 FAULT DETECTED! Ticket ${data.maintenance_ticket.ticket_id} created`, 'warning');
  }

  if (data.fault_active) {
    showToast(`⚠️ Active fault detected — Agent 4 is remediating`, 'warning');
  }

  // Flash cycle indicator
  flashCycleIndicator();
}

// ── Zone Display ───────────────────────────────────────────────────────────
function updateZoneDisplay(state) {
  if (!state || !state.zones) return;

  // Update outdoor temp badge
  const outdoor = state.outdoor?.temp_c;
  if (outdoor !== undefined) {
    document.getElementById('outdoor-temp-badge').textContent = `Outdoor: ${outdoor.toFixed(1)}°C`;
  }

  // Update each zone cell
  for (const [zoneId, zoneData] of Object.entries(state.zones)) {
    const cell = document.getElementById(`zone-${zoneId}`);
    if (!cell) continue;

    const temp = zoneData.temp_c ?? 0;
    const pmv  = zoneData.pmv  ?? 0;
    const sp   = zoneData.setpoint_cooling ?? 24;

    cell.querySelector('.zone-temp').textContent = `${temp.toFixed(1)}°C`;
    cell.querySelector('.zone-sp').textContent   = `SP: ${sp.toFixed(1)}°C`;
    cell.querySelector('.zone-pmv').textContent  = getPMVEmoji(pmv);

    // Color class
    cell.classList.remove('zone-cold','zone-ok','zone-warm','zone-hot','zone-fault');
    if      (pmv < -0.5)           cell.classList.add('zone-cold');
    else if (pmv <= 0.5)           cell.classList.add('zone-ok');
    else if (pmv <= 1.0)           cell.classList.add('zone-warm');
    else                           cell.classList.add('zone-hot');

    // Style temp text color
    const tempEl = cell.querySelector('.zone-temp');
    if (temp > 26)      tempEl.style.color = '#ef4444';
    else if (temp < 20) tempEl.style.color = '#3b82f6';
    else                tempEl.style.color = '#10b981';
  }
}

function getPMVEmoji(pmv) {
  if (pmv < -0.5)       return '❄️';
  else if (pmv <= 0.5)  return '✅';
  else if (pmv <= 1.0)  return '⚠️';
  else                  return '🔥';
}

function markZoneFaulty(zoneId, faulty) {
  const cell = document.getElementById(`zone-${zoneId}`);
  if (!cell) return;
  if (faulty) {
    cell.classList.remove('zone-ok','zone-warm','zone-cold','zone-hot');
    cell.classList.add('zone-fault');
  } else {
    cell.classList.remove('zone-fault');
  }
}

// ── Savings Display ────────────────────────────────────────────────────────
function updateSavingsDisplay(savings) {
  if (!savings) return;

  animateNumber('baseline-kw',  savings.baseline_kw?.toFixed(1)  ?? '—');
  animateNumber('optimized-kw', savings.optimized_kw?.toFixed(1) ?? '—');
  animateNumber('power-saved-kw', savings.power_reduction_kw?.toFixed(1) ?? (savings.baseline_kw - savings.optimized_kw)?.toFixed(1) ?? '0.0');

  document.getElementById('kwh-saved').textContent  = (savings.kwh_saved ?? 0).toFixed(2);
  document.getElementById('cost-saved').textContent = `$${(savings.cost_saved_usd ?? 0).toFixed(2)}`;
  document.getElementById('co2-avoided').textContent = formatCO2(savings.co2_avoided_grams ?? savings.co2_avoided_kg * 1000 ?? 0);
  document.getElementById('savings-pct').textContent  = `${(savings.kwh_saved_pct ?? 0).toFixed(1)}%`;
  document.getElementById('annual-projection').textContent = `$${Math.round(savings.projected_annual_usd ?? 0).toLocaleString()}`;
}

function formatCO2(grams) {
  if (grams >= 1000) return `${(grams/1000).toFixed(2)} kg`;
  return `${Math.round(grams)} g`;
}

function animateNumber(elementId, newValue) {
  const el = document.getElementById(elementId);
  if (!el || newValue === '—') { if (el) el.textContent = newValue; return; }
  el.classList.add('updating');
  el.textContent = newValue;
  setTimeout(() => el.classList.remove('updating'), 300);
}

// ── Agent Thought Stream ───────────────────────────────────────────────────
function appendThought(agentResult) {
  const stream = document.getElementById('thought-stream');

  // Remove placeholder if present
  const placeholder = stream.querySelector('.thought-placeholder');
  if (placeholder) placeholder.remove();

  const agentKey = agentResult.agent?.split('_')[0] ?? 'agent1';
  const agentName = APP.AGENT_NAMES[agentKey] ?? agentResult.agent ?? 'AGENT';
  const color = APP.AGENT_COLORS[agentKey] ?? '#94a3b8';

  const card = document.createElement('div');
  card.className = `thought-card ${agentKey}`;

  const reasoning = agentResult.reasoning ?? 'Processing...';
  const decision  = agentResult.output ? JSON.stringify(agentResult.output).substring(0, 200) + '...' : '';
  const timeStr   = new Date().toLocaleTimeString();

  card.innerHTML = `
    <div class="thought-header">
      <span class="thought-agent-badge ${agentKey}" style="background:${color}22;color:${color};border:1px solid ${color}">
        ${agentName}
      </span>
      <span class="thought-cycle">${agentResult.cycle_id ?? ''}</span>
      <span class="thought-time">${timeStr}</span>
    </div>
    <div class="thought-reasoning">${escapeHtml(reasoning.substring(0, 300))}</div>
    ${decision ? `<div class="thought-decision">${escapeHtml(decision)}</div>` : ''}
  `;

  stream.insertBefore(card, stream.firstChild);

  // Keep max 30 cards
  const cards = stream.querySelectorAll('.thought-card');
  if (cards.length > 30) cards[cards.length - 1].remove();
}

// ── Charts ─────────────────────────────────────────────────────────────────
function initCharts() {
  Chart.defaults.color = '#94a3b8';
  Chart.defaults.borderColor = 'rgba(99,130,201,0.1)';

  // Energy comparison chart
  const energyCtx = document.getElementById('chart-energy');
  if (energyCtx) {
    APP.charts.energy = new Chart(energyCtx, {
      type: 'line',
      data: {
        labels: [],
        datasets: [
          { label: 'Baseline (kW)', data: [], borderColor: '#ef4444', backgroundColor: 'rgba(239,68,68,0.1)', borderWidth: 2, tension: 0.4, fill: true, pointRadius: 2 },
          { label: 'AI Optimized (kW)', data: [], borderColor: '#10b981', backgroundColor: 'rgba(16,185,129,0.1)', borderWidth: 2, tension: 0.4, fill: true, pointRadius: 2 }
        ]
      },
      options: {
        responsive: true, maintainAspectRatio: false, animation: { duration: 500 },
        plugins: { legend: { position: 'bottom', labels: { boxWidth: 12, font: { size: 10 } } } },
        scales: {
          x: { grid: { color: 'rgba(99,130,201,0.08)' }, ticks: { font: { size: 9 } } },
          y: { grid: { color: 'rgba(99,130,201,0.08)' }, ticks: { font: { size: 9 } } }
        }
      }
    });
  }

  // PMV radar chart
  const pmvCtx = document.getElementById('chart-pmv');
  if (pmvCtx) {
    APP.charts.pmv = new Chart(pmvCtx, {
      type: 'bar',
      data: {
        labels: ['Peri N','Peri E','Peri S','Peri W','Core'],
        datasets: [{
          label: 'PMV Score',
          data: [0, 0, 0, 0, 0],
          backgroundColor: ['rgba(59,130,246,0.6)','rgba(16,185,129,0.6)','rgba(249,115,22,0.6)','rgba(139,92,246,0.6)','rgba(6,182,212,0.6)'],
          borderRadius: 4
        }]
      },
      options: {
        responsive: true, maintainAspectRatio: false, animation: { duration: 400 },
        plugins: { legend: { display: false } },
        scales: {
          y: { min: -2, max: 2, grid: { color: 'rgba(99,130,201,0.08)' }, ticks: { font: { size: 9 } } },
          x: { grid: { display: false }, ticks: { font: { size: 9 } } }
        }
      }
    });
  }

  // Kalman prediction error chart
  const kalmanCtx = document.getElementById('chart-kalman');
  if (kalmanCtx) {
    APP.charts.kalman = new Chart(kalmanCtx, {
      type: 'line',
      data: {
        labels: [],
        datasets: [
          { label: 'Predicted (°C)', data: [], borderColor: '#3b82f6', borderWidth: 2, tension: 0.4, pointRadius: 3, borderDash: [5,3] },
          { label: 'Actual (°C)',    data: [], borderColor: '#10b981', borderWidth: 2, tension: 0.4, pointRadius: 3 },
          { label: 'Error Norm',     data: [], borderColor: '#f59e0b', borderWidth: 1, tension: 0.4, pointRadius: 2, yAxisID: 'y2' }
        ]
      },
      options: {
        responsive: true, maintainAspectRatio: false, animation: { duration: 500 },
        plugins: { legend: { position: 'bottom', labels: { boxWidth: 12, font: { size: 10 } } } },
        scales: {
          x:  { grid: { color: 'rgba(99,130,201,0.08)' }, ticks: { font: { size: 9 } } },
          y:  { grid: { color: 'rgba(99,130,201,0.08)' }, ticks: { font: { size: 9 } } },
          y2: { position: 'right', grid: { display: false }, ticks: { font: { size: 9 } } }
        }
      }
    });
  }
}

function addEnergyChartPoint(label, baselineKw, optimizedKw) {
  const chart = APP.charts.energy;
  if (!chart) return;
  const labelStr = `H${label}`;
  chart.data.labels.push(labelStr);
  chart.data.datasets[0].data.push(baselineKw);
  chart.data.datasets[1].data.push(optimizedKw);
  // Keep last 24 points
  if (chart.data.labels.length > 24) {
    chart.data.labels.shift();
    chart.data.datasets.forEach(ds => ds.data.shift());
  }
  chart.update('none');
}

function updatePMVChart(zones) {
  const chart = APP.charts.pmv;
  if (!chart || !zones) return;
  const zoneKeys = ['PERIMETER_ZN_1','PERIMETER_ZN_2','PERIMETER_ZN_3','PERIMETER_ZN_4','CORE_ZN'];
  chart.data.datasets[0].data = zoneKeys.map(k => zones[k]?.pmv ?? 0);
  chart.update('none');
}

function updateKalmanDisplay(data) {
  const conf = data.model_confidence ?? 85;
  document.getElementById('kalman-confidence').textContent = `${conf.toFixed(0)}%`;
  document.getElementById('confidence-fill').style.width = `${conf}%`;

  if (data.innovation_norm !== undefined) {
    document.getElementById('kalman-error').textContent = `${data.innovation_norm.toFixed(2)}°C`;
  }
}

function addKalmanChartPoint(label, predicted, actual, error) {
  const chart = APP.charts.kalman;
  if (!chart) return;
  chart.data.labels.push(label);
  chart.data.datasets[0].data.push(predicted);
  chart.data.datasets[1].data.push(actual);
  chart.data.datasets[2].data.push(error);
  if (chart.data.labels.length > 20) {
    chart.data.labels.shift();
    chart.data.datasets.forEach(ds => ds.data.shift());
  }
  chart.update('none');

  // Log correction
  if (error > 0.5) {
    APP.kalmanCorrectionCount++;
    document.getElementById('kalman-corrections').textContent = APP.kalmanCorrectionCount;
    appendKalmanLog(`⚡ Correction applied: Error=${error.toFixed(2)}°C → adjusting predictions`);
  }
}

function appendKalmanLog(msg) {
  const log = document.getElementById('kalman-log');
  if (!log) return;
  const entry = document.createElement('div');
  entry.className = 'kalman-entry';
  entry.textContent = `[${new Date().toLocaleTimeString()}] ${msg}`;
  log.insertBefore(entry, log.firstChild);
  const entries = log.querySelectorAll('.kalman-entry');
  if (entries.length > 10) entries[entries.length - 1].remove();
}

// ── Simulation Controls ────────────────────────────────────────────────────
async function startSimulation() {
  try {
    const res = await fetch('/api/simulation/start', { method: 'POST' });
    const data = await res.json();
    if (data.status === 'started') {
      APP.isRunning = true;
      setStatus('Running', 'green');
      showToast('🚀 Autonomous loop started', 'success');
    }
  } catch(e) { showToast(`❌ Start failed: ${e.message}`, 'error'); }
}

async function stopSimulation() {
  try {
    const res = await fetch('/api/simulation/stop', { method: 'POST' });
    APP.isRunning = false;
    setStatus('Stopped', 'red');
    showToast('⏹ Simulation stopped', 'info');
  } catch(e) { showToast(`❌ Stop failed: ${e.message}`, 'error'); }
}

async function stepOnce() {
  try {
    document.getElementById('btn-step').disabled = true;
    document.getElementById('btn-step').textContent = '⏳ Running...';
    const res = await fetch('/api/simulation/step', { method: 'POST' });
    const data = await res.json();
    if (data.error) throw new Error(data.error);
    showToast(`✅ Cycle ${data.cycle_count} complete`, 'success');
  } catch(e) {
    showToast(`❌ Step failed: ${e.message}`, 'error');
  } finally {
    document.getElementById('btn-step').disabled = false;
    document.getElementById('btn-step').textContent = '⏭ STEP';
  }
}

async function refreshThermal() {
  try {
    const res = await fetch('/api/telemetry/thermal-image');
    const data = await res.json();
    if (data.status === 'ok') {
      showToast('🌡️ Thermal map refreshed', 'info');
    }
  } catch(e) { console.warn('Thermal refresh failed:', e); }
}

// ── Fault Injection ────────────────────────────────────────────────────────
async function injectFault() {
  const faultType = document.getElementById('fault-type').value;
  const zoneId    = document.getElementById('fault-zone').value;
  const severity  = parseFloat(document.getElementById('fault-severity').value);

  const btn = document.getElementById('btn-inject-fault');
  btn.disabled = true; btn.textContent = '⏳ Injecting...';

  try {
    const res = await fetch('/api/fault/inject', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ fault_type: faultType, zone_id: zoneId, severity })
    });
    const data = await res.json();
    if (data.error) throw new Error(data.error);

    updateActiveFaults();
    markZoneFaulty(zoneId, true);
    showToast(`⚡ FAULT INJECTED: ${faultType} (sev=${severity}) in ${zoneId}`, 'warning');
  } catch(e) {
    showToast(`❌ Fault injection failed: ${e.message}`, 'error');
  } finally {
    btn.disabled = false; btn.textContent = '⚡ INJECT FAULT';
  }
}

async function clearAllFaults() {
  try {
    await fetch('/api/fault/clear-all', { method: 'POST' });
    updateActiveFaults();
    APP.ZONE_NAMES.forEach(z => markZoneFaulty(z, false));
    showToast('✅ All faults cleared', 'success');
  } catch(e) { showToast('❌ Failed to clear faults', 'error'); }
}

async function updateActiveFaults() {
  try {
    const res = await fetch('/api/fault/active');
    const data = await res.json();
    const container = document.getElementById('active-faults-list');

    if (!data.active_faults || data.active_faults.length === 0) {
      container.innerHTML = '<div class="no-faults">No active faults ✅</div>';
      return;
    }

    container.innerHTML = data.active_faults.map(f => `
      <div class="fault-tag">
        <span class="fault-tag-type">${f.fault_type.replace('_',' ').toUpperCase()}</span>
        <span class="fault-tag-zone">${APP.ZONE_LABELS[f.zone_id] ?? f.zone_id}</span>
        <span class="fault-tag-sev">sev=${f.severity}</span>
        <button class="fault-tag-clear" onclick="clearFault('${f.fault_id}')">✕</button>
      </div>
    `).join('');
  } catch(e) { console.warn('Failed to update faults:', e); }
}

async function clearFault(faultId) {
  try {
    await fetch(`/api/fault/clear/${faultId}`, { method: 'POST' });
    updateActiveFaults();
    showToast('✅ Fault cleared', 'success');
  } catch(e) {}
}

function appendTicket(ticket) {
  const list = document.getElementById('tickets-list');
  const noTickets = list.querySelector('.no-tickets');
  if (noTickets) noTickets.remove();

  const card = document.createElement('div');
  card.className = `ticket-card ${ticket.priority}`;
  card.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:space-between">
      <div class="ticket-id">${ticket.ticket_id}</div>
      <div class="ticket-prior ${ticket.priority}">${ticket.priority}</div>
    </div>
    <div class="ticket-type">${ticket.fault_type ?? 'Unknown Fault'}</div>
    <div class="ticket-zone">📍 ${APP.ZONE_LABELS[ticket.affected_zone] ?? ticket.affected_zone}</div>
  `;
  list.insertBefore(card, list.firstChild);
}

// ── UI Helpers ─────────────────────────────────────────────────────────────
function setStatus(text, color) {
  const pill = document.getElementById('system-status');
  const dot  = pill.querySelector('.pulse-dot');
  const span = document.getElementById('status-text');

  span.textContent = text;
  dot.style.background = color === 'green' ? '#10b981' : color === 'red' ? '#ef4444' : '#3b82f6';

  if (color === 'green') {
    pill.style.borderColor = 'rgba(16,185,129,0.4)';
    pill.style.background  = 'rgba(16,185,129,0.1)';
    pill.style.color       = '#10b981';
  } else if (color === 'red') {
    pill.style.borderColor = 'rgba(239,68,68,0.4)';
    pill.style.background  = 'rgba(239,68,68,0.1)';
    pill.style.color       = '#ef4444';
  } else {
    pill.style.borderColor = 'rgba(59,130,246,0.4)';
    pill.style.background  = 'rgba(59,130,246,0.1)';
    pill.style.color       = '#3b82f6';
  }
}

const toastContainer = (() => {
  const c = document.createElement('div');
  c.className = 'toast-container';
  document.body.appendChild(c);
  return c;
})();

function showToast(message, type = 'info') {
  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.textContent = message;
  toastContainer.appendChild(toast);
  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateX(20px)';
    toast.style.transition = 'all 0.3s ease';
    setTimeout(() => toast.remove(), 300);
  }, 4000);
}

function flashCycleIndicator() {
  const counter = document.getElementById('cycle-counter');
  counter.style.color = '#10b981';
  setTimeout(() => counter.style.color = '', 500);
}

function escapeHtml(text) {
  return String(text)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

// Export globals for other scripts
window.APP       = APP;
window.showToast = showToast;
window.appendThought = appendThought;
