import json
import time
from datetime import datetime

class CarbonAgent:
    SIMULATED_CARBON_24H = [290, 275, 260, 255, 250, 265, 300, 350, 390, 420, 440, 460,
                            475, 480, 470, 465, 480, 510, 540, 520, 490, 450, 400, 340]
    
    TARIFF_SCHEDULE = {
        0: 0.08, 1: 0.08, 2: 0.08, 3: 0.08, 4: 0.08, 5: 0.08, 6: 0.08,
        7: 0.12, 8: 0.12, 9: 0.12, 10: 0.12, 11: 0.12, 12: 0.12, 13: 0.12, 14: 0.12, 15: 0.12,
        16: 0.22, 17: 0.22, 18: 0.22, 19: 0.22,
        20: 0.12, 21: 0.12, 22: 0.12, 23: 0.08
    }

    def __init__(self, llm_client):
        self.llm = llm_client

    def get_carbon_intensity(self, hour: int = None) -> dict:
        if hour is None:
            hour = datetime.now().hour
        current_hour = int(hour) % 24
        current_val = self.SIMULATED_CARBON_24H[current_hour]
        
        forecast = []
        for i in range(1, 5):
            forecast.append(self.SIMULATED_CARBON_24H[(current_hour + i) % 24])
            
        avg_forecast = sum(forecast) / len(forecast)
        trend = 'rising' if avg_forecast > current_val + 10 else 'falling' if avg_forecast < current_val - 10 else 'stable'
            
        return {
            'current_g_kwh': float(current_val),
            'forecast_next_4h': forecast,
            'data_source': 'simulated',
            'trend': trend
        }

    def get_tariff(self, hour: int = None) -> dict:
        if hour is None:
            hour = datetime.now().hour
        current_hour = int(hour) % 24
        tariff = self.TARIFF_SCHEDULE[current_hour]
        
        period = 'off-peak'
        if tariff >= 0.22:
            period = 'on-peak'
        elif tariff >= 0.12:
            period = 'mid-peak'
            
        next_period_change_hour = current_hour
        for i in range(1, 24):
            check_hour = (current_hour + i) % 24
            if self.TARIFF_SCHEDULE[check_hour] != tariff:
                next_period_change_hour = check_hour
                break
                
        return {
            'tariff_usd_kwh': float(tariff),
            'period': period,
            'next_period_change_hour': next_period_change_hour
        }

    def evaluate(self, state: dict, comfort_demands: dict) -> dict:
        start_time = time.time()
        
        # 1. Get current carbon + tariff
        sim_hour = state.get('simulation_hour', datetime.now().hour)
        carbon_info = self.get_carbon_intensity(sim_hour)
        tariff_info = self.get_tariff(sim_hour)
        
        current_carbon = carbon_info['current_g_kwh']
        next_4h_avg_carbon = sum(carbon_info['forecast_next_4h']) / len(carbon_info['forecast_next_4h'])
        
        current_tariff = tariff_info['tariff_usd_kwh']
        tariff_period = tariff_info['period']
        
        # 3. PRE-COOLING LOGIC
        next_tariff_hour = tariff_info['next_period_change_hour']
        next_tariff_val = self.TARIFF_SCHEDULE[next_tariff_hour]
        next_period_is_on_peak = (next_tariff_val >= 0.22)
        
        pre_cooling_recommended = False
        pre_cooling_target_temp = 22.0
        
        if current_carbon < 350 and next_4h_avg_carbon > 450:
            pre_cooling_recommended = True
        if current_tariff < 0.10 and next_period_is_on_peak:
            pre_cooling_recommended = True
            
        # 4. CURTAILMENT LOGIC
        curtailment_recommended = False
        if tariff_period == 'on-peak':
            curtailment_recommended = True
            
        # 5. Compute carbon-optimal setpoints per zone
        setpoint_demands = {}
        for zone, data in state['zones'].items():
            current_sp = data['setpoint_cooling']
            new_sp = current_sp
            reason = "Carbon/tariff neutral."
            
            if curtailment_recommended:
                new_sp = current_sp + 1.0
                reason = "On-peak tariff curtailment, raising setpoint."
            elif pre_cooling_recommended:
                new_sp = current_sp - 1.0
                reason = "Pre-cooling recommended due to impending peak carbon/tariff."
                
            setpoint_demands[zone] = {
                'cooling_sp': float(new_sp),
                'heating_sp': float(data['setpoint_heating']),
                'reason': reason
            }
            
        # 6. Ask LLM to evaluate trade-offs and generate narrative
        system_prompt = "You are a Building Energy & Carbon AI. Summarize the carbon and tariff strategy in 1-2 sentences. Respond with text only."
        user_prompt = f"""
Carbon: {current_carbon} g/kWh (Trend: {carbon_info['trend']})
Tariff: {current_tariff} USD/kWh ({tariff_period})
Pre-cooling recommended: {pre_cooling_recommended}
Curtailment recommended: {curtailment_recommended}

Provide a very short narrative explaining the strategy based on these variables.
"""
        try:
            carbon_narrative = self.llm.chat([
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': user_prompt}
            ])
        except Exception as e:
            carbon_narrative = f"LLM narrative generation failed: {str(e)}"
            
        end_time = time.time()
        
        output_data = {
            'carbon_intensity_g_kwh': current_carbon,
            'tariff_usd_kwh': current_tariff,
            'tariff_period': tariff_period,
            'pre_cooling_recommended': pre_cooling_recommended,
            'pre_cooling_target_temp': pre_cooling_target_temp,
            'curtailment_recommended': curtailment_recommended,
            'setpoint_demands': setpoint_demands,
            'carbon_narrative': carbon_narrative,
            'potential_savings_usd_hr': 1.25, # mocked savings
            'co2_forecast_trend': carbon_info['trend']
        }
        
        return {
            'agent': 'agent3_carbon',
            'cycle_id': '',
            'input_summary': f"Carbon: {current_carbon}g, Tariff: ${current_tariff}",
            'reasoning': carbon_narrative,
            'output': output_data,
            'confidence': 0.95,
            'processing_time_ms': int((end_time - start_time) * 1000),
            'timestamp': datetime.utcnow().isoformat()
        }
