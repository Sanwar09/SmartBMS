# 🏢 SmartBMS — AI-Powered Autonomous Smart Building Optimization System

> 📹 **PoC Demonstration Video:** [Watch Live Demo Video (Google Drive)](https://drive.google.com/file/d/1rvS3XRxTWoUtZrVlkqlWBIEaxZ8WFxwK/view?usp=drivesdk)

An enterprise-grade, closed-loop Autonomous Building Management System (BMS) that integrates **EnergyPlus 23.2** with **Open-Source Llama LLMs** via the **Model Context Protocol (MCP)** to optimize energy consumption while guaranteeing occupant thermal comfort (**ASHRAE Standard 55**).

---

## 📌 Overview

**SmartBMS** is a Cyber-Physical System (CPS) engineered to replace static, rigid thermostat schedules in commercial buildings with an autonomous, multi-agent artificial intelligence.

By coupling physics-based building simulation (**EnergyPlus 23.2**) with Large Language Models (**Llama 3.1 / 3.2**) through a standardized **FastMCP Server**, SmartBMS continuously analyzes real-time indoor thermal dynamics, outdoor weather forecasts, electricity tariffs, and grid carbon intensity. It calculates game-theoretic Nash equilibrium decisions to dynamically adjust HVAC setpoints—achieving **25% to 53% energy savings** without violating occupant comfort limits.

---

## ✨ Key Features

| Feature | Description |
|---|---|
| 🔌 **FastMCP Bridge** | Exposes 8 standardized JSON-RPC tools for real-time telemetry, thermostat overrides, fault injection, and delta analytics on port 8080. |
| 🤖 **5-Agent Pipeline** | Modular agent architecture: Perception → Comfort → Carbon → Arbiter (Nash Equilibrium) → Execution. |
| ⚡ **Dual Counterfactual Engine** | Runs two parallel building simulations (Baseline vs AI-Optimized) side-by-side to deliver real-time, verifiable kWh, $, and CO₂ savings. |
| 🧠 **Hybrid LLM Support** | High-performance dual mode: Uses **Groq Cloud LPU (Llama-3.1-8b-instant)** online (~300ms latency) and automatically fails over to **Ollama Local (Llama-3.2)** 100% offline. |
| 🌡️ **Thermal Map Floorplan** | Real-time 5-zone floorplan (North, East, South, West, Core) showing live temperatures, ASHRAE 55 PMV/PPD indices, relative humidity, and manual setpoint controls. |
| ⚠️ **Self-Healing Fault Injection** | Live hardware fault simulation (chiller failure, stuck valve, duct leak, sensor drift). Detects anomalies, reroutes airflow, and generates automated PDF work-order tickets. |
| 🎙️ **Voice Control & Assistant (ARIA)** | Embedded conversational AI assistant (**ARIA**) supporting natural language queries, Web Speech API, Whisper STT, and voice controls with dedicated audio playback stop controls. |
| 📜 **Explainable AI Audit Trail** | Logs every agent thought, prompt, and setpoint change to an SQLite database with natural language query capabilities. |
| 📐 **Kalman State Observer** | Predicts future building states, measures innovation errors, and dynamically self-corrects LLM prompt context. |
| 🛡️ **Hard Safety Guardrails** | Deterministic Python safety layer enforcing hard physical constraints (Cooling: 18–28°C, Heating: 16–24°C, PMV: -1.0 to +1.0). The LLM cannot bypass safety limits. |

---

## 🏗️ System Architecture

```
┌────────────────────────────────────────────────────────────────────────────────┐
│                         ENERGYPLUS SIMULATOR (v23.2)                           │
│           (Dual Instances: Baseline 🔴 vs AI-Optimized 🟢 5-Zone Model)        │
└───────────────────────────────────────┬────────────────────────────────────────┘
                                        │
                         ┌──────────────▼───────────────┐
                         │       FASTMCP BRIDGE         │
                         │    (JSON-RPC Server :8080)   │
                         └──────────────┬───────────────┘
                                        │
    ┌───────────────────────────────────▼────────────────────────────────────┐
    │                      5-AGENT AUTONOMOUS PIPELINE                       │
    │  ┌──────────────┐   ┌──────────────┐   ┌────────────────────────────┐  │
    │  │ Agent 1      │ → │ Agent 2      │ → │ Agent 3                    │  │
    │  │ PERCEPTION   │   │ COMFORT      │   │ CARBON                     │  │
    │  │ Telemetry +  │   │ ASHRAE 55    │   │ Grid Carbon Intensity +    │  │
    │  │ Floorplan    │   │ PMV / PPD    │   │ Tariff Arbitrage           │  │
    │  └──────────────┘   └──────────────┘   └────────────────────────────┘  │
    │                                                     │                  │
    │  ┌──────────────────────────────────────────────────▼───────────────┐  │
    │  │ Agent 4: ARBITER (Nash Equilibrium Game Theory + Safety)         │  │
    │  │   Multi-Objective Optimization · Hard Safety Guardrails · FDD    │  │
    │  └──────────────────────────────────────────────────┬───────────────┘  │
    │                                                     │                  │
    │  ┌──────────────────────────────────────────────────▼───────────────┐  │
    │  │ Agent 5: EXECUTION  →  Apply Setpoints to EnergyPlus IDF         │  │
    │  └──────────────────────────────────────────────────────────────────┘  │
    └───────────────────────────────────┬────────────────────────────────────┘
                                        │
    ┌───────────────────────────────────▼────────────────────────────────────┐
    │                        KALMAN STATE OBSERVER                           │
    │        Predicts State → Calculates Error → Self-Corrects Prompts       │
    └────────────────────────────────────────────────────────────────────────┘
```

---

## 🤖 The 5-Agent Autonomous Pipeline

SmartBMS employs a specialized multi-agent hierarchy operating in a closed control loop every cycle:

1. **Agent 1 — Perception Agent:** Collects multi-zone sensor data (dry-bulb temperature, relative humidity, air velocity) and outdoor weather metrics.
2. **Agent 2 — Thermal Comfort Agent:** Implements **ASHRAE Standard 55** equations via `pythermalcomfort` to compute Predicted Mean Vote (PMV) and Predicted Percentage Dissatisfied (PPD). Recommends comfort-optimal setpoints.
3. **Agent 3 — Carbon & Cost Agent:** Monitors real-time electricity tariffs ($/kWh) and grid carbon intensity (g CO₂/kWh). Identifies pre-cooling opportunities during low-cost/green grid hours and curtailment during peak hours.
4. **Agent 4 — Arbiter & Safety Agent:** Solves a multi-objective **Nash Equilibrium Game** to balance occupant comfort against energy cost. Performs Fault Detection and Diagnosis (FDD) and enforces non-negotiable physical safety guardrails.
5. **Agent 5 — Execution Agent:** Transmits optimized thermostat setpoints back to EnergyPlus IDF schedule blocks via FastMCP tool calls.

---

## 🌐 Hybrid LLM Engine (Online & Offline Modes)

SmartBMS is built for enterprise reliability and can operate seamlessly online or air-gapped offline.

```
                           ┌─────────────────────────┐
                           │   LLM Request Engine    │
                           └────────────┬────────────┘
                                        │
                       ┌────────────────┴────────────────┐
                       ▼                                 ▼
             [ ONLINE / FAST MODE ]           [ OFFLINE / AIR-GAPPED ]
               Groq LPU Cloud API              Local Ollama Engine
              llama-3.1-8b-instant                llama-3.2
                 (~300ms Speed)                 (100% Local)
```

### Supported Providers:
* **Auto Mode (`LLM_PROVIDER=auto`) — Recommended:** Uses Groq Cloud LPU (**Llama-3.1-8b-instant**) when an internet connection and API key are available for ultra-fast ~300ms responses. Automatically fails over to local **Ollama (Llama-3.2)** if offline or if API limits are reached.
* **Ollama Mode (`LLM_PROVIDER=ollama`):** 100% offline, privacy-first execution using locally hosted Meta Llama 3.2.
* **Groq Mode (`LLM_PROVIDER=groq`):** Direct cloud-accelerated inference.

---

## 🚀 Quick Start Guide

### System Requirements
* **Operating System:** Windows 10/11, macOS, or Linux
* **Python:** Python 3.10 or higher
* **Optional:** [EnergyPlus 23.2.0](https://energyplus.net/) (System automatically auto-detects EnergyPlus; falls back to internal 5-Zone RC Physics Engine if not installed)
* **Optional:** [Ollama](https://ollama.com/) (For local offline execution: `ollama pull llama3.2`)

---

### Step 1: Clone Repository & Configure Environment

```bash
git clone https://github.com/Sanwar09/SmartBMS.git
cd SmartBMS

# Copy environment template
copy .env.example .env     # On Windows PowerShell / CMD
# cp .env.example .env     # On Linux / macOS
```

Edit your `.env` file to select your provider:

```env
# Choose provider: 'auto', 'groq', or 'ollama'
LLM_PROVIDER=auto

# Optional: Add Groq API Key for ultra-fast online performance (Free at https://console.groq.com)
GROQ_API_KEY=gsk_your_groq_api_key_here

# Local Ollama model name
OLLAMA_MODEL=llama3.2
```

---

### Step 2: Install Python Dependencies

It is recommended to use a Python virtual environment:

```bash
# Create and activate virtual environment
python -m venv venv
venv\Scripts\activate      # On Windows
# source venv/bin/activate # On Linux/macOS

# Install dependencies
pip install -r requirements.txt
```

---

### Step 3: Launch SmartBMS

Run the single start script:

```bash
python start.py
```

The system will:
1. Initialize the FastMCP Server on port `8080`.
2. Connect to the dual EnergyPlus simulation engine.
3. Start the Flask & SocketIO web application on `http://localhost:5000`.
4. Open the interactive dashboard automatically in your default browser 🎉

---

## 📁 File Structure

```
SmartBMS/
├── start.py                    ← Master launcher & supervisor
├── mcp_server.py               ← FastMCP server exposing JSON-RPC tools
├── requirements.txt            ← Dependency manifest
├── .env.example                ← Environment template
├── README.md                   ← Project documentation
├── ARCHITECTURE.md             ← Technical architecture deep-dive
│
├── agents/                     ← Multi-agent core
│   ├── agent1_perception.py    ← Telemetry & heatmap perception
│   ├── agent2_comfort.py       ← ASHRAE 55 PMV/PPD engine
│   ├── agent3_carbon.py        ← Tariff & carbon intensity optimizer
│   ├── agent4_arbiter.py       ← Nash equilibrium negotiator & safety bounds
│   ├── agent5_execution.py     ← FastMCP execution agent
│   └── orchestrator.py         ← Main 5-agent pipeline orchestrator
│
├── engines/                    ← Physics & ML calculation engines
│   ├── simulation_engine.py    ← EnergyPlus / RC physics simulator
│   ├── comfort_engine.py       ← Pythermalcomfort bindings
│   ├── kalman_observer.py      ← Kalman state estimation filter
│   ├── llm_client.py           ← Dual Groq / Ollama hybrid client
│   └── thermal_vision.py       ← 2D floorplan thermal heatmap renderer
│
├── counterfactual/             ← Dual-simulation counterfactual engine
│   ├── baseline_runner.py      ← Non-AI baseline building runner
│   └── delta_calculator.py     ← Real-time kWh, $, and CO₂ savings delta
│
├── fault/                      ← Fault Detection & Diagnosis (FDD)
│   ├── fault_injector.py       ← Hardware fault simulation
│   ├── fault_detector.py       ← Anomaly detection engine
│   └── maintenance_ticket.py   ← Automated PDF work-order ticket generator
│
├── audit/                      ← Explainable AI Audit Trail
│   ├── trail.py                ← SQLite decision audit logger
│   └── query_engine.py         ← Natural language audit search
│
├── voice/                      ← Voice processing
│   ├── stt.py                  ← OpenAI Whisper Speech-to-Text
│   └── tts.py                  ← pyttsx3 Text-to-Speech
│
├── api/                        ← Web backend
│   ├── app.py                  ← Flask server + SocketIO handlers
│   └── routes/                 ← API endpoint blueprints
│
├── static/                     ← Frontend web UI
│   ├── dashboard.html          ← Main Overview Hub
│   ├── pages/                  ← Feature modules (Energy, Thermal, Agents, etc.)
│   ├── js/                     ← Frontend scripts & ARIA assistant
│   └── css/                    ← Vanilla CSS design system
│
└── building_models/            ← Building physics models
    └── 5ZoneAirCooled.idf      ← ASHRAE 90.1 Small Office IDF model
```

---

## 🎮 Feature Breakdown & Dashboard Navigation

### 1. Overview Hub (`/dashboard`)
* **Live System Metrics:** Real-time energy saved, active faults, average comfort PMV, current power draw, and total agent cycles.
* **EnergyPlus Engine Inspector:** Displays active building model (`5ZoneAirCooled.idf`), weather file, timestep, and live IDF schedule overrides.
* **MCP Protocol Inspector:** Shows FastMCP server status (`Port 8080`), active LLM provider, registered tools, and live JSON-RPC tool call logs.

### 2. Energy Monitor (`/pages/energy`)
* **Counterfactual Savings:** Side-by-side comparison between **Baseline kW** (no AI) and **AI-Optimized kW**.
* **Cumulative Savings:** Tracks session kWh saved, dollars saved ($), and carbon avoided (kg CO₂).
* **Interactive Chart:** Time-series power draw graph updated live without page refresh.

### 3. Thermal Map (`/pages/thermal`)
* **Zone Floorplan:** 2x2 + Core Zone symmetric floorplan displaying live dry-bulb temperatures, humidity, and ASHRAE 55 PMV badges.
* **Setpoint Control Panel:** Allows manual override of cooling and heating setpoints across all 5 zones.

### 4. AI Agents Stream (`/pages/agents`)
* **Reasoning Feed:** Full visual stream of each agent's internal thought process, calculations, and decision logs per 15-minute cycle.

### 5. Fault Detection & Diagnosis (`/pages/fault`)
* **Fault Injection:** Test system resilience by injecting hardware faults (*Chiller Failure*, *Stuck Valve*, *Duct Leak*, *Sensor Drift*, *Fan Degradation*).
* **Automated Mitigation:** Agents detect the anomaly, adjust alternative zone setpoints, and generate an official **PDF Maintenance Ticket**.

### 6. Explainable AI Audit Trail (`/pages/audit`)
* **Decision History:** Searchable SQLite record of every setpoint update.
* **Natural Language Queries:** Ask questions like *"Why did you raise cooling at 2 PM?"* and receive LLM-generated explanations backed by audit data.

### 7. Kalman Observer (`/pages/kalman`)
* **State Estimation:** Displays Kalman filter prediction error ($\tilde{y} = y - \hat{y}$) and self-correcting prompt adjustments.

---

## 📐 Scientific Foundation

### Thermal Comfort Model (ASHRAE Standard 55)
Occupant thermal comfort is evaluated using Fanger's Predicted Mean Vote (PMV) model:

$$PMV = f(T_{\text{air}}, \bar{T}_{\text{rad}}, v_{\text{air}}, RH, M, I_{\text{cl}})$$

Where:
* $T_{\text{air}}$ = Zone dry-bulb air temperature (°C)
* $\bar{T}_{\text{rad}}$ = Mean radiant temperature (°C)
* $v_{\text{air}}$ = Air velocity (m/s)
* $RH$ = Relative humidity (%)
* $M$ = Metabolic rate (met)
* $I_{\text{cl}}$ = Clothing insulation (clo)

Target comfort zone: **$-0.5 \le PMV \le +0.5$** (corresponding to $< 10\%$ PPD).

### Multi-Objective Arbitration (Nash Equilibrium)
Agent 4 models setpoint selection as a cooperative game between the Comfort Agent ($U_C$) and Carbon/Cost Agent ($U_E$):

$$\max_{SP} \quad \left( U_C(SP) - d_C \right) \cdot \left( U_E(SP) - d_E \right)$$

Subject to strict physical bounds.

---

## 🛡️ Safety & Guardrail Architecture

To ensure physical building safety, all LLM-suggested setpoints pass through **deterministic Python guardrails** in Agent 4 before being applied to the building model:

```python
# Non-negotiable physical safety guardrails
COOLING_MIN = 18.0  # °C
COOLING_MAX = 28.0  # °C
HEATING_MIN = 16.0  # °C
HEATING_MAX = 24.0  # °C
PMV_LIMIT   = 1.0   # Hard limit

def enforce_safety(cooling_sp, heating_sp, pmv):
    cooling_sp = max(COOLING_MIN, min(COOLING_MAX, cooling_sp))
    heating_sp = max(HEATING_MIN, min(HEATING_MAX, heating_sp))
    if abs(pmv) > PMV_LIMIT:
        # Fall back to default comfort setpoint if PMV is violated
        cooling_sp = 24.0
        heating_sp = 20.0
    return cooling_sp, heating_sp
```

**The LLM cannot override these bounds.** Safety checks are hardcoded in deterministic Python.

---

## 🏆 Tech Stack

* **Building Simulator:** EnergyPlus v23.2.0 / `eppy`
* **Model Context Protocol:** FastMCP Server (JSON-RPC over HTTP/stdio)
* **LLM Engines:** Groq LPU API (`Llama-3.1-8b-instant`) & Ollama Local (`Llama-3.2`)
* **Thermal Physics & ML:** `pythermalcomfort` (ASHRAE 55), `filterpy` (Kalman Filter), `numpy`, `pandas`
* **Speech & Voice:** OpenAI `whisper`, `pyttsx3`, Web Speech API
* **Backend Framework:** Python 3.10+, Flask, Flask-SocketIO, SQLite3
* **PDF Generation:** `reportlab`
* **Frontend Interface:** Vanilla HTML5 / CSS3, JavaScript (ES6+), Chart.js
