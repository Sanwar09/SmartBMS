class FaultDetector:
    def __init__(self):
        self.detection_history = []
        
    def analyze(self, telemetry_history: list, commands_history: list) -> dict:
        if len(telemetry_history) < 3:
            return self._no_fault()
            
        faults_to_check = [
            self._check_chiller_failure(telemetry_history),
            self._check_stuck_valve(telemetry_history, commands_history),
            self._check_duct_leak(telemetry_history, commands_history),
            self._check_sensor_drift(telemetry_history)
        ]
        
        valid_faults = [f for f in faults_to_check if f['fault_detected']]
        
        if not valid_faults:
            result = self._no_fault()
        else:
            result = sorted(valid_faults, key=lambda x: x['confidence'], reverse=True)[0]
            
        self.detection_history.append(result)
        return result

    def _check_stuck_valve(self, telemetry_history: list, commands_history: list) -> dict:
        if len(commands_history) < 2 or len(telemetry_history) < 3:
            return self._no_fault()
            
        zones = telemetry_history[-1].get('zones', {}).keys()
        
        for zone in zones:
            recent_cmds = [cmd.get('zones', {}).get(zone, {}) for cmd in commands_history[-2:]]
            if not all(recent_cmds):
                continue
                
            if recent_cmds[-1].get('setpoint_c', 22.0) < recent_cmds[-2].get('setpoint_c', 22.0):
                temps = [t.get('zones', {}).get(zone, {}).get('temp_c', 22.0) for t in telemetry_history[-3:]]
                temp_drop = temps[0] - temps[-1]
                if temp_drop <= 0.5:
                    return {
                        'fault_detected': True,
                        'fault_type': 'stuck_valve',
                        'affected_zone': zone,
                        'confidence': 0.85,
                        'symptom': 'zone_temp_locked',
                        'evidence': [f'Setpoint decreased but temp drop was only {temp_drop:.2f}C'],
                        'recommended_action': 'Inspect VAV box and reheat valve actuator.'
                    }
        return self._no_fault()
        
    def _check_chiller_failure(self, telemetry_history: list) -> dict:
        recent = telemetry_history[-3:]
        hvac_power = recent[-1].get('hvac', {}).get('total_power_kw', 0)
        
        if hvac_power > 40:
            avg_temps = []
            for state in recent:
                zones = state.get('zones', {})
                if not zones:
                    continue
                avg = sum(z.get('temp_c', 22.0) for z in zones.values()) / len(zones)
                avg_temps.append(avg)
                
            if len(avg_temps) == 3 and avg_temps[0] < avg_temps[1] < avg_temps[2]:
                return {
                    'fault_detected': True,
                    'fault_type': 'chiller_failure',
                    'affected_zone': 'ALL',
                    'confidence': 0.90,
                    'symptom': 'cooling_capacity_loss',
                    'evidence': [f'Power usage high ({hvac_power}kW) but avg zone temps rising ({avg_temps})'],
                    'recommended_action': 'Dispatch technician to inspect main chiller unit.'
                }
        return self._no_fault()
        
    def _check_sensor_drift(self, telemetry_history: list) -> dict:
        latest = telemetry_history[-1]
        zones = latest.get('zones', {})
        if not zones:
            return self._no_fault()
            
        temps = {z: data.get('temp_c', 22.0) for z, data in zones.items()}
        for z1, t1 in temps.items():
            for z2, t2 in temps.items():
                if z1 != z2 and abs(t1 - t2) > 5.0:
                    return {
                        'fault_detected': True,
                        'fault_type': 'sensor_drift',
                        'affected_zone': z1,
                        'confidence': 0.70,
                        'symptom': 'false_temp_reading',
                        'evidence': [f'{z1} temp {t1:.1f}C differs from {z2} ({t2:.1f}C) > 5C'],
                        'recommended_action': 'Recalibrate or replace zone temperature sensor.'
                    }
        return self._no_fault()
        
    def _check_duct_leak(self, telemetry_history: list, commands_history: list) -> dict:
        if len(telemetry_history) < 3:
            return self._no_fault()
            
        zones = telemetry_history[-1].get('zones', {}).keys()
        
        for zone in zones:
            sluggish = True
            for state in telemetry_history[-3:]:
                z_state = state.get('zones', {}).get(zone, {})
                temp = z_state.get('temp_c', 22.0)
                sp = z_state.get('setpoint_c', 22.0)
                if temp - sp <= 2.5:
                    sluggish = False
                    break
                    
            if sluggish:
                return {
                    'fault_detected': True,
                    'fault_type': 'duct_leak',
                    'affected_zone': zone,
                    'confidence': 0.75,
                    'symptom': 'airflow_reduction',
                    'evidence': [f'{zone} consistently >2.5C above setpoint'],
                    'recommended_action': 'Inspect ductwork feeding the zone for leaks or blockages.'
                }
        return self._no_fault()
        
    def _no_fault(self) -> dict:
        return {
            'fault_detected': False,
            'fault_type': None,
            'affected_zone': None,
            'confidence': 0.0,
            'symptom': None,
            'evidence': [],
            'recommended_action': None
        }
        
    def get_detection_history(self) -> list:
        return list(self.detection_history)
