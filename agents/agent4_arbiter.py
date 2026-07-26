import time
import json
from datetime import datetime

COOLING_MIN, COOLING_MAX = 18.0, 28.0
HEATING_MIN, HEATING_MAX = 16.0, 24.0
PMV_HARD_MIN, PMV_HARD_MAX = -1.0, 1.0

ZONE_NAMES = ['PERIMETER_ZN_1', 'PERIMETER_ZN_2', 'PERIMETER_ZN_3', 'PERIMETER_ZN_4', 'CORE_ZN']

class ArbiterAgent:
    def __init__(self, llm_client, fault_detector, maintenance_ticket_gen):
        self.llm = llm_client
        self.fault_detector = fault_detector
        self.maintenance_ticket_gen = maintenance_ticket_gen
        self.telemetry_history = []
        self.commands_history = []
        self.safety_override_count = 0

    def add_to_history(self, state: dict, command: dict = None):
        self.telemetry_history.append(state)
        if len(self.telemetry_history) > 10:
            self.telemetry_history.pop(0)
            
        if command:
            self.commands_history.append(command)
            if len(self.commands_history) > 10:
                self.commands_history.pop(0)

    def arbitrate(self, state: dict, comfort_output: dict, carbon_output: dict, kalman_correction: str = '') -> dict:
        start_time = time.time()
        
        # STEP 1: Fault Detection (DETERMINISTIC)
        fault_result = self.fault_detector.analyze(self.telemetry_history, self.commands_history)
        ticket = None
        if fault_result['fault_detected']:
            ticket = self.maintenance_ticket_gen.generate(fault_result, agent_reasoning="Fault detected during arbitration check.")
            
        final_setpoints = {}
        arbitration_methods = {}
        safety_overrides = []
        
        # STEP 2: Nash Equilibrium (DETERMINISTIC per zone)
        for zone in ZONE_NAMES:
            comfort_sp = comfort_output['output']['setpoint_demands'][zone]['cooling_sp']
            carbon_sp = carbon_output['output']['setpoint_demands'][zone]['cooling_sp']
            pmv = comfort_output['output']['zone_pmv_scores'][zone]
            occupancy = state['zones'][zone]['occupancy']
            current_sp = state['zones'][zone]['setpoint_cooling']
            heating_sp = state['zones'][zone]['setpoint_heating']
            
            if abs(pmv) > 0.7 and occupancy > 0:
                nash_sp = comfort_sp  # comfort wins - people uncomfortable
                method = 'comfort_priority'
            elif carbon_output['output']['pre_cooling_recommended'] and comfort_sp <= current_sp:
                nash_sp = min(comfort_sp, carbon_sp)  # both want cooling
                method = 'pre_cooling'
            else:
                nash_sp = 0.6 * comfort_sp + 0.4 * carbon_sp  # weighted average
                method = 'weighted_average'
                
            arbitration_methods[zone] = method
            
            # STEP 3: Safety Bounds (NON-NEGOTIABLE)
            final_sp = max(COOLING_MIN, min(COOLING_MAX, nash_sp))
            if final_sp != nash_sp:
                safety_overrides.append(f'{zone}: bounded {nash_sp:.1f}→{final_sp:.1f}°C')
                self.safety_override_count += 1
                
            final_setpoints[zone] = {
                'cooling_sp': float(final_sp),
                'heating_sp': float(heating_sp)
            }
            
        # STEP 4: LLM Narrative
        system_prompt = "You are a Building Automation Arbiter. Explain the final setpoint arbitration between comfort and carbon in 2-3 sentences."
        user_prompt = f"""
Arbitration Methods: {json.dumps(arbitration_methods)}
Safety Overrides: {json.dumps(safety_overrides)}
Faults Detected: {fault_result['fault_detected']}

Please provide a concise narrative of the arbitration outcome.
"""
        try:
            arbitration_narrative = self.llm.chat([
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': user_prompt}
            ])
        except Exception as e:
            arbitration_narrative = f"LLM narrative generation failed: {str(e)}"
            
        end_time = time.time()
        
        output_data = {
            'final_setpoints': final_setpoints,
            'arbitration_methods': arbitration_methods,
            'safety_overrides': safety_overrides,
            'fault_detected': fault_result['fault_detected'],
            'fault_info': fault_result,
            'maintenance_ticket': ticket,
            'remediation_setpoints': None,
            'arbitration_narrative': arbitration_narrative,
            'safety_override_count': self.safety_override_count
        }
        
        return {
            'agent': 'agent4_arbiter',
            'cycle_id': '',
            'input_summary': "Arbitrated comfort vs carbon demands.",
            'reasoning': arbitration_narrative,
            'output': output_data,
            'confidence': 0.99,
            'processing_time_ms': int((end_time - start_time) * 1000),
            'timestamp': datetime.utcnow().isoformat()
        }
