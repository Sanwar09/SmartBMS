/* ================================================================
   aria.js — ARIA AI Assistant
   Floating chat widget with full project knowledge
================================================================ */

const ARIA_CONTEXT = `You are ARIA (Autonomous Resource Intelligence Assistant), the embedded AI assistant for the SmartBMS dashboard — an AI-Powered Autonomous Smart Building Management System.

== PROJECT OVERVIEW ==
This hackathon project is a 5-agent autonomous building management system that optimizes energy consumption and occupant comfort using EnergyPlus + Groq LLM via FastMCP.

== 5-AGENT PIPELINE ==
Agent 1 — PERCEPTION: Reads zone temperatures, detects anomalies, generates thermal heatmap.
Agent 2 — COMFORT: Computes ASHRAE 55 PMV/PPD comfort scores, recommends setpoints.
Agent 3 — CARBON: Analyzes grid carbon intensity and electricity tariffs, recommends pre-cooling or curtailment.
Agent 4 — ARBITER (Negotiator): Nash equilibrium game-theory negotiation between comfort vs carbon goals; applies hard safety bounds; detects faults.
Agent 5 — EXECUTION: Applies final setpoints to EnergyPlus simulation, generates voice announcement.

== BUILDING ZONES ==
5 HVAC zones: PERIMETER_ZN_1 (North), PERIMETER_ZN_2 (East), PERIMETER_ZN_3 (South), PERIMETER_ZN_4 (West), CORE_ZN.
Setpoint bounds: Cooling 18-28°C, Heating 16-24°C. PMV must stay -1.0 to +1.0.

== KEY FEATURES ==
1. Energy Counterfactual: Two simulations (Baseline vs AI-Optimized) running simultaneously, showing live kWh savings and cost deltas.
2. Thermal Floorplan: Live 5-zone heatmap updated each agent cycle, color-coded by temperature and comfort.
3. AI Agent Pipeline: Real-time thought stream showing each agent's reasoning and decisions.
4. Fault Injection: Demo hardware failures (chiller_failure, stuck_valve, sensor_drift, duct_leak, fan_degradation). AI detects, reroutes control, generates PDF maintenance ticket.
5. Audit Trail: SQLite database of every decision, queryable via natural language ("Why did you raise cooling at 2pm?").
6. Voice Control: Whisper STT + pyttsx3 TTS + browser Web Speech API.
7. Kalman Observer: Self-correcting observer that predicts next building state, measures real vs predicted, and corrects LLM prompts.

== NAVIGATION ==
- Overview/Dashboard: Summary of all features
- Energy Monitor (/pages/energy): Live counterfactual comparison
- Thermal Map (/pages/thermal): Zone heatmap and setpoints
- AI Agents (/pages/agents): Agent thought stream
- Fault Detection (/pages/fault): Fault injection and detection
- Audit Trail (/pages/audit): Decision log and NL queries
- Voice Control (/pages/voice): Voice commands
- Kalman Observer (/pages/kalman): State estimation

== COMMANDS YOU CAN EXECUTE ==
Include [CMD:start], [CMD:step], [CMD:stop], [CMD:fault:chiller_failure:PERIMETER_ZN_3:0.8], [CMD:clear_faults] in your response to execute actions.

Be helpful, concise, and enthusiastic about the project. Explain technical concepts clearly. Guide users to the right feature page.`;

class ARIA {
  constructor() {
    this.open = false;
    this.busy = false;
    this.history = [];
    this._build();
    this._welcome();
  }

