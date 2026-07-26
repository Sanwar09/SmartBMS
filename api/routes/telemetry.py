"""Telemetry API routes — live building state data."""

import sys
import base64
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from flask import Blueprint, jsonify, request
import logging

logger = logging.getLogger('SmartBuilding.API.Telemetry')
telemetry_bp = Blueprint('telemetry', __name__)


def get_orch():
    from api.app import get_orchestrator
    return get_orchestrator()


@telemetry_bp.route('/telemetry')
def get_telemetry():
    """Get current building state for all zones."""
    try:
        orch = get_orch()
        state = orch.current_state or orch.sim_engine.get_current_state()
        return jsonify({'status': 'ok', 'data': state})
    except Exception as e:
        logger.error(f"Telemetry error: {e}")
        return jsonify({'error': str(e)}), 500


@telemetry_bp.route('/telemetry/zone/<zone_id>')
def get_zone_telemetry(zone_id):
    """Get state for a specific zone."""
    try:
        orch = get_orch()
        state = orch.current_state or orch.sim_engine.get_current_state()
        zone_data = state.get('zones', {}).get(zone_id)
        if not zone_data:
            return jsonify({'error': f'Zone {zone_id} not found'}), 404
        return jsonify({'status': 'ok', 'zone_id': zone_id, 'data': zone_data})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@telemetry_bp.route('/telemetry/thermal-image')
def get_thermal_image():
    """Get latest thermal floorplan as base64."""
    try:
        orch = get_orch()
        state = orch.current_state or orch.sim_engine.get_current_state()
        # Generate new floorplan
        path = orch.thermal_vision.generate_floorplan(
            zone_data=state['zones'],
            hour=state.get('simulation_hour', 0),
            outdoor_temp=state.get('outdoor', {}).get('temp_c', 25)
        )
        b64 = orch.thermal_vision.encode_to_base64(path)
        return jsonify({'status': 'ok', 'image_b64': b64, 'path': path})
    except Exception as e:
        logger.error(f"Thermal image error: {e}")
        return jsonify({'error': str(e)}), 500


@telemetry_bp.route('/telemetry/comfort')
def get_comfort():
    """Get current PMV/PPD comfort scores for all zones."""
    try:
        orch = get_orch()
        state = orch.current_state or orch.sim_engine.get_current_state()
        results = orch.comfort_engine.batch_calculate(state['zones'])
        summary = orch.comfort_engine.comfort_summary(results)
        return jsonify({'status': 'ok', 'comfort': results, 'summary': summary})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@telemetry_bp.route('/telemetry/setpoints', methods=['POST'])
def set_setpoints():
    """Manually override setpoints via API."""
    try:
        data = request.get_json()
        zone_id = data.get('zone_id')
        cooling_sp = float(data.get('cooling_sp', 24.0))
        heating_sp = float(data.get('heating_sp', 20.0))

        if not zone_id:
            return jsonify({'error': 'zone_id required'}), 400
        if not (18.0 <= cooling_sp <= 28.0):
            return jsonify({'error': 'cooling_sp must be 18-28\u00b0C'}), 400
        if not (16.0 <= heating_sp <= 24.0):
            return jsonify({'error': 'heating_sp must be 16-24\u00b0C'}), 400

        orch = get_orch()
        orch.sim_engine.apply_setpoints({zone_id: {'cooling': cooling_sp, 'heating': heating_sp}})
        return jsonify({
            'status': 'ok',
            'zone_id': zone_id,
            'cooling_sp': cooling_sp,
            'heating_sp': heating_sp,
            'message': f'Setpoints updated for {zone_id}'
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@telemetry_bp.route('/telemetry/history')
def get_history():
    """Get simulation history (last N states)."""
    try:
        n = int(request.args.get('n', 24))
        orch = get_orch()
        history = orch.sim_engine.simulation_history[-n:]
        return jsonify({'status': 'ok', 'count': len(history), 'history': history})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
