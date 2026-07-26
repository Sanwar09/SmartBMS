import threading
from engines.simulation_engine import SimulationEngine

class BaselineRunner:
    def __init__(self, sim_engine=None):
        self.sim_engine = sim_engine or SimulationEngine(mode='synthetic')
        self.baseline_data = []
        self._ready = False
        self._lock = threading.Lock()
        
        thread = threading.Thread(target=self.run_24h_baseline, daemon=True)
        thread.start()

    def run_24h_baseline(self) -> list:
        with self._lock:
            self.baseline_data = self.sim_engine.run_baseline_24h()
            self._ready = True
        return self.baseline_data

    def get_state_at_hour(self, hour: int) -> dict:
        with self._lock:
            if not self._ready or not self.baseline_data:
                return {}
            return self.baseline_data[hour % 24]

    def get_cumulative_energy_kwh(self, up_to_hour: int) -> float:
        with self._lock:
            if not self._ready or not self.baseline_data:
                return 0.0
            total = sum(state.get('energy', {}).get('current_kw', 0.0) 
                       for i, state in enumerate(self.baseline_data) if i <= up_to_hour)
            return float(total)

    def get_total_24h_energy_kwh(self) -> float:
        return self.get_cumulative_energy_kwh(23)

    def get_hourly_power_profile(self) -> list:
        with self._lock:
            if not self._ready or not self.baseline_data:
                return []
            return [state.get('energy', {}).get('current_kw', 0.0) for state in self.baseline_data]

    def is_ready(self) -> bool:
        with self._lock:
            return self._ready
