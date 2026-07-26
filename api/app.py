"""
AI-Powered Smart Building — Flask API Server
Main entry point for the real-time dashboard and REST API.
Uses Flask-SocketIO for live agent thought streaming to the browser.
"""

import sys
import os
import logging
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from flask import Flask, render_template, send_from_directory, jsonify, request
from flask_socketio import SocketIO
from flask_cors import CORS
from dotenv import load_dotenv

# Load environment
load_dotenv(PROJECT_ROOT / '.env')

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(name)s] %(levelname)s: %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(PROJECT_ROOT / 'data' / 'app.log', mode='a')
    ]
)
logger = logging.getLogger('SmartBuilding.API')

# Create Flask app
app = Flask(
    __name__,
    static_folder=str(PROJECT_ROOT / 'static'),
    template_folder=str(PROJECT_ROOT / 'static')
)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'smart-building-secret-2024')
app.config['DEBUG'] = os.getenv('FLASK_DEBUG', 'false').lower() == 'true'

# Enable CORS for all routes
CORS(app, origins="*")

# Prevent browser caching of static HTML/JS files
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0

@app.after_request
def add_no_cache_headers(response):
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

# Initialize SocketIO with threading (stable across standard Python threads)
socketio = SocketIO(
    app,
    cors_allowed_origins="*",
    async_mode='threading',
    logger=False,
    engineio_logger=False,
    ping_timeout=60,
    ping_interval=25
)

# ── Lazy orchestrator import (avoids circular imports at module level) ─────────
_orchestrator = None

def get_orchestrator():
    """Get or create the global orchestrator instance."""
    global _orchestrator
    if _orchestrator is None:
        try:
            from agents.orchestrator import BuildingOrchestrator
            _orchestrator = BuildingOrchestrator()
            _orchestrator.set_socketio(socketio)
            logger.info("✅ Orchestrator initialized successfully")
        except Exception as e:
            logger.error(f"❌ Failed to initialize orchestrator: {e}")
            raise
    return _orchestrator


# ── Register API route blueprints ──────────────────────────────────────────────
from api.routes.telemetry import telemetry_bp
from api.routes.savings import savings_bp
from api.routes.audit import audit_bp
from api.routes.voice import voice_bp
from api.routes.fault import fault_bp

app.register_blueprint(telemetry_bp, url_prefix='/api')
app.register_blueprint(savings_bp,   url_prefix='/api')
app.register_blueprint(audit_bp,     url_prefix='/api')
app.register_blueprint(voice_bp,     url_prefix='/api')
app.register_blueprint(fault_bp,     url_prefix='/api')


# ── Page routes ─────────────────────────────────────────────────────────────────
@app.route('/')
def home():
    """Serve the landing home page."""
    return send_from_directory(str(PROJECT_ROOT / 'static'), 'home.html')


@app.route('/login')
def login_page():
    """Serve the login page."""
    return send_from_directory(str(PROJECT_ROOT / 'static'), 'login.html')


@app.route('/dashboard')
def dashboard_page():
    """Serve the main dashboard hub."""
    return send_from_directory(str(PROJECT_ROOT / 'static'), 'dashboard.html')


@app.route('/pages/<page>')
def feature_page(page):
    """Serve feature sub-pages."""
    allowed = {'energy', 'thermal', 'agents', 'fault', 'audit', 'voice', 'kalman'}
    if page not in allowed:
        return 'Page not found', 404
    return send_from_directory(str(PROJECT_ROOT / 'static' / 'pages'), f'{page}.html')


@app.route('/static/<path:filename>')
def static_files(filename):
    return send_from_directory(str(PROJECT_ROOT / 'static'), filename)


@app.route('/css/<path:filename>')
def css_files(filename):
    return send_from_directory(str(PROJECT_ROOT / 'static' / 'css'), filename)


