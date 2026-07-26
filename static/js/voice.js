/* ═══════════════════════════════════════════════════════
   Voice Control JavaScript
   Handles: Web Speech API, mic button, text commands
   ═══════════════════════════════════════════════════════ */
'use strict';

const VOICE = {
  isRecording: false,
  recognition: null,
  commandHistory: [],
};

// ── Voice toggle ─────────────────────────────────────────────────────────
function toggleVoice() {
  if (VOICE.isRecording) {
    stopRecording();
  } else {
    startRecording();
  }
}

function startRecording() {
  const micBtn = document.getElementById('mic-btn');
  const statusDot = document.getElementById('voice-status-indicator');

  // Try Web Speech API first (best for demo)
  if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    VOICE.recognition = new SpeechRecognition();
    VOICE.recognition.continuous = false;
    VOICE.recognition.interimResults = true;
    VOICE.recognition.lang = 'en-US';

    VOICE.recognition.onstart = () => {
      VOICE.isRecording = true;
      micBtn.classList.add('recording');
      statusDot.className = 'voice-status-dot dot-listening';
      document.getElementById('voice-transcript-text').textContent = '🎤 Listening...';
      showToast('🎤 Listening...', 'info');
    };

    VOICE.recognition.onresult = (event) => {
      let interim = '', final = '';
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const t = event.results[i][0].transcript;
        if (event.results[i].isFinal) final += t;
        else interim += t;
      }
      document.getElementById('voice-transcript-text').textContent = final || interim || '...';
      if (final) processVoiceText(final);
    };

    VOICE.recognition.onerror = (e) => {
      showToast(`Speech error: ${e.error}`, 'error');
      stopRecording();
      // Fall back to server-side Whisper
      if (e.error === 'no-speech') showToast('No speech detected. Try typing.', 'warning');
    };

    VOICE.recognition.onend = () => stopRecording();
    VOICE.recognition.start();
  } else {
    // No Web Speech API — use Whisper via server
    showToast('🎙️ Recording via Whisper (5 seconds)...', 'info');
    VOICE.isRecording = true;
    micBtn.classList.add('recording');
    statusDot.className = 'voice-status-dot dot-listening';

    setTimeout(() => {
      transcribeViaServer();
    }, 5000);
  }
}

function stopRecording() {
  VOICE.isRecording = false;
  const micBtn    = document.getElementById('mic-btn');
  const statusDot = document.getElementById('voice-status-indicator');
  micBtn.classList.remove('recording');
  statusDot.className = 'voice-status-dot dot-idle';
  if (VOICE.recognition) { try { VOICE.recognition.stop(); } catch(e){} }
}

// ── Process voice text ────────────────────────────────────────────────────
async function processVoiceText(text) {
  if (!text.trim()) return;

  const statusDot = document.getElementById('voice-status-indicator');
  statusDot.className = 'voice-status-dot dot-processing';

  document.getElementById('voice-transcript-text').textContent = text;
  document.getElementById('voice-response-text').textContent = '⏳ Processing...';

  try {
    const res = await fetch('/api/voice/command', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text })
    });
    const data = await res.json();

    if (data.error) throw new Error(data.error);

    const response = data.response ?? 'Command processed.';
    document.getElementById('voice-response-text').textContent = response;
    statusDot.className = 'voice-status-dot dot-speaking';

    addToVoiceHistory(text, response);

    // TTS via Web Speech API (instant, no server roundtrip)
    speakText(response);

    setTimeout(() => {
      statusDot.className = 'voice-status-dot dot-idle';
    }, 3000);
  } catch(e) {
    document.getElementById('voice-response-text').textContent = `Error: ${e.message}`;
    statusDot.className = 'voice-status-dot dot-idle';
    showToast(`❌ Voice command failed: ${e.message}`, 'error');
  }
}

// ── Text command input ────────────────────────────────────────────────────
function sendTextCommand() {
  const input = document.getElementById('voice-text-input');
  const text  = input.value.trim();
  if (!text) return;
  input.value = '';
  processVoiceText(text);
}

function sendDemoCommand(text) {
  document.getElementById('voice-transcript-text').textContent = text;
  processVoiceText(text);
}

// ── Server-side Whisper fallback ──────────────────────────────────────────
async function transcribeViaServer() {
  try {
    const res = await fetch('/api/voice/transcribe', { method: 'POST' });
    const data = await res.json();
    stopRecording();

    if (data.transcription?.text) {
      processVoiceText(data.transcription.text);
    } else {
      showToast('No speech transcribed. Try typing.', 'warning');
    }
  } catch(e) {
    stopRecording();
    showToast('Transcription failed. Try typing instead.', 'error');
  }
}

// ── Browser TTS ───────────────────────────────────────────────────────────
function speakText(text) {
  if (!('speechSynthesis' in window)) return;
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text.substring(0, 400));
  utterance.rate   = 1.0;
  utterance.pitch  = 1.0;
  utterance.volume = 0.9;
  // Prefer a female English voice
  const voices = window.speechSynthesis.getVoices();
  const preferred = voices.find(v => v.lang.startsWith('en') && v.name.toLowerCase().includes('female'))
                 || voices.find(v => v.lang.startsWith('en'))
                 || voices[0];
  if (preferred) utterance.voice = preferred;
  window.speechSynthesis.speak(utterance);
}

// ── Voice History ─────────────────────────────────────────────────────────
function addToVoiceHistory(command, response) {
  VOICE.commandHistory.unshift({ command, response, time: new Date().toLocaleTimeString() });
  if (VOICE.commandHistory.length > 10) VOICE.commandHistory.pop();

  const container = document.getElementById('voice-history');
  if (!container) return;

  container.innerHTML = VOICE.commandHistory.slice(0, 5).map(h => `
    <div class="voice-history-item">
      <span style="color:#94a3b8">[${h.time}]</span>
      <span style="color:#6b7280"> You: </span>${escapeHtml(h.command.substring(0, 60))}
    </div>
  `).join('');
}