  _build() {
    // Trigger button
    this.btnEl = document.createElement('button');
    this.btnEl.className = 'aria-btn';
    this.btnEl.innerHTML = '🤖<div class="aria-btn-dot"></div>';
    this.btnEl.title = 'Chat with ARIA';
    this.btnEl.onclick = () => this.toggle();
    document.body.appendChild(this.btnEl);

    // Panel
    this.panelEl = document.createElement('div');
    this.panelEl.className = 'aria-panel hidden';
    this.panelEl.innerHTML = `
      <div class="aria-hd">
        <div class="aria-av">🤖</div>
        <div>
          <div class="aria-n">ARIA</div>
          <div class="aria-st">● Online — Building Intelligence</div>
        </div>
        <button class="aria-stop-hd" id="aria-stop-hd" onclick="window._aria.stopSpeech()" title="Stop voice audio">🛑 Stop Voice</button>
        <button class="aria-x" onclick="window._aria.toggle()">✕</button>
      </div>
      <div class="aria-msgs" id="aria-msgs"></div>
      <div class="aria-chips" id="aria-chips"></div>
      <div class="aria-irow">
        <input class="aria-input" id="aria-in"
          placeholder="Ask anything or click 🎤 to speak..."
          onkeypress="if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();window._aria.send();}" />
        <button class="aria-stop-btn" id="aria-stop-btn" onclick="window._aria.stopSpeech()" title="Stop voice speech">⏹️</button>
        <button class="aria-mic" id="aria-mic-btn" onclick="window._aria.toggleMic()" title="Speak command">🎤</button>
        <button class="aria-send" onclick="window._aria.send()">➤</button>
      </div>`;
    document.body.appendChild(this.panelEl);

    // Quick chips
    const chips = [
      'How does this system work?',
      'What are the energy savings?',
      'Run one agent cycle',
      'Explain Agent 4 (Arbiter)',
      'Inject a chiller fault',
      'Show audit trail',
    ];
    const chipWrap = document.getElementById('aria-chips');
    chips.forEach(q => {
      const b = document.createElement('button');
      b.className = 'aria-chip';
      b.textContent = q;
      b.onclick = () => { document.getElementById('aria-in').value = q; this.send(); };
      chipWrap.appendChild(b);
    });
  }

  _welcome() {
    this._addMsg('bot', 
      `Hi! I'm **ARIA** 👋 — your AI building assistant.\n\nI know everything about this SmartBMS system. I can:\n• Explain any feature or agent\n• Run simulation cycles for you\n• Guide you through the demo\n• Answer questions in plain English\n\nWhat would you like to know?`);
  }

  _addMsg(role, text) {
    const wrap = document.getElementById('aria-msgs');
    if (!wrap) return;
    const div = document.createElement('div');
    div.className = `aria-msg ${role}`;

    const av = document.createElement('div');
    av.className = `aria-mav ${role === 'bot' ? 'b' : 'u'}`;
    av.textContent = role === 'bot' ? '🤖' : 'A';

    const bbl = document.createElement('div');
    bbl.className = 'aria-bubble';
    bbl.innerHTML = text
      .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
      .replace(/\*(.*?)\*/g, '<em>$1</em>')
      .replace(/\n/g, '<br>');

    div.appendChild(av);
    div.appendChild(bbl);
    wrap.appendChild(div);
    wrap.scrollTop = wrap.scrollHeight;

    this.history.push({ role: role === 'bot' ? 'assistant' : 'user', content: text });
  }

  _showTyping() {
    const wrap = document.getElementById('aria-msgs');
    if (!wrap) return;
    this._typingEl = document.createElement('div');
    this._typingEl.className = 'aria-msg bot';
    this._typingEl.innerHTML = `
      <div class="aria-mav b">🤖</div>
      <div class="aria-typing"><span></span><span></span><span></span></div>`;
    wrap.appendChild(this._typingEl);
    wrap.scrollTop = wrap.scrollHeight;
  }

  _hideTyping() {
    if (this._typingEl) { this._typingEl.remove(); this._typingEl = null; }
  }

  toggleMic() {
    if (this.listening) {
      this._stopListening();
    } else {
      this._startListening();
    }
  }