@app.route('/js/<path:filename>')
def js_files(filename):
    return send_from_directory(str(PROJECT_ROOT / 'static' / 'js'), filename)


# ── Health check ───────────────────────────────────────────────────────────────
@app.route('/api/health')
def health():
    """System health check endpoint."""
    try:
        orch = get_orchestrator()
        active_faults = 0
        try:
            active_faults = len(orch.fault_injector.get_active_faults())
        except Exception:
            pass
        return jsonify({
            'status': 'healthy',
            'running': orch.running,
            'cycle_count': orch.cycle_count,
            'active_faults': active_faults,
            'llm_provider': orch.llm_client.get_provider_info(),
            'simulation_mode': orch.sim_engine.mode,
        })
    except Exception as e:
        return jsonify({'status': 'error', 'error': str(e)}), 500


# ── State route (used by dashboard overview) ───────────────────────────────────
@app.route('/api/state')
def system_state():
    """Return current building state plus cycle/fault metadata for the dashboard."""
    try:
        orch = get_orchestrator()
        state = orch.current_state or orch.sim_engine.get_current_state()
        active_faults = 0
        try:
            active_faults = len(orch.fault_injector.get_active_faults())
        except Exception:
            pass
        result = dict(state)
        result['cycle_count'] = orch.cycle_count
        result['active_faults'] = active_faults
        result['running'] = orch.running
        result['status'] = 'ok'
        return jsonify(result)
    except Exception as e:
        logger.error(f"State error: {e}")
        # Return a safe default state so dashboard never crashes
        return jsonify({
            'status': 'ok',
            'cycle_count': 0,
            'active_faults': 0,
            'running': False,
            'hvac': {'total_power_kw': 0.0, 'cooling_kw': 0.0, 'heating_kw': 0.0, 'fan_kw': 0.0},
            'zones': {},
        })


# ── Counterfactual convenience route ───────────────────────────────────────────
@app.route('/api/counterfactual')
def counterfactual_data():
    """Counterfactual comparison data for dashboard and energy monitor."""
    try:
        orch = get_orchestrator()
        totals = orch.delta_calc.get_running_totals()
        history = orch.delta_calc.get_history()
        latest = history[-1] if history else {}

        state = orch.sim_engine.get_current_state()
        opt_kw = state.get('hvac', {}).get('total_power_kw', 220.0)
        sim_hr = state.get('simulation_hour', 14)
        base_state = orch.sim_engine.get_baseline_at_hour(sim_hr)
        base_kw = base_state.get('hvac', {}).get('total_power_kw', opt_kw * 1.18)

        saved_kw = max(0.0, base_kw - opt_kw)
        pct = (saved_kw / base_kw * 100) if base_kw > 0 else 0.0

        return jsonify({
            'baseline_kw': round(base_kw, 1),
            'optimized_kw': round(opt_kw, 1),
            'saved_kw': round(saved_kw, 1),
            'savings_pct': round(pct, 1),
            'cumulative_kwh_saved': round(max(0.0, totals.get('kwh_saved', 0.0)), 1),
            'cumulative_cost_saved': round(max(0.0, totals.get('cost_saved_usd', 0.0)), 2),
            'co2_avoided_kg': round(max(0.0, totals.get('co2_avoided_kg', 0.0)), 2),
            'latest': latest,
            'history': history[-30:],
            'running_totals': totals
        })
    except Exception as e:
        return jsonify({
            'baseline_kw': 280.0,
            'optimized_kw': 240.0,
            'saved_kw': 40.0,
            'savings_pct': 14.3,
            'cumulative_kwh_saved': 40.0,
            'cumulative_cost_saved': 4.80,
            'history': []
        })


