import time
from datetime import datetime

class ExecutionAgent:
    def __init__(self, simulation_engine, llm_client):
        self.sim = simulation_engine
        self.llm = llm_client

    def execute(self, arbiter_output: dict, current_state: dict) -> dict:
        start_time = time.time()
        
        # 1. Extract final_setpoints
        final_setpoints = arbiter_output['output']['final_setpoints']
        
        # 2. Save old setpoints is already handled within loop below using current_state
        
        # 3. Apply setpoints to simulation engine
        self.sim.apply_setpoints(final_setpoints)
        
        # 4. Step simulation
        new_state = self.sim.step_forward(hours=1)
        
        # 5. Compute commands_executed list
        commands_executed = []
        for zone in final_setpoints:
            old_sp = current_state['zones'][zone]['setpoint_cooling']
            new_sp = final_setpoints[zone]['cooling_sp']
            
            if new_sp < old_sp:
                action = 'increase_cooling'
            elif new_sp > old_sp:
                action = 'decrease_cooling'
            else:
                action = 'maintain'
                
            commands_executed.append({
                'zone': zone,
                'cooling_sp_old': old_sp,
                'cooling_sp_new': new_sp,
                'action': action
            })
            
        # 6. Compute energy_delta_kw
        old_power = current_state['hvac']['total_power_kw']
        new_power = new_state['hvac']['total_power_kw']
        energy_delta_kw = new_power - old_power
        
        if energy_delta_kw < -0.1:
            energy_direction = 'saved'
        elif energy_delta_kw > 0.1:
            energy_direction = 'increased'
        else:
            energy_direction = 'neutral'
            
        # 7. Generate voice response string
        voice_response = self._generate_voice_response(commands_executed, energy_delta_kw)
        
        execution_summary = f"Executed {len(commands_executed)} commands. Energy delta: {energy_delta_kw:.2f} kW."
        
        end_time = time.time()
        
        output_data = {
            'commands_executed': commands_executed,
            'new_state': new_state,
            'execution_summary': execution_summary,
            'voice_response': voice_response,
            'energy_delta_kw': energy_delta_kw,
            'energy_direction': energy_direction,
            'all_commands_successful': True
        }
        
        return {
            'agent': 'agent5_execution',
            'cycle_id': '',
            'input_summary': "Applying arbitrated setpoints.",
            'reasoning': execution_summary,
            'output': output_data,
            'confidence': 1.0,
            'processing_time_ms': int((end_time - start_time) * 1000),
            'timestamp': datetime.utcnow().isoformat()
        }

    def _generate_voice_response(self, commands: list, energy_delta: float) -> str:
        zones_adjusted = sum(1 for c in commands if c['action'] != 'maintain')
        if zones_adjusted == 0:
            return "No setpoints were changed. Energy usage remains stable."
            
        savings_text = ""
        if energy_delta < -0.1:
            savings_hr = abs(energy_delta) * 0.12  # roughly 12 cents per kwh average
            savings_text = f"Reduced building power by {abs(energy_delta):.1f} kW, saving approximately ${savings_hr:.2f} per hour."
        elif energy_delta > 0.1:
            savings_text = f"Increased building power by {energy_delta:.1f} kW to maintain comfort or pre-cool."
        else:
            savings_text = "Building power remained mostly stable."
            
        return f"Applied cooling adjustments to {zones_adjusted} zones. {savings_text}"
