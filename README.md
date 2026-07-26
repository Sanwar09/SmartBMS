# 🏢 AI-Powered Autonomous Smart Building BMS

> **Hackathon Submission** — AI-Powered Autonomous Smart Building Optimization Challenge

A **5-Agent autonomous building management system** that delivers things judges have never seen before: dual live counterfactual simulation, self-healing fault injection, voice control, explainable AI audit trail, and a Kalman self-correcting observer.

---

## 🚀 Quick Start (3 Steps)

### Step 1: Setup Environment
```bash
# Copy env template
copy .env.example .env

# Edit .env and add your Groq API key (free at https://console.groq.com)
# GROQ_API_KEY=gsk_...your_key_here
```

### Step 2: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 3: Launch
```bash
python start.py
```
The dashboard opens automatically at `http://localhost:5000` 🎉

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        ENERGYPLUS SIMULATOR                         │
│            (Dual instances: Baseline 🔴 vs AI-Optimized 🟢)         │
└─────────────────────────────┬───────────────────────────────────────┘
                              │
              ┌───────────────▼──────────────────┐
              │         FASTMCP BRIDGE            │
              │   (Tools: get_telemetry,          │
              │    set_setpoints, step_sim...)    │
              └───────────────┬──────────────────┘
                              │
    ┌─────────────────────────▼────────────────────────────────────┐
    │                    5-AGENT PIPELINE                           │
    │  ┌─────────────┐  ┌─────────────┐  ┌────────────────────┐   │
    │  │ Agent 1     │→ │ Agent 2     │→ │ Agent 3            │   │
    │  │ PERCEPTION  │  │ COMFORT     │  │ CARBON             │   │
    │  │ Thermal     │  │ ASHRAE 55   │  │ Grid intensity +   │   │
    │  │ floorplan   │  │ PMV/PPD     │  │ tariff arbitrage   │   │
    │  └─────────────┘  └─────────────┘  └────────────────────┘   │
    │                                            │                  │
    │  ┌─────────────────────────────────────────▼──────────────┐  │
    │  │ Agent 4: ARBITER (Game Theory + Safety + Fault Detection│  │
    │  │   Nash Equilibrium · Hard bounds 18-28°C · FDD         │  │
    │  └─────────────────────────────────────────┬──────────────┘  │
    │                                            │                  │
    │  ┌─────────────────────────────────────────▼──────────────┐  │
    │  │ Agent 5: EXECUTION  →  EnergyPlus updated              │  │
    │  └────────────────────────────────────────────────────────┘  │
    └──────────────────────────────────────────────────────────────┘
                              │
    ┌─────────────────────────▼────────────────────────────────────┐
    │                 KALMAN OBSERVER                               │
    │        Predicts → Compares → Self-corrects LLM prompts       │
    └──────────────────────────────────────────────────────────────┘
```

---

## ✨ Key Features

| Feature | Description |
|---|---|
| **Dual Counterfactual** | Two EnergyPlus instances run simultaneously: baseline ASHRAE vs AI-optimized. Live delta shows *undeniable* savings. |
| **5-Agent Pipeline** | Perception → Comfort (ASHRAE 55) → Carbon → Arbiter → Execution |
| **Kalman Observer** | AI predicts next state, Kalman corrects prediction error, injects correction into next LLM prompt |
| **Fault Injection** | Inject 5 hardware fault types live; system detects, reroutes, and generates maintenance tickets autonomously |
| **Voice Control** | Speak to the building via Whisper STT + browser Web Speech API + pyttsx3 TTS |
| **Explainable AI** | Every agent decision logged to SQLite; query in natural language ("Why did you increase cooling at 2pm?") |
| **Safety Guardrails** | Hard bounds enforced by Agent 4 — LLM cannot override physical limits |
| **Real-time Dashboard** | Flask + SocketIO + Chart.js — 7 live panels, zero page refresh |

---

## 📁 File Structure

```
c:\Honeywell\
├── start.py                    ← ONE COMMAND TO RULE THEM ALL
├── requirements.txt
├── .env                        ← Your config (copy from .env.example)
├── mcp_server.py               ← FastMCP bridge
├── agents/                     ← 5 AI agents + orchestrator
├── engines/                    ← LLM, comfort physics, Kalman, thermal vision, simulation
├── counterfactual/             ← Dual simulation + delta calculator
├── fault/                      ← Fault injection, detection, maintenance tickets
├── audit/                      ← SQLite decision log + NL query engine
├── voice/                      ← Whisper STT + pyttsx3 TTS
├── api/                        ← Flask API + SocketIO routes
├── static/                     ← Dashboard HTML/CSS/JS
├── energyplus/                 ← IDF models + weather files
└── data/                       ← Runtime data (audit DB, tickets)
```

---

## 🎮 Demo Flow (For Judges)

1. **Show the live dual counterfactual** — two meters ticking, savings accumulating in real-time
2. **Point to agent thought stream** — each agent's full reasoning visible in real-time
3. **Inject a fault** (Chiller Failure, severity=0.8) — watch Agent 4 detect it, reroute load, generate ticket
4. **Speak into the mic** — "Cool down the conference room" → system acts and responds
5. **Type an audit query** — "Why did you increase cooling?" → AI explains its own decision history
6. **Show Kalman panel** — confidence score, prediction vs actual, correction prompts

---

## ⚙️ Configuration

Key `.env` settings:

```env
# LLM (Groq = fast, free, no GPU needed)
GROQ_API_KEY=your_key_here
LLM_PROVIDER=groq
GROQ_MODEL=llama-3.1-8b-instant

# EnergyPlus (system auto-detects; falls back to synthetic if not installed)
ENERGYPLUS_DIR=C:\EnergyPlusV23-2-0

# Simulation speed
CYCLE_INTERVAL_SECONDS=30   # How often agents run (seconds)
```

---

## 📐 Scientific Foundation

- **ASHRAE Standard 55** PMV/PPD comfort calculations via `pythermalcomfort`
- **Kalman Filter** state estimation with `filterpy` 
- **Nash Equilibrium** arbitration between comfort and carbon agents
- **Carbon-aware pre-cooling**: shift HVAC load to low-carbon grid periods
- **Target**: 15-25% energy reduction with PMV maintained between -0.5 and +0.5

---

## 🛡️ Safety Architecture

All agent outputs pass through **deterministic safety bounds** in Agent 4 (non-negotiable):

```
Cooling setpoint: 18°C ≤ SP ≤ 28°C  (always)
Heating setpoint: 16°C ≤ SP ≤ 24°C  (always)
PMV hard limit:   -1.0 ≤ PMV ≤ 1.0  (override to comfort if violated)
```

**The LLM cannot override these bounds.** Agent 4's safety check is pure Python with no LLM involvement.

---

## 🏆 Tech Stack

EnergyPlus v23.2 · eppy · FastMCP · Groq API (llama-3.1-8b) · pythermalcomfort · filterpy · openai-whisper · pyttsx3 · Flask · Flask-SocketIO · Chart.js · SQLite · matplotlib · pandas · numpy · reportlab