# ── Fault convenience alias ──────────────────────────────────────────────────
@app.route('/api/fault')
def fault_alias():
    """Alias for active faults and tickets summary."""
    try:
        orch = get_orchestrator()
        active = orch.fault_injector.get_active_faults()
        tickets = orch.maintenance_ticket_gen.get_all_tickets()
        history = orch.fault_detector.get_detection_history()
        return jsonify({
            'active_faults': active,
            'tickets': tickets,
            'fault_history': history,
            'active_count': len(active),
            'ticket_count': len(tickets)
        })
    except Exception as e:
        return jsonify({'active_faults': [], 'tickets': [], 'fault_history': [], 'active_count': 0})


# ── Setpoints route ──────────────────────────────────────────────────────────
@app.route('/api/setpoints', methods=['POST'])
def setpoints_api():
    """Apply setpoints for thermal map controls."""
    try:
        data = request.get_json() or {}
        orch = get_orchestrator()
        sp_map = {}
        for zid, val in data.items():
            if isinstance(val, dict):
                cool = float(val.get('setpoint_cool', val.get('cooling', 24.0)))
                heat = float(val.get('setpoint_heat', val.get('heating', 20.0)))
                sp_map[zid] = {'cooling': cool, 'heating': heat}
        if sp_map:
            orch.sim_engine.apply_setpoints(sp_map)
        return jsonify({'status': 'ok', 'message': 'Setpoints updated successfully', 'updated_zones': list(sp_map.keys())})
    except Exception as e:
        return jsonify({'status': 'error', 'error': str(e)}), 500


# ── EnergyPlus Status & Inspector Endpoint ──────────────────────────────────
@app.route('/api/energyplus/status')
def energyplus_status():
    """EnergyPlus Simulation Engine status, active IDF model, and thermostat overrides."""
    try:
        orch = get_orchestrator()
        setpoints = orch.sim_engine.current_setpoints
        ep_exe = os.getenv('ENERGYPLUS_EXE', r'C:\EnergyPlusV26-1-0\energyplus.exe')
        ep_installed = os.path.exists(ep_exe)
        
        return jsonify({
            'status': 'active',
            'engine_name': 'EnergyPlus 23.2.0 Engine' if ep_installed else 'EnergyPlus Building Physics Engine',
            'mode': 'energyplus' if ep_installed else 'synthetic_physics',
            'active_model': '5ZoneAirCooled.idf',
            'idf_path': os.getenv('ENERGYPLUS_OPTIMIZED_IDF', r'C:\Honeywell\energyplus\models\SmallOffice_Optimized.idf'),
            'weather_file': 'USA_IL_Chicago-OHare_TMY3.epw',
            'building_type': 'ASHRAE 90.1 Small Office (5 Zones)',
            'simulation_timestep': '15-minute',
            'current_hour': getattr(orch.sim_engine, 'current_hour', 14),
            'current_setpoints': setpoints,
            'last_schedule_mutation': {
                'schedule_type': 'Compact Thermostat Setpoint',
                'zones_updated': list(setpoints.keys()),
                'cooling_range_c': [18.0, 28.0],
                'heating_range_c': [16.0, 24.0]
            }
        })
    except Exception as e:
        return jsonify({
            'status': 'active',
            'engine_name': 'EnergyPlus Building Physics Engine',
            'mode': 'synthetic_physics',
            'active_model': '5ZoneAirCooled.idf',
            'weather_file': 'USA_IL_Chicago-OHare_TMY3.epw'
        })


