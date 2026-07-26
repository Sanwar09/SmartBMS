import logging
try:
    from pythermalcomfort.models import pmv_ppd_ashrae
    from pythermalcomfort.utilities import v_relative
    _THERMAL_AVAILABLE = True
except ImportError:
    _THERMAL_AVAILABLE = False
    pmv_ppd_ashrae = None
    v_relative = None

logger = logging.getLogger(__name__)

class ComfortEngine:
    def calculate(self, tdb: float, tr: float, v: float, rh: float, met: float = 1.2, clo: float = 0.6) -> dict:
        try:
            if not _THERMAL_AVAILABLE:
                raise ImportError('pythermalcomfort not available')
            vr = v_relative(v=v, met=met)
            result = pmv_ppd_ashrae(tdb=tdb, tr=tr, vr=vr, rh=rh, met=met, clo=clo)
            pmv = float(result.pmv) if hasattr(result, 'pmv') else result['pmv']
            ppd = float(result.ppd) if hasattr(result, 'ppd') else result['ppd']
            
            comfort_satisfied = -0.5 <= pmv <= 0.5
            
            if pmv < -1.5: status = 'cold'
            elif pmv < -0.5: status = 'cool'
            elif pmv < -0.1: status = 'slightly_cool'
            elif pmv <= 0.1: status = 'comfortable'
            elif pmv <= 0.5: status = 'slightly_warm'
            elif pmv <= 1.5: status = 'warm'
            else: status = 'hot'
            
            recommended_delta = 0.0
            if pmv > 0.7: recommended_delta = -1.5
            elif pmv > 0.5: recommended_delta = -0.8
            elif pmv < -0.7: recommended_delta = 1.5
            elif pmv < -0.5: recommended_delta = 0.8
            
            return {
                'pmv': float(pmv),
                'ppd': float(ppd),
                'comfort_satisfied': bool(comfort_satisfied),
                'status': status,
                'recommended_delta': float(recommended_delta)
            }
        except Exception as e:
            logger.error(f"Error calculating comfort: {e}")
            return {'pmv': 0.0, 'ppd': 5.0, 'comfort_satisfied': True, 'status': 'unknown', 'recommended_delta': 0.0}

    def get_setpoint_recommendation(self, pmv: float, current_setpoint: float) -> float:
        delta = 0.0
        if pmv > 0.7:
            delta = -1.5
        elif pmv > 0.5:
            delta = -0.8
        elif pmv < -0.7:
            delta = 1.5
        elif pmv < -0.5:
            delta = 0.8
            
        new_setpoint = current_setpoint + delta
        return max(18.0, min(28.0, new_setpoint))

    def batch_calculate(self, zone_data: dict) -> dict:
        results = {}
        for zone_id, data in zone_data.items():
            temp = data.get('temp_c', 22.0)
            rh = data.get('humidity', 50)
            results[zone_id] = self.calculate(tdb=temp, tr=temp, v=0.1, rh=rh)
        return results

    def comfort_summary(self, zone_results: dict) -> str:
        comfortable_count = sum(1 for res in zone_results.values() if res['comfort_satisfied'])
        total_zones = len(zone_results)
        
        warm_zones = [zone_id for zone_id, res in zone_results.items() if res['pmv'] > 0.5]
        warm_str = f" Zone {warm_zones[0]} is warm (PMV={zone_results[warm_zones[0]]['pmv']:.1f})." if warm_zones else ""
        
        avg_ppd = sum(res['ppd'] for res in zone_results.values()) / max(1, total_zones)
        
        return f"{comfortable_count} of {total_zones} zones are comfortable.{warm_str} Average PPD: {avg_ppd:.1f}%."
