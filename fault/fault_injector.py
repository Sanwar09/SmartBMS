import threading
from datetime import datetime
import random
import copy

FAULT_TYPES = {
    'stuck_valve': {'description': 'HVAC valve stuck — zone temp unresponsive', 'effect': 'zone_temp_locked', 'severity_range': (0.3, 1.0)},
    'chiller_failure': {'description': 'Chiller failure — reduced cooling capacity', 'effect': 'cooling_capacity_loss', 'severity_range': (0.5, 1.0)},
    'sensor_drift': {'description': 'Temperature sensor reading offset', 'effect': 'false_temp_reading', 'severity_range': (0.1, 0.5)},
    'duct_leak': {'description': 'Ductwork leak — reduced airflow', 'effect': 'airflow_reduction', 'severity_range': (0.2, 0.7)},
    'fan_degradation': {'description': 'Fan motor degrading — reduced air movement', 'effect': 'pressure_drop', 'severity_range': (0.1, 0.4)}
}

class FaultInjector:
    def __init__(self):
        self._lock = threading.Lock()
        self._active_faults = {}
        self._counter = 0
        
    def inject(self, fault_type: str, zone_id: str, severity: float) -> dict:
        if fault_type not in FAULT_TYPES:
            raise ValueError(f"Unknown fault_type: {fault_type}")
        
        with self._lock:
            self._counter += 1
            fault_id = f'FLT-{datetime.now().strftime("%Y%m%d")}-{self._counter:03d}'
            
            fault_record = {
                'fault_id': fault_id,
                'fault_type': fault_type,
                'zone_id': zone_id,
                'severity': severity,
                'injected_at': datetime.now().isoformat(),
                'active': True,
                'description': FAULT_TYPES[fault_type]['description'],
                'expected_symptom': FAULT_TYPES[fault_type]['effect']
            }
            self._active_faults[fault_id] = fault_record
            return copy.deepcopy(fault_record)

    def apply_fault_to_state(self, state: dict) -> dict:
        state_copy = copy.deepcopy(state)
        with self._lock:
            for fault in self._active_faults.values():
                fault_type = fault['fault_type']
                zone = fault['zone_id']
                severity = fault['severity']
                
                if fault_type == 'stuck_valve':
                    if zone in state_copy.get('zones', {}):
                        z_state = state_copy['zones'][zone]
                        outdoor_temp = state_copy.get('environment', {}).get('outdoor_temp', 30.0)
                        z_state['temp_c'] += 0.1 * (outdoor_temp - z_state.get('temp_c', 22.0))
                elif fault_type == 'chiller_failure':
                    if 'hvac' in state_copy:
                        state_copy['hvac']['cooling_kw'] = state_copy['hvac'].get('cooling_kw', 0) * (1 - severity * 0.8)
                    if 'zones' in state_copy:
                        for z in state_copy['zones'].values():
                            z['temp_c'] = z.get('temp_c', 22.0) + (severity * 2.0)
                elif fault_type == 'sensor_drift':
                    if zone in state_copy.get('zones', {}):
                        state_copy['zones'][zone]['temp_c'] += random.uniform(-severity*5, severity*5)
                elif fault_type == 'duct_leak':
                    if zone in state_copy.get('zones', {}):
                        state_copy['zones'][zone]['temp_c'] = state_copy['zones'][zone].get('setpoint_c', 22.0) + 2.0
                elif fault_type == 'fan_degradation':
                    if 'zones' in state_copy:
                        for z in state_copy['zones'].values():
                            z['temp_c'] = z.get('setpoint_c', 22.0) + 1.5
        return state_copy

    def clear_fault(self, fault_id: str) -> bool:
        with self._lock:
            if fault_id in self._active_faults:
                del self._active_faults[fault_id]
                return True
            return False
            
    def clear_all_faults(self):
        with self._lock:
            self._active_faults.clear()
            
    def get_active_faults(self) -> list:
        with self._lock:
            return [copy.deepcopy(f) for f in self._active_faults.values()]
            
    def is_zone_faulty(self, zone_id: str) -> bool:
        with self._lock:
            return any(f['zone_id'] == zone_id for f in self._active_faults.values())
            
    def get_fault_count(self) -> int:
        with self._lock:
            return len(self._active_faults)