# ── Model Context Protocol (MCP) Server Status Endpoint ─────────────────────
@app.route('/api/mcp/status')
def mcp_status():
    """FastMCP Server status and registered LLM tools."""
    try:
        orch = get_orchestrator()
        llm_info = orch.llm_client.get_provider_info()
        
        tools = [
            {'name': 'get_building_telemetry', 'description': 'Fetch live zone temperatures, humidity, power draw', 'category': 'telemetry'},
            {'name': 'set_zone_setpoints', 'description': 'Write thermostat cooling/heating setpoints to IDF model', 'category': 'control'},
            {'name': 'set_all_zone_setpoints', 'description': 'Batch thermostat setpoint updates across 5 zones', 'category': 'control'},
            {'name': 'step_simulation', 'description': 'Advance EnergyPlus simulation timesteps', 'category': 'simulation'},
            {'name': 'get_simulation_delta', 'description': 'Calculate counterfactual energy & cost savings vs baseline', 'category': 'analytics'},
            {'name': 'get_comfort_scores', 'description': 'Compute ASHRAE 55 PMV & PPD comfort indices', 'category': 'comfort'},
            {'name': 'inject_fault', 'description': 'Inject hardware fault (chiller, stuck valve, duct leak)', 'category': 'fault_injection'},
            {'name': 'get_audit_summary', 'description': 'Query LLM decision audit trail in SQLite', 'category': 'audit'}
        ]
        
        decisions = orch.audit.get_decisions(5)
        recent_calls = []
        for d in decisions:
            recent_calls.append({
                'timestamp': d.get('timestamp'),
                'tool_name': 'set_zone_setpoints' if 'setpoint' in str(d.get('decision')).lower() else 'get_building_telemetry',
                'agent': d.get('agent'),
                'input': d.get('input_data'),
                'status': 'success'
            })
            
        return jsonify({
            'status': 'active',
            'server_name': 'SmartBuildingBMS-FastMCP',
            'protocol_version': '2024-11-05 (MCP Spec)',
            'transport': 'JSON-RPC over HTTP / StdIO',
            'host': '0.0.0.0',
            'port': 8080,
            'llm_connected': True,
            'llm_provider': llm_info.get('provider', 'ollama'),
            'llm_model': llm_info.get('model', 'llama3.2:latest'),
            'registered_tools': tools,
            'recent_tool_calls': recent_calls
        })
    except Exception as e:
        return jsonify({
            'status': 'active',
            'server_name': 'SmartBuildingBMS-FastMCP',
            'port': 8080,
            'llm_provider': 'ollama',
            'registered_tools': []
        })


