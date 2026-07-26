# 🏗️ Architecture Documentation — AI Autonomous Smart Building BMS

## 1. System Overview

The **AI-Powered Autonomous Smart Building BMS** is an enterprise closed-loop control system built for the AI-Powered Autonomous Smart Building Optimization Challenge. It integrates **EnergyPlus 23.2** thermal simulation with an **Open-Source Llama 3.1 / 3.2 LLM** via the **Model Context Protocol (MCP)**.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           BUILDING MANAGEMENT SYSTEM                        │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   ┌───────────────────┐    MCP Protocol     ┌───────────────────────────┐   │
│   │ EnergyPlus 23.2   │ ◄─────────────────► │ FastMCP Server (Port 8080)│   │
│   │ 5ZoneAirCooled.idf│  JSON-RPC StdIO/HTTP│ (8 Registered Tools)      │   │
│   └─────────┬─────────┘                     └─────────────┬─────────────┘   │
│             │                                             │                 │
│             ▼                                             ▼                 │
│   ┌───────────────────┐                     ┌───────────────────────────┐   │
│   │ ASHRAE 55 PMV/PPD │                     │ 5-Agent Autonomous        │   │
│   │ Comfort Engine    │                     │ Reasoning Pipeline        │   │
│   └─────────┬─────────┘                     └─────────────┬─────────────┘   │
│             │                                             │                 │
│             ▼                                             ▼                 │
│   ┌───────────────────┐                     ┌───────────────────────────┐   │
│   │ Dual Counterfactual│                    │ Kalman Self-Correcting    │   │
│   │ Delta Calculator  │                     │ Observer & Audit Trail DB │   │
│   └───────────────────┘                     └───────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. 5-Agent Autonomous Reasoning Pipeline

The closed-loop control system operates via a sequential 5-agent pipeline:

1. **Perception Agent (`agent1_perception.py`)**:
   - Ingests real-time telemetry from EnergyPlus (zone temperatures, humidity, occupancy, solar radiation, outdoor weather).
   - Identifies thermal load trends and zone heat imbalances.

2. **Comfort Agent (`agent2_comfort.py`)**:
   - Evaluates thermal comfort using **ASHRAE Standard 55** physics (`pythermalcomfort`).
   - Computes Predicted Mean Vote (PMV) and Predicted Percentage Dissatisfied (PPD) for each of the 5 zones.

3. **Carbon & Energy Agent (`agent3_carbon.py`)**:
   - Evaluates real-time electricity tariff ($/kWh) and grid carbon intensity (gCO2/kWh).
   - Formulates pre-cooling and load-shifting strategies to minimize cost and carbon emissions.

4. **Arbiter Agent (`agent4_arbiter.py`)**:
   - Resolves conflicts between energy savings and occupant comfort using **Nash Equilibrium Game Theory**.
   - Enforces strict deterministic safety guardrails ($18.0^\circ\text{C} \le T_\text{cooling} \le 28.0^\circ\text{C}$).

5. **Execution Agent (`agent5_execution.py`)**:
   - Converts arbitrated setpoint decisions into EnergyPlus IDF schedule overrides.
   - Invokes FastMCP `set_zone_setpoints` tool to update the building model.

---

## 3. Model Context Protocol (MCP) Integration

The system exposes 8 standardized MCP tools via `mcp_server.py` (`FastMCP` listening on port `8080`):

| MCP Tool Name | Description | Target Component |
| :--- | :--- | :--- |
| `get_building_telemetry` | Fetch live temperatures, humidity, power draw | EnergyPlus Engine |
| `set_zone_setpoints` | Write cooling/heating setpoint overrides | EnergyPlus IDF |
| `set_all_zone_setpoints` | Batch setpoint updates across 5 zones | EnergyPlus IDF |
| `step_simulation` | Advance EnergyPlus simulation timesteps | EnergyPlus Engine |
| `get_simulation_delta` | Compute counterfactual kWh savings vs baseline | Delta Calculator |
| `get_comfort_scores` | Compute ASHRAE 55 PMV/PPD indices | Comfort Physics Engine |
| `inject_fault` | Inject hardware fault (chiller failure, duct leak) | Fault Injector |
| `get_audit_summary` | Query LLM decision audit trail in SQLite | Audit Trail DB |

---

## 4. Closed-Loop Control Flow & State Schema

The building state object transferred across agents is defined as:

```python
{
    'timestamp': '2026-07-26T05:00:00',
    'simulation_hour': 14,
    'zones': {
        'PERIMETER_ZN_1': {'temp_c': 23.5, 'humidity': 50.0, 'occupancy': 10, 'setpoint_cooling': 24.0, 'pmv': 0.15, 'ppd': 5.4},
        'PERIMETER_ZN_2': {'temp_c': 23.8, 'humidity': 52.0, 'occupancy': 8, 'setpoint_cooling': 24.0, 'pmv': 0.12, 'ppd': 5.2},
        'PERIMETER_ZN_3': {'temp_c': 24.5, 'humidity': 55.0, 'occupancy': 15, 'setpoint_cooling': 24.5, 'pmv': 0.22, 'ppd': 6.1},
        'PERIMETER_ZN_4': {'temp_c': 23.2, 'humidity': 48.0, 'occupancy': 5, 'setpoint_cooling': 24.0, 'pmv': -0.05, 'ppd': 5.0},
        'CORE_ZN':         {'temp_c': 23.8, 'humidity': 50.0, 'occupancy': 20, 'setpoint_cooling': 23.8, 'pmv': 0.10, 'ppd': 5.1}
    },
    'hvac': {'total_power_kw': 245.0, 'cooling_kw': 190.0, 'heating_kw': 0.0, 'fan_kw': 55.0},
    'energy': {'cumulative_kwh': 3450.0, 'current_kw': 245.0},
    'outdoor': {'temp_c': 32.0, 'humidity': 60.0},
    'grid': {'carbon_intensity_g_kwh': 400.0, 'tariff_usd_kwh': 0.12}
}
```

---

## 5. Audit Trail & Verification

All agent decisions, input states, and setpoint updates are logged into a thread-safe SQLite database (`c:\Honeywell\data\audit_trail.db`). The Natural Language Query Engine (`audit/query_engine.py`) allows users to query decision history using plain English (e.g., *"Why did you increase cooling in Zone 3 at 2 PM?"*).
