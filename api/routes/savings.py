"""Savings API routes — dual counterfactual energy delta data."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from flask import Blueprint, jsonify, request
import logging

logger = logging.getLogger('SmartBuilding.API.Savings')
savings_bp = Blueprint('savings', __name__)


def get_orch():
    from api.app import get_orchestrator
    return get_orchestrator()


@savings_bp.route('/savings')
def get_savings():
    """Get current real-time energy savings vs baseline."""
    try:
        orch = get_orch()
        totals = orch.delta_calc.get_running_totals()
        history = orch.delta_calc.get_history()

        # Get latest delta if history available
        latest = history[-1] if history else {}

        return jsonify({
            'status': 'ok',
            'latest': latest,
            'running_totals': totals,
            'history_count': len(history)
        })
    except Exception as e:
        logger.error(f"Savings error: {e}")
        return jsonify({'error': str(e)}), 500


@savings_bp.route('/savings/history')
def get_savings_history():
    """Get full savings history for charting."""
    try:
        n = int(request.args.get('n', 50))
        orch = get_orch()
        history = orch.delta_calc.get_history()[-n:]
        return jsonify({'status': 'ok', 'history': history, 'count': len(history)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@savings_bp.route('/savings/baseline-profile')
def get_baseline_profile():
    """Get 24-hour baseline power profile for comparison chart."""
    try:
        orch = get_orch()
        profile = orch.baseline_runner.get_hourly_power_profile()
        return jsonify({
            'status': 'ok',
            'profile_kw': profile,
            'total_kwh': orch.baseline_runner.get_total_24h_energy_kwh(),
            'hours': list(range(24))
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@savings_bp.route('/savings/summary')
def get_savings_summary():
    """Get human-readable savings summary for display."""
    try:
        orch = get_orch()
        totals = orch.delta_calc.get_running_totals()
        cycles = orch.cycle_count

        summary = {
            'status': 'ok',
            'cycles_completed': cycles,
            'total_kwh_saved': round(totals.get('total_kwh_saved', 0), 2),
            'total_cost_saved_usd': round(totals.get('total_cost_saved_usd', 0), 2),
            'total_co2_avoided_kg': round(totals.get('total_co2_avoided_kg', 0), 3),
            'avg_savings_pct': round(totals.get('avg_savings_pct', 0), 1),
            'projected_annual_savings_usd': round(totals.get('projected_annual_savings_usd', 0), 0),
        }
        return jsonify(summary)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