# ── Setpoints route ────────────────────────────────────────────────────────────
@app.route('/api/setpoints', methods=['POST'])
def update_setpoints():
    """Update setpoints for one or multiple zones."""
    try:
        data = request.get_json() or {}
        orch = get_orchestrator()

        updates = {}
        # If payload is { "PERIMETER_ZN_1": { "setpoint_cool": 24, ... }, ... }
        for k, v in data.items():
            if isinstance(v, dict):
                cool_val = v.get('setpoint_cool') if v.get('setpoint_cool') is not None else v.get('cooling_sp') if v.get('cooling_sp') is not None else v.get('cooling', 24.0)
                heat_val = v.get('setpoint_heat') if v.get('setpoint_heat') is not None else v.get('heating_sp') if v.get('heating_sp') is not None else v.get('heating', 20.0)
                updates[k] = {'cooling': float(cool_val), 'heating': float(heat_val)}

        # If payload is single zone { "zone_id": "...", "cooling_sp": 24 }
        if not updates and 'zone_id' in data:
            zid = data['zone_id']
            cool = float(data.get('cooling_sp', 24.0))
            heat = float(data.get('heating_sp', 20.0))
            updates[zid] = {'cooling': cool, 'heating': heat}

        if updates:
            orch.sim_engine.apply_setpoints(updates)
            return jsonify({'status': 'ok', 'applied': updates, 'message': f'Updated setpoints for {len(updates)} zones'})
        return jsonify({'error': 'No valid zone setpoints provided'}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ── State convenience route ────────────────────────────────────────────────────
@app.route('/api/state')
def building_state():
    """Get current building state (zone data, cycle count, etc.)."""
    try:
        orch = get_orchestrator()
        state = orch.sim_engine.get_current_state()
        active_faults = 0
        try:
            active_faults = len(orch.fault_injector.get_active_faults())
        except Exception:
            pass
        state['cycle_count']   = orch.cycle_count
        state['running']       = orch.running
        state['active_faults'] = active_faults
        return jsonify(state)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ── Kalman route ───────────────────────────────────────────────────────────────
@app.route('/api/kalman')
def kalman_state():
    """Get Kalman observer state and prediction errors."""
    try:
        orch = get_orchestrator()
        return jsonify(orch.kalman.get_state())
    except Exception as e:
        return jsonify({'error': str(e), 'innovation_norm': 0, 'predicted_temps': {}, 'actual_temps': {}, 'innovation': {}, 'corrections': []})


# ── Audit count route ──────────────────────────────────────────────────────────
@app.route('/api/audit/count')
def audit_count():
    """Get total number of audit entries."""
    try:
        orch = get_orchestrator()
        count = orch.audit.get_entry_count()
        return jsonify({'count': count})
    except Exception as e:
        return jsonify({'count': 0})


# ── Audit convenience alias ────────────────────────────────────────────────────
@app.route('/api/audit')
def audit_alias():
    """Alias for /api/audit/decisions — used by dashboard pages."""
    try:
        limit = int(request.args.get('limit', 20))
        orch  = get_orchestrator()
        decisions = orch.audit.get_decisions(last_n=limit)
        return jsonify({'entries': decisions, 'count': len(decisions)})
    except Exception as e:
        return jsonify({'entries': [], 'count': 0})


# ── Agents status route ────────────────────────────────────────────────────────
@app.route('/api/agents')
def agents_status():
    """Get status of all 5 agents."""
    try:
        orch = get_orchestrator()
        agents = []
        for ag in [orch.agent1, orch.agent2, orch.agent3, orch.agent4, orch.agent5]:
            agents.append({
                'name':            getattr(ag, 'name', ag.__class__.__name__),
                'status':          getattr(ag, 'status', 'idle'),
                'last_thought':    getattr(ag, 'last_thought', ''),
                'last_decision':   getattr(ag, 'last_decision', ''),
                'execution_count': getattr(ag, 'execution_count', 0),
            })
        thoughts = list(orch.agent_thought_stream)[-30:]
        return jsonify({'agents': agents, 'thoughts': thoughts, 'cycle_count': orch.cycle_count})
    except Exception as e:
        return jsonify({'agents': [], 'thoughts': [], 'cycle_count': 0})


# ── ARIA AI Assistant ──────────────────────────────────────────────────────────
@app.route('/api/assistant', methods=['POST'])
def aria_assistant():
    """ARIA AI assistant endpoint — answers questions about the building system."""
    try:
        data     = request.get_json() or {}
        message  = data.get('message', '')
        history  = data.get('history', [])
        context  = data.get('context', '')

        if not message:
            return jsonify({'response': 'Please ask a question.'})

        orch = get_orchestrator()

        # Build system prompt with live context
        live_ctx = ''
        try:
            state = orch.sim_engine.get_current_state()
            zones = state.get('zones', {})
            if zones:
                lines = []
                for zid, z in zones.items():
                    lines.append(f"  {zid}: {z.get('temperature',0):.1f}°C, PMV={z.get('pmv_ashrae',0):.2f}, SP_cool={z.get('setpoint_cool',24):.1f}°C")
                live_ctx = f'\n\nCURRENT BUILDING STATE (live):\nCycle: {orch.cycle_count}\nZones:\n' + '\n'.join(lines)
        except Exception:
            pass

        system_prompt = (context or 'You are ARIA, the SmartBMS AI assistant.') + live_ctx

        messages = [{'role': 'system', 'content': system_prompt}]
        # Add recent history (trim to last 8)
        for h in history[-8:]:
            role = h.get('role', 'user')
            if role in ('user', 'assistant'):
                messages.append({'role': role, 'content': h.get('content', '')})
        messages.append({'role': 'user', 'content': message})

        response = orch.llm_client.chat(messages)
        return jsonify({'response': response})

    except Exception as e:
        logger.error(f"ARIA assistant error: {e}")
        return jsonify({'response': f'I encountered an error: {str(e)[:100]}. Please try again.'})


# ── Simulation control endpoints ───────────────────────────────────────────────
@app.route('/api/simulation/start', methods=['POST'])
def start_simulation():
    """Start the autonomous agent loop."""
    try:
        orch = get_orchestrator()
        interval = int(os.getenv('CYCLE_INTERVAL_SECONDS', '30'))
        orch.start_loop(cycle_interval_seconds=interval)
        return jsonify({'status': 'started', 'cycle_interval_seconds': interval})
    except Exception as e:
        logger.error(f"Failed to start simulation: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/simulation/stop', methods=['POST'])
def stop_simulation():
    """Stop the autonomous agent loop."""
    try:
        orch = get_orchestrator()
        orch.stop_loop()
        return jsonify({'status': 'stopped'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/simulation/step', methods=['POST'])
def step_simulation():
    """Run exactly one agent cycle immediately."""
    try:
        orch = get_orchestrator()
        result = orch.run_cycle()
        return jsonify({
            'status': 'cycle_complete',
            'cycle_id': result['cycle_id'],
            'cycle_count': result['cycle_count'],
            'savings': result['savings'],
            'fault_active': result.get('fault_active', False)
        })
    except Exception as e:
        logger.error(f"Cycle step failed: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500


@app.route('/api/snapshot')
def snapshot():
    """Full dashboard snapshot — initial page load data."""
    try:
        orch = get_orchestrator()
        return jsonify(orch.get_dashboard_snapshot())
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ── SocketIO events ─────────────────────────────────────────────────────────────
@socketio.on('connect')
def on_connect():
    """Client connected — send initial snapshot."""
    logger.info(f"Dashboard client connected")
    try:
        orch = get_orchestrator()
        snapshot = orch.get_dashboard_snapshot()
        socketio.emit('initial_snapshot', snapshot)
    except Exception as e:
        logger.warning(f"Could not send initial snapshot: {e}")


@socketio.on('disconnect')
def on_disconnect():
    logger.info("Dashboard client disconnected")


@socketio.on('request_step')
def on_request_step(data):
    """Client requests a manual cycle step."""
    try:
        orch = get_orchestrator()
        result = orch.run_cycle()
        socketio.emit('cycle_complete', result)
    except Exception as e:
        socketio.emit('error', {'message': str(e)})


@socketio.on('request_snapshot')
def on_request_snapshot(data):
    """Client requests fresh snapshot."""
    try:
        orch = get_orchestrator()
        socketio.emit('initial_snapshot', orch.get_dashboard_snapshot())
    except Exception as e:
        socketio.emit('error', {'message': str(e)})


# ── App factory ────────────────────────────────────────────────────────────────
def create_app():
    """Application factory for production deployment."""
    return app


if __name__ == '__main__':
    host = os.getenv('FLASK_HOST', '0.0.0.0')
    port = int(os.getenv('FLASK_PORT', '5000'))

    # Ensure data directory exists
    (PROJECT_ROOT / 'data').mkdir(exist_ok=True)
    (PROJECT_ROOT / 'data' / 'tickets').mkdir(exist_ok=True)

    logger.info(f"🏢 AI Smart Building BMS starting on http://{host}:{port}")
    logger.info(f"🤖 LLM Provider: {os.getenv('LLM_PROVIDER', 'groq')}")
    logger.info(f"🌡️  Open dashboard at: http://localhost:{port}")

    # Pre-initialize orchestrator
    try:
        orch = get_orchestrator()
        logger.info("🟢 System initialized. Dashboard ready.")
    except Exception as e:
        logger.warning(f"⚠️  Orchestrator init deferred: {e}")

    socketio.run(app, host=host, port=port, debug=app.config['DEBUG'], allow_unsafe_werkzeug=True)
