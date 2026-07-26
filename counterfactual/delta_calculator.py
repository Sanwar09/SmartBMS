import datetime

class DeltaCalculator:
    def __init__(self, tariff_usd_kwh: float = 0.12, carbon_intensity_g_kwh: float = 400.0):
        self.tariff_usd_kwh = tariff_usd_kwh
        self.carbon_intensity_g_kwh = carbon_intensity_g_kwh
        self.history = []
        self.running_totals = {
            'kwh_saved': 0.0,
            'cost_saved_usd': 0.0,
            'co2_avoided_kg': 0.0
        }

    def compute(self, baseline_kw: float, optimized_kw: float, hours: float = 1.0) -> dict:
        power_reduction_kw = max(0.0, baseline_kw - optimized_kw)
        power_reduction_pct = (power_reduction_kw / baseline_kw * 100.0) if baseline_kw > 0 else 0.0
        
        kwh_saved = power_reduction_kw * hours
        cost_saved_usd = kwh_saved * self.tariff_usd_kwh
        co2_avoided_grams = kwh_saved * self.carbon_intensity_g_kwh
        co2_avoided_kg = co2_avoided_grams / 1000.0
        
        result = {
            'kwh_saved': float(round(kwh_saved, 2)),
            'kwh_saved_pct': float(round(power_reduction_pct, 1)),
            'cost_saved_usd': float(round(cost_saved_usd, 2)),
            'co2_avoided_grams': float(round(co2_avoided_grams, 1)),
            'co2_avoided_kg': float(round(co2_avoided_kg, 3)),
            'projected_annual_kwh': float(round(kwh_saved * 8760, 0)),
            'projected_annual_usd': float(round(cost_saved_usd * 8760, 0)),
            'projected_annual_co2_kg': float(round(co2_avoided_kg * 8760, 0)),
            'baseline_kw': float(round(baseline_kw, 1)),
            'optimized_kw': float(round(optimized_kw, 1)),
            'power_reduction_kw': float(round(power_reduction_kw, 1)),
            'power_reduction_pct': float(round(power_reduction_pct, 1)),
            'trees_equivalent': float(round(co2_avoided_kg / 0.0024, 1)),
            'timestamp': datetime.datetime.now().isoformat()
        }
        return result

    def update_history(self, delta_record: dict):
        self.history.append(delta_record)
        saved = max(0.0, delta_record.get('kwh_saved', 0.0))
        cost = max(0.0, delta_record.get('cost_saved_usd', 0.0))
        co2 = max(0.0, delta_record.get('co2_avoided_kg', 0.0))
        self.running_totals['kwh_saved'] = round(self.running_totals['kwh_saved'] + saved, 2)
        self.running_totals['cost_saved_usd'] = round(self.running_totals['cost_saved_usd'] + cost, 2)
        self.running_totals['co2_avoided_kg'] = round(self.running_totals['co2_avoided_kg'] + co2, 3)

    def get_history(self) -> list:
        return self.history

    def get_running_totals(self) -> dict:
        return self.running_totals

    def update_carbon_intensity(self, g_kwh: float):
        self.carbon_intensity_g_kwh = g_kwh
