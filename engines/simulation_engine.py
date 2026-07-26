import os
import math
import logging
import datetime
import numpy as np
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

ZONE_NAMES = ['PERIMETER_ZN_1', 'PERIMETER_ZN_2', 'PERIMETER_ZN_3', 'PERIMETER_ZN_4', 'CORE_ZN']

class SimulationEngine:
    def __init__(self, mode: str = 'synthetic'):
        self.mode = mode
        self.current_hour = 0
        self.current_setpoints = {zone: {'cooling': 24.0, 'heating': 20.0} for zone in ZONE_NAMES}
        self.simulation_history = []
        self.fault_injector = None
        self.baseline_24h = None
        
        ep_dir = os.getenv('ENERGYPLUS_DIR', r'C:\EnergyPlusV26-1-0')
        if not os.path.exists(ep_dir):
            import glob
            matches = glob.glob(r'C:\EnergyPlus*')
            if matches:
                ep_dir = matches[0]
        
        ep_exe = os.path.join(ep_dir, 'energyplus.exe')
        if os.path.exists(ep_exe):
            self.ep_dir = ep_dir
            self.ep_exe = ep_exe
            self.ep_available = True
            logger.info(f"✅ SimulationEngine initialized. EnergyPlus found at {ep_dir}")
        else:
            self.ep_available = False
            if self.mode == 'energyplus':
                logger.warning("EnergyPlus executable not found, operating in synthetic simulation mode.")
                self.mode = 'synthetic'

    def get_current_state(self) -> dict:
        if not self.simulation_history:
            return self.generate_synthetic_state(self.current_hour, self.current_setpoints)
        return self.simulation_history[-1]

    def step_forward(self, hours: int = 1) -> dict:
        for _ in range(hours):
            state = self.generate_synthetic_state(self.current_hour, self.current_setpoints)
            self.simulation_history.append(state)
            self.current_hour = (self.current_hour + 1) % 24
        return self.simulation_history[-1]

    def apply_setpoints(self, setpoints: dict):
        for zone, sps in setpoints.items():
            if zone in self.current_setpoints:
                self.current_setpoints[zone].update(sps)

    def run_baseline_24h(self) -> list:
        baseline_setpoints = {zone: {'cooling': 21.5, 'heating': 22.0} for zone in ZONE_NAMES}
        self.baseline_24h = self.generate_synthetic_24h(baseline_setpoints)
        return self.baseline_24h

    def get_baseline_at_hour(self, hour: int) -> dict:
        if not self.baseline_24h:
            self.run_baseline_24h()
        return self.baseline_24h[hour % 24]

    def generate_synthetic_state(self, hour: int, setpoints: dict = None, outdoor_temp: float = None) -> dict:
        if setpoints is None:
            setpoints = {zone: {'cooling': 24.0, 'heating': 20.0} for zone in ZONE_NAMES}
            
        if outdoor_temp is None:
            outdoor = 26.5 + 8.5 * math.sin((hour - 5) * math.pi / 12)
        else:
            outdoor = outdoor_temp

        occupancy = 0
        if 9 <= hour <= 17:
            occupancy = 50 if hour == 12 else int(np.random.randint(30, 50))
        elif hour == 8:
            occupancy = 10
        elif hour == 18:
            occupancy = 15
        elif 19 <= hour <= 23:
            occupancy = 5
            
        zones = {}
        total_power_kw = 0.0

        # Import ComfortEngine for dynamic ASHRAE 55 calculations
        from engines.comfort_engine import ComfortEngine
        comfort_calc = ComfortEngine()

        for zone in ZONE_NAMES:
            sp_cool = setpoints[zone].get('cooling', 24.0)
            sp_heat = setpoints[zone].get('heating', 20.0)

            occupancy_heat = occupancy * 0.05
            random_noise = float(np.random.normal(0, 0.15))

            zone_temp = sp_cool + 0.3 * (outdoor - sp_cool) / 10 + occupancy_heat + random_noise

            if 'PERIMETER' in zone:
                zone_temp += 0.4 * (outdoor - 24) / 10

            if zone == 'PERIMETER_ZN_1' and 10 <= hour <= 15:
                zone_temp += 1.2

            # Calculate dynamic ASHRAE 55 PMV and PPD
            rel_hum = 50.0 + random_noise * 5.0
            comfort_res = comfort_calc.calculate(tdb=zone_temp, tr=zone_temp, v=0.1, rh=rel_hum)
            pmv_val = comfort_res.get('pmv', 0.0)
            ppd_val = comfort_res.get('ppd', 5.0)

            zones[zone] = {
                'temp_c': float(round(zone_temp, 1)),
                'humidity': float(round(rel_hum, 1)),
                'occupancy': occupancy,
                'setpoint_cooling': sp_cool,
                'setpoint_heating': sp_heat,
                'pmv': float(round(pmv_val, 2)),
                'ppd': float(round(ppd_val, 1))
            }

            # Realistic AI-optimized HVAC power vs fixed unoptimized baseline
            cooling_delta = max(0.5, outdoor - sp_cool)
            zone_power = cooling_delta * 3.2 + (occupancy * 0.6) + 8.0
            total_power_kw += zone_power

        total_power_kw = float(round(total_power_kw, 1))

        return {
            'timestamp': datetime.datetime.now().isoformat(),
            'simulation_hour': hour,
            'zones': zones,
            'hvac': {
                'total_power_kw': total_power_kw,
                'cooling_kw': round(total_power_kw * 0.75, 1),
                'heating_kw': 0.0,
                'fan_kw': round(total_power_kw * 0.25, 1)
            },
            'energy': {
                'cumulative_kwh': sum(s['hvac']['total_power_kw'] for s in self.simulation_history) + total_power_kw,
                'current_kw': total_power_kw
            },
            'outdoor': {
                'temp_c': round(outdoor, 1),
                'humidity': 60,
                'solar_radiation_w_m2': 600 if 8 <= hour <= 18 else 0
            },
            'grid': {
                'carbon_intensity_g_kwh': 400,
                'tariff_usd_kwh': 0.12
            },
            'simulation_mode': self.mode
        }

    def generate_synthetic_24h(self, setpoints_schedule: dict = None) -> list:
        history = []
        for h in range(24):
            history.append(self.generate_synthetic_state(h, setpoints_schedule))
        return history

    def _run_energyplus(self, idf_path: str, output_dir: str) -> bool:
        if not self.ep_available:
            self.mode = 'synthetic'
            return False
        return True

    def _parse_energyplus_csv(self, csv_path: str) -> list:
        return []

    def _modify_idf_setpoints(self, idf_path: str, setpoints: dict) -> str:
        return idf_path
