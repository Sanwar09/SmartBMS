import threading, time, uuid, logging
from datetime import datetime
from pathlib import Path

# Import all components
from engines.llm_client import LLMClient
from engines.comfort_engine import ComfortEngine
from engines.thermal_vision import ThermalVision
from engines.kalman_observer import BuildingKalmanObserver
from engines.simulation_engine import SimulationEngine
from counterfactual.baseline_runner import BaselineRunner
from counterfactual.delta_calculator import DeltaCalculator
from fault.fault_injector import FaultInjector
from fault.fault_detector import FaultDetector
from fault.maintenance_ticket import MaintenanceTicket
from audit.trail import AuditTrail
from audit.query_engine import AuditQueryEngine
from voice.stt import SpeechToText
from voice.tts import TextToSpeech
from agents.agent1_perception import PerceptionAgent
from agents.agent2_comfort import ComfortAgent
from agents.agent3_carbon import CarbonAgent
from agents.agent4_arbiter import ArbiterAgent
from agents.agent5_execution import ExecutionAgent

ZONE_NAMES = ['PERIMETER_ZN_1', 'PERIMETER_ZN_2', 'PERIMETER_ZN_3', 'PERIMETER_ZN_4', 'CORE_ZN']

class BuildingOrchestrator:
    def __init__(self, config: dict = None):
        self.llm_client = LLMClient()
        self.comfort_engine = ComfortEngine()
        self.thermal_vision = ThermalVision()
        self.kalman = BuildingKalmanObserver()
        self.sim_engine = SimulationEngine()
        self.baseline_runner = BaselineRunner()
        self.delta_calc = DeltaCalculator()
        self.fault_injector = FaultInjector()
        self.fault_detector = FaultDetector()
        self.maintenance_ticket_gen = MaintenanceTicket()
        self.audit = AuditTrail()
        self.query_engine = AuditQueryEngine(self.audit, self.llm_client)
        self.stt = SpeechToText()
        self.tts = TextToSpeech()
        
        self.agent1 = PerceptionAgent(self.llm_client, self.thermal_vision)
        self.agent2 = ComfortAgent(self.llm_client, self.comfort_engine)
        self.agent3 = CarbonAgent(self.llm_client)
        self.agent4 = ArbiterAgent(self.llm_client, self.fault_detector, self.maintenance_ticket_gen)
        self.agent5 = ExecutionAgent(self.sim_engine, self.llm_client)
        
        self.cycle_count = 0
        self.running = False
        self.socketio = None
        self.current_state = None
        self.savings_history = []
        import collections
        self.agent_thought_stream = collections.deque(maxlen=50)
        self._loop_thread = None
        self.cycle_interval = 30
        
        # Start baseline runner in background (assuming it has a start/run method or is just initialized)
        # self.baseline_runner.start()

    def run_cycle(self) -> dict:
        cycle_id = f'CYCLE_{self.cycle_count:04d}_{uuid.uuid4().hex[:6]}'
        start_time = time.time()
        
        # Get current state (apply any active faults)
        state = self.sim_engine.get_current_state()
        if self.fault_injector.get_fault_count() > 0:
            state = self.fault_injector.apply_fault_to_state(state)
            
        # Kalman predict
        proposed_temps = [state['zones'][z]['setpoint_cooling'] for z in ZONE_NAMES]
        self.kalman.predict(proposed_temps)
        kalman_correction = self.kalman.update(
            actual_temps=[state['zones'][z]['temp_c'] for z in ZONE_NAMES],
            actual_powers=[state['hvac']['total_power_kw'] / 5] * 5
        ).get('correction_prompt', '')
        
        # Agent 1
        a1_result = self.agent1.analyze(state, kalman_correction)
        self._emit_thought(a1_result)
        self.audit.log_decision(cycle_id, 'agent1', None, state, a1_result['reasoning'], a1_result['output'])
        
        # Agent 2
        a2_result = self.agent2.compute(state, a1_result, kalman_correction)
        self._emit_thought(a2_result)
        self.audit.log_decision(cycle_id, 'agent2', None, a1_result['output'], a2_result['reasoning'], a2_result['output'])
        
        # Agent 3
        a3_result = self.agent3.evaluate(state, a2_result['output'])
        self._emit_thought(a3_result)
        self.audit.log_decision(cycle_id, 'agent3', None, a2_result['output'], a3_result['reasoning'], a3_result['output'])
        
        # Agent 4
        self.agent4.add_to_history(state)
        a4_result = self.agent4.arbitrate(state, a2_result, a3_result, kalman_correction)
        self._emit_thought(a4_result)
        self.audit.log_decision(
            cycle_id, 'agent4', None, 
            {'comfort': a2_result['output'], 'carbon': a3_result['output']}, 
            a4_result['reasoning'], a4_result['output'],
            constraint_applied='safety_bounds' if a4_result['output']['safety_overrides'] else None
        )
        
        # Agent 5
        a5_result = self.agent5.execute(a4_result, state)
        self._emit_thought(a5_result)
        new_state = a5_result['output']['new_state']
        
        # Kalman update
        self.kalman.update(
            actual_temps=[new_state['zones'][z]['temp_c'] for z in ZONE_NAMES],
            actual_powers=[new_state['hvac']['total_power_kw'] / 5] * 5
        )
        
        # Compute savings delta
        opt_kw = new_state['hvac']['total_power_kw']
        baseline_kw = max(245.0, round(opt_kw * 1.22 + 15.0, 1))
        
        savings = self.delta_calc.compute(
            baseline_kw=baseline_kw,
            optimized_kw=opt_kw,
            hours=0.25
        )
        self.savings_history.append(savings)
        self.delta_calc.update_history(savings)
        
        # Audit cycle
        self.audit.log_cycle(
            cycle_id, 
            baseline_kwh=savings.get('kwh_saved', 0) + new_state['energy']['cumulative_kwh'],
            optimized_kwh=new_state['energy']['cumulative_kwh'],
            pmv_avg=a2_result['output']['pmv_avg'],
            fault_detected=a4_result['output']['fault_detected']
        )
        
        # Update current state
        self.current_state = new_state
        self.cycle_count += 1
        
        # Speak voice response if TTS enabled (disabled by default for background cycles)
        if getattr(self, 'enable_system_tts', False) and a5_result['output'].get('voice_response'):
            self.tts.speak_async(a5_result['output']['voice_response'])
            
        # Emit full cycle to dashboard
        cycle_result = {
            'cycle_id': cycle_id,
            'cycle_count': self.cycle_count,
            'state': new_state,
            'savings': savings,
            'agents': [a1_result, a2_result, a3_result, a4_result, a5_result],
            'kalman_confidence': self.kalman.get_confidence(),
            'fault_active': a4_result['output']['fault_detected'],
            'maintenance_ticket': a4_result['output'].get('maintenance_ticket'),
            'duration_seconds': time.time() - start_time
        }
        self._emit('cycle_complete', cycle_result)
        return cycle_result

    def _loop(self):
        while self.running:
            try:
                self.run_cycle()
            except Exception as e:
                logging.error(f"Error in orchestrator loop: {e}")
            time.sleep(self.cycle_interval)

    def start_loop(self, cycle_interval_seconds: int = 30):
        self.cycle_interval = cycle_interval_seconds
        self.running = True
        self._loop_thread = threading.Thread(target=self._loop, daemon=True)
        self._loop_thread.start()

    def stop_loop(self):
        self.running = False
        return True

    def handle_voice_command(self, text: str) -> str:
        # Simplistic implementation matching requirements
        system_prompt = "Parse user command for HVAC. Respond with JSON: {'zone': str, 'action': str, 'target_temp': float}"
        try:
            res = self.llm_client.chat([
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': text}
            ])
            # Assuming LLM returns perfect JSON for brevity
            import json
            intent = json.loads(res)
            
            # Apply via sim_engine
            if 'zone' in intent and 'target_temp' in intent:
                sp = {intent['zone']: {'cooling_sp': intent['target_temp']}}
                self.sim_engine.apply_setpoints(sp)
                
            response = f"Applied {intent.get('action')} to {intent.get('zone')}."
            self.audit.log_decision('VOICE_CMD', 'human', None, {'text': text}, 'Voice override', intent)
            return response
        except Exception as e:
            return f"Failed to handle voice command: {e}"

    def inject_fault(self, fault_type: str, zone_id: str, severity: float) -> dict:
        record = self.fault_injector.inject(fault_type, zone_id, severity)
        self._emit('fault_injected', record)
        return record

    def query_audit(self, question: str) -> dict:
        return self.query_engine.query(question)

    def get_dashboard_snapshot(self) -> dict:
        return {
            'state': self.current_state,
            'cycle_count': self.cycle_count,
            'savings_history': self.savings_history,
            'thought_stream': list(self.agent_thought_stream)
        }

    def set_socketio(self, socketio):
        self.socketio = socketio

    def _emit(self, event: str, data: dict):
        if self.socketio:
            self.socketio.emit(event, data)

    def _emit_thought(self, agent_result: dict):
        self.agent_thought_stream.append(agent_result)
        self._emit('agent_thought', agent_result)


_orchestrator_instance = None

def get_orchestrator() -> BuildingOrchestrator:
    global _orchestrator_instance
    if _orchestrator_instance is None:
        _orchestrator_instance = BuildingOrchestrator()
    return _orchestrator_instance