  _startListening() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      if (typeof showToast === 'function') showToast('Web Speech API not supported in this browser.', 'warning');
      return;
    }
    try {
      this.recognition = new SpeechRecognition();
      this.recognition.continuous = false;
      this.recognition.interimResults = false;
      this.recognition.lang = 'en-US';

      const btn = document.getElementById('aria-mic-btn');
      if (btn) { btn.classList.add('listening'); btn.textContent = '🎙️'; }
      this.listening = true;

      this.recognition.onresult = (event) => {
        const transcript = event.results[0][0].transcript;
        const inp = document.getElementById('aria-in');
        if (inp) inp.value = transcript;
        this._stopListening();
        this.send();
      };

      this.recognition.onerror = (e) => {
        console.warn('Speech error:', e);
        this._stopListening();
      };

      this.recognition.onend = () => {
        this._stopListening();
      };

      this.recognition.start();
    } catch(e) {
      console.warn('Mic error:', e);
      this._stopListening();
    }
  }

  _stopListening() {
    this.listening = false;
    const btn = document.getElementById('aria-mic-btn');
    if (btn) { btn.classList.remove('listening'); btn.textContent = '🎤'; }
    if (this.recognition) {
      try { this.recognition.stop(); } catch(_) {}
      this.recognition = null;
    }
  }

  stopSpeech() {
    if ('speechSynthesis' in window) {
      try { window.speechSynthesis.cancel(); } catch(_) {}
    }
    try { fetch('/api/voice/stop', { method: 'POST' }); } catch(_) {}
    this._updateSpeechUI(false);
    if (typeof showToast === 'function') showToast('Voice playback stopped 🛑', 'info');
  }

  _updateSpeechUI(speaking) {
    this.speaking = speaking;
    const hd = document.getElementById('aria-stop-hd');
    const btn = document.getElementById('aria-stop-btn');
    if (hd) {
      if (speaking) hd.classList.add('speaking');
      else hd.classList.remove('speaking');
    }
    if (btn) {
      if (speaking) btn.classList.add('speaking');
      else btn.classList.remove('speaking');
    }
  }

  _speak(text) {
    if (!('speechSynthesis' in window)) return;
    try {
      window.speechSynthesis.cancel();
      const clean = text.replace(/[*#_~]/g, '').replace(/\[CMD:[^\]]+\]/g, '').trim();
      const utt = new SpeechSynthesisUtterance(clean.substring(0, 300));
      utt.rate = 1.0;
      utt.pitch = 1.0;

      utt.onstart = () => this._updateSpeechUI(true);
      utt.onend   = () => this._updateSpeechUI(false);
      utt.onerror = () => this._updateSpeechUI(false);

      this._updateSpeechUI(true);
      window.speechSynthesis.speak(utt);
    } catch(_) {
      this._updateSpeechUI(false);
    }
  }

  async send() {
    const inp = document.getElementById('aria-in');
    const txt = inp ? inp.value.trim() : '';
    if (!txt || this.busy) return;
    inp.value = '';
    this._addMsg('user', txt);
    this.busy = true;
    this._showTyping();

    try {
      const reply = await this._query(txt);
      this._hideTyping();
      await this._execCmds(reply);
      const clean = reply.replace(/\[CMD:[^\]]+\]/g, '').trim();
      this._addMsg('bot', clean || 'Done!');
      this._speak(clean);
    } catch(e) {
      this._hideTyping();
      this._addMsg('bot', `Sorry, I hit an error: ${e.message}. Try again?`);
    } finally {
      this.busy = false;
    }
  }

  async _query(msg) {
    const hist = this.history.slice(-10);
    const r = await fetch('/api/assistant', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: msg, history: hist, context: ARIA_CONTEXT })
    });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    const d = await r.json();
    return d.response || 'I could not generate a response.';
  }

  async _execCmds(text) {
    const cmds = [...text.matchAll(/\[CMD:([^\]]+)\]/g)].map(m => m[1]);
    for (const cmd of cmds) {
      try {
        if (cmd === 'start') {
          await fetch('/api/simulation/start', { method: 'POST' });
          if (typeof showToast === 'function') showToast('ARIA: Simulation started ▶', 'success');
        } else if (cmd === 'stop') {
          await fetch('/api/simulation/stop', { method: 'POST' });
          if (typeof showToast === 'function') showToast('ARIA: Simulation stopped', 'info');
        } else if (cmd === 'step') {
          await fetch('/api/simulation/step', { method: 'POST' });
          if (typeof showToast === 'function') showToast('ARIA: Ran one cycle ✓', 'success');
        } else if (cmd === 'clear_faults') {
          await fetch('/api/fault/clear-all', { method: 'POST' });
          if (typeof showToast === 'function') showToast('ARIA: Cleared all faults', 'success');
        } else if (cmd.startsWith('fault:')) {
          const [, ft, zone, sev] = cmd.split(':');
          await fetch('/api/fault/inject', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ fault_type: ft, zone_id: zone, severity: parseFloat(sev) })
          });
          if (typeof showToast === 'function') showToast(`ARIA: Injected ${ft} ⚠️`, 'warning');
        }
      } catch(e) { console.warn('ARIA cmd failed:', cmd, e); }
    }
  }

  toggle() {
    this.open ? this.close() : this.show();
  }

  show() {
    this.open = true;
    this.panelEl.classList.remove('hidden');
    setTimeout(() => document.getElementById('aria-in')?.focus(), 120);
  }

  close() {
    this.stopSpeech();
    this.open = false;
    this.panelEl.classList.add('hidden');
  }
}

// Auto-init on pages that have auth
document.addEventListener('DOMContentLoaded', () => {
  const path = window.location.pathname;
  const hasAuth = localStorage.getItem('bms_auth');
  if (hasAuth || path.startsWith('/pages') || path === '/dashboard') {
    window._aria = new ARIA();
  }
});
