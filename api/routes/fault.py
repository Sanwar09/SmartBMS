"""Fault injection API routes — hardware fault simulation and ticket management."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from flask import Blueprint, jsonify, request
import logging

logger = logging.getLogger('SmartBuilding.API.Fault')
fault_bp = Blueprint('fault', __name__)

VALID_ZONE_IDS = ['PERIMETER_ZN_1', 'PERIMETER_ZN_2', 'PERIMETER_ZN_3', 'PERIMETER_ZN_4', 'CORE_ZN']
VALID_FAULT_TYPES = ['stuck_valve', 'chiller_failure', 'sensor_drift', 'duct_leak', 'fan_degradation']


def get_orch():
    from api.app import get_orchestrator
    return get_orchestrator()


@fault_bp.route('/fault/inject', methods=['POST'])
def inject_fault():
    """
    Inject a hardware fault into the simulation.
    POST body: {"fault_type": "chiller_failure", "zone_id": "PERIMETER_ZN_3", "severity": 0.8}
    """
    try:
        data = request.get_json()
        fault_type = data.get('fault_type')
        zone_id = data.get('zone_id')
        severity = float(data.get('severity', 0.7))

        if fault_type not in VALID_FAULT_TYPES:
            return jsonify({'error': f'Invalid fault_type. Choose from: {VALID_FAULT_TYPES}'}), 400
        if zone_id not in VALID_ZONE_IDS:
            return jsonify({'error': f'Invalid zone_id. Choose from: {VALID_ZONE_IDS}'}), 400
        if not (0.1 <= severity <= 1.0):
            return jsonify({'error': 'severity must be 0.1-1.0'}), 400

        orch = get_orch()
        fault_record = orch.inject_fault(fault_type, zone_id, severity)

        logger.warning(f"⚠️  FAULT INJECTED: {fault_type} in {zone_id} (severity={severity})")
        return jsonify({'status': 'fault_injected', 'fault': fault_record})
    except Exception as e:
        logger.error(f"Fault injection error: {e}")
        return jsonify({'error': str(e)}), 500


@fault_bp.route('/fault/clear/<fault_id>', methods=['POST'])
def clear_fault(fault_id):
    """Clear a specific active fault."""
    try:
        orch = get_orch()
        orch.fault_injector.clear_fault(fault_id)
        return jsonify({'status': 'fault_cleared', 'fault_id': fault_id})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@fault_bp.route('/fault/clear-all', methods=['POST'])
def clear_all_faults():
    """Clear all active faults."""
    try:
        orch = get_orch()
        orch.fault_injector.clear_all_faults()
        return jsonify({'status': 'all_faults_cleared'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@fault_bp.route('/fault/active')
def get_active_faults():
    """Get all currently active faults."""
    try:
        orch = get_orch()
        faults = orch.fault_injector.get_active_faults()
        return jsonify({'status': 'ok', 'active_faults': faults, 'count': len(faults)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@fault_bp.route('/fault/tickets')
def get_tickets():
    """Get all maintenance tickets."""
    try:
        orch = get_orch()
        tickets = orch.maintenance_ticket_gen.get_all_tickets()
        return jsonify({'status': 'ok', 'tickets': tickets, 'count': len(tickets)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@fault_bp.route('/fault/tickets/open')
def get_open_tickets():
    """Get open (unresolved) maintenance tickets."""
    try:
        orch = get_orch()
        tickets = orch.maintenance_ticket_gen.get_open_tickets()
        return jsonify({'status': 'ok', 'tickets': tickets, 'count': len(tickets)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@fault_bp.route('/fault/tickets/<ticket_id>/close', methods=['POST'])
def close_ticket(ticket_id):
    """Close a maintenance ticket with resolution."""
    try:
        data = request.get_json()
        resolution = data.get('resolution', 'Manually resolved.')
        orch = get_orch()
        orch.maintenance_ticket_gen.close_ticket(ticket_id, resolution)
        return jsonify({'status': 'ticket_closed', 'ticket_id': ticket_id})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@fault_bp.route('/fault/types')
def get_fault_types():
    """Get available fault types with descriptions."""
    return jsonify({
        'status': 'ok',
        'fault_types': VALID_FAULT_TYPES,
        'zone_ids': VALID_ZONE_IDS,
        'descriptions': {
            'stuck_valve': 'HVAC valve stuck — zone temperature unresponsive to commands',
            'chiller_failure': 'Chiller unit failure — reduced cooling capacity across building',
            'sensor_drift': 'Temperature sensor reading offset — false telemetry data',
            'duct_leak': 'Ductwork leak — reduced airflow to zone, sluggish response',
            'fan_degradation': 'Fan motor degrading — reduced air circulation building-wide'
        }
    })
