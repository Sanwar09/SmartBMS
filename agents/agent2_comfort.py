import json
import time
from datetime import datetime

class ComfortAgent:
    def __init__(self, llm_client, comfort_engine):
        self.llm = llm_client
        self.comfort_engine = comfort_engine

    def compute(self, state: dict, perception_output: dict, kalman_correction: str = '') -> dict:
        start_time = time.time()
        
        # 1. Run comfort_engine.batch_calculate
        pmv_ppd_results = self.comfort_engine.batch_calculate(state['zones'])
        
        zone_pmv_scores = {}
        zone_ppd_scores = {}
        comfort_violated_zones = []
        setpoint_demands = {}
        
        # 2. Compute setpoint demands DETERMINISTICALLY
        for zone, comfort in pmv_ppd_results.items():
            pmv = comfort['pmv']
            ppd = comfort['ppd']
            zone_pmv_scores[zone] = pmv
            zone_ppd_scores[zone] = ppd
            
            if abs(pmv) > 0.5:
                comfort_violated_zones.append(zone)
                
            current_sp = state['zones'][zone]['setpoint_cooling']
            
            # 4. For unoccupied zones (occupancy=0): relax setpoint to 26C (energy saving)
            if state['zones'][zone]['occupancy'] == 0:
                new_sp = 26.0
                reason = "Unoccupied, relaxing setpoint to 26C for energy savings."
            else:
                if pmv > 0.7:
                    new_sp = current_sp - 1.5
                    reason = "High PMV (>0.7), decreasing cooling setpoint by 1.5C."
                elif pmv > 0.5:
                    new_sp = current_sp - 0.8
                    reason = "Moderate PMV (>0.5), decreasing cooling setpoint by 0.8C."
                elif pmv < -0.7:
                    new_sp = current_sp + 1.5
                    reason = "Low PMV (<-0.7), increasing cooling setpoint by 1.5C."
                elif pmv < -0.5:
                    new_sp = current_sp + 0.8
                    reason = "Low PMV (<-0.5), increasing cooling setpoint by 0.8C."
                else:
                    new_sp = current_sp
                    reason = "PMV within acceptable range, maintaining current setpoint."
                    
            # safety bounds
            new_sp = max(18.0, min(28.0, new_sp))
            
            setpoint_demands[zone] = {
                'cooling_sp': new_sp,
                'heating_sp': state['zones'][zone]['setpoint_heating'],  # Keep heating same for now
                'reason': reason
            }
            
        # 5. Compute overall_comfort_score: 100 - average(ppd_scores)
        if zone_ppd_scores:
            avg_ppd = sum(zone_ppd_scores.values()) / len(zone_ppd_scores)
        else:
            avg_ppd = 0.0
        overall_comfort_score = 100.0 - avg_ppd
        
        if zone_pmv_scores:
            pmv_avg = sum(zone_pmv_scores.values()) / len(zone_pmv_scores)
        else:
            pmv_avg = 0.0
            
        # 3. Ask LLM for narrative + edge case handling
        system_prompt = "You are a Building Comfort AI. Generate a brief narrative about the current comfort levels and setpoint adjustments. Respond with simple text."
        user_prompt = f"""
Comfort Results (PMV/PPD):
{json.dumps(pmv_ppd_results, indent=2)}

Setpoint Demands:
{json.dumps(setpoint_demands, indent=2)}

Overall Comfort Score: {overall_comfort_score:.1f}
PMV Average: {pmv_avg:.2f}

Please provide a brief narrative (1-2 sentences) summarizing the comfort state and any significant adjustments made, noting edge case handling like unoccupied zones.
"""
        try:
            comfort_narrative = self.llm.chat([
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': user_prompt}
            ])
        except Exception as e:
            comfort_narrative = f"LLM narrative generation failed: {str(e)}"
            
        end_time = time.time()
        processing_time_ms = int((end_time - start_time) * 1000)
        
        # 6. Return AgentOutput
        output_data = {
            'zone_pmv_scores': zone_pmv_scores,
            'zone_ppd_scores': zone_ppd_scores,
            'comfort_violated_zones': comfort_violated_zones,
            'setpoint_demands': setpoint_demands,
            'overall_comfort_score': overall_comfort_score,
            'pmv_avg': pmv_avg,
            'comfort_narrative': comfort_narrative
        }
        
        return {
            'agent': 'agent2_comfort',
            'cycle_id': '', 
            'input_summary': f"Computed PMV/PPD for {len(zone_pmv_scores)} zones.",
            'reasoning': comfort_narrative,
            'output': output_data,
            'confidence': 0.9,
            'processing_time_ms': processing_time_ms,
            'timestamp': datetime.utcnow().isoformat()
        }
