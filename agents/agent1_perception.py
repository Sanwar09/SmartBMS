import time
import json
from datetime import datetime

class PerceptionAgent:
    def __init__(self, llm_client, thermal_vision=None):
        self.llm = llm_client
        self.thermal_vision = thermal_vision

    def analyze(self, state: dict, kalman_correction: str = '') -> dict:
        start_time = time.time()
        
        # 1. Build zone_summary string
        zone_summaries = []
        anomalous_zones = []
        for zone, data in state['zones'].items():
            temp = data['temp_c']
            sp = data['setpoint_cooling']
            occ = data['occupancy']
            pmv = data.get('pmv', 0.0)
            zone_summaries.append(f"{zone}: {temp}°C (setpoint {sp}°C, occ={occ}, PMV={pmv:.1f})")
            
            # 2. Identify anomalous_zones locally
            if temp > sp + 2 or temp < sp - 2:
                anomalous_zones.append(zone)
                
        zone_summary_str = "\n".join(zone_summaries)
        
        # 3. Generate thermal floorplan image if thermal_vision available
        floorplan_path = None
        if self.thermal_vision:
            floorplan_path = self.thermal_vision.generate_floorplan(state)
            
        # 4. Call LLM with this system prompt
        system_prompt = "You are a Building Thermal Intelligence AI. Analyze zone telemetry and identify thermal issues. Always respond with valid JSON only."
        user_prompt = f"""
Zone Data:
{zone_summary_str}

Outdoor Conditions:
{json.dumps(state['outdoor'])}

Kalman Correction:
{kalman_correction}

Request: Provide analysis in JSON format with the following keys:
- anomalous_zones (list of strings)
- high_heat_load_zones (list of strings)
- hvac_inefficiency_detected (boolean)
- recommended_preemptive_zones (list of strings)
- thermal_analysis (string)
"""
        
        llm_output = {}
        try:
            llm_result_str = self.llm.chat([
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': user_prompt}
            ])
            # Try to parse JSON from LLM response
            start_idx = llm_result_str.find('{')
            end_idx = llm_result_str.rfind('}') + 1
            if start_idx != -1 and end_idx != 0:
                llm_output = json.loads(llm_result_str[start_idx:end_idx])
            else:
                raise ValueError("No JSON found in response")
        except Exception as e:
            # 5. If LLM call fails: use local heuristics
            heuristic_anomalous = set(anomalous_zones)
            for zone, data in state['zones'].items():
                if state['outdoor']['temp_c'] > 30:
                    heuristic_anomalous.add(zone)
                    
            llm_output = {
                'anomalous_zones': list(heuristic_anomalous),
                'high_heat_load_zones': [],
                'hvac_inefficiency_detected': False,
                'recommended_preemptive_zones': [],
                'thermal_analysis': f"LLM parsing failed, using heuristic. Error: {str(e)}"
            }

        # Ensure floorplan_path is included in output
        llm_output['floorplan_path'] = floorplan_path
        
        end_time = time.time()
        processing_time_ms = int((end_time - start_time) * 1000)
        
        # 6. Return AgentOutput with output containing all analysis results + floorplan_path
        agent_output = {
            'agent': 'agent1_perception',
            'cycle_id': '', # Assigned later by orchestrator if needed
            'input_summary': zone_summary_str,
            'reasoning': llm_output.get('thermal_analysis', ''),
            'output': llm_output,
            'confidence': 0.85, # static default confidence
            'processing_time_ms': processing_time_ms,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        return agent_output
