"""Audit Trail API routes — decision log and NL query interface."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from flask import Blueprint, jsonify, request
import logging

logger = logging.getLogger('SmartBuilding.API.Audit')
audit_bp = Blueprint('audit', __name__)


def get_orch():
    from api.app import get_orchestrator
    return get_orchestrator()


@audit_bp.route('/audit/decisions')
def get_decisions():
    """Get recent agent decisions from audit trail."""
    try:
        n = int(request.args.get('n', 20))
        agent = request.args.get('agent')  # optional filter

        orch = get_orch()
        if agent:
            decisions = orch.audit.get_decisions_by_agent(agent, last_n=n)
        else:
            decisions = orch.audit.get_decisions(last_n=n)

        return jsonify({'status': 'ok', 'decisions': decisions, 'count': len(decisions)})
    except Exception as e:
        logger.error(f"Audit decisions error: {e}")
        return jsonify({'error': str(e)}), 500


@audit_bp.route('/audit/cycles')
def get_cycles():
    """Get recent simulation cycles summary."""
    try:
        n = int(request.args.get('n', 20))
        orch = get_orch()
        cycles = orch.audit.get_cycle_history(last_n=n)
        return jsonify({'status': 'ok', 'cycles': cycles, 'count': len(cycles)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@audit_bp.route('/audit/query', methods=['POST'])
def query_audit():
    """
    Natural language query over the audit trail.
    POST body: {"question": "Why did you increase cooling at 2pm?"}
    """
    try:
        data = request.get_json()
        question = data.get('question', '').strip()

        if not question:
            return jsonify({'error': 'question field required'}), 400
        if len(question) > 500:
            return jsonify({'error': 'question too long (max 500 chars)'}), 400

        orch = get_orch()
        result = orch.query_audit(question)
        return jsonify({'status': 'ok', 'result': result})
    except Exception as e:
        logger.error(f"Audit query error: {e}")
        return jsonify({'error': str(e)}), 500


@audit_bp.route('/audit/stats')
def get_stats():
    """Get audit trail aggregate statistics."""
    try:
        orch = get_orch()
        stats = orch.audit.get_stats()
        return jsonify({'status': 'ok', 'stats': stats})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@audit_bp.route('/audit/faults')
def get_fault_history():
    """Get all detected faults from audit trail."""
    try:
        orch = get_orch()
        faults = orch.audit.get_fault_history()
        return jsonify({'status': 'ok', 'faults': faults, 'count': len(faults)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@audit_bp.route('/audit/thoughts')
def get_thoughts():
    """Get recent agent thought stream."""
    try:
        n = int(request.args.get('n', 20))
        orch = get_orch()
        thoughts = list(orch.agent_thought_stream)[-n:]
        return jsonify({'status': 'ok', 'thoughts': thoughts, 'count': len(thoughts)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
