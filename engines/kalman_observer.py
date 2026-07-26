import collections
from datetime import datetime
import numpy as np
from filterpy.kalman import KalmanFilter

class BuildingKalmanObserver:
    def __init__(self, n_zones: int = 5):
        self.n_zones = n_zones
        self.zone_names = ['PERIMETER_ZN_1', 'PERIMETER_ZN_2', 'PERIMETER_ZN_3', 'PERIMETER_ZN_4', 'CORE_ZN']

        dim_x = n_zones * 2
        dim_z = n_zones * 2

        self.kf = KalmanFilter(dim_x=dim_x, dim_z=dim_z)
        self.kf.F = np.eye(dim_x)
        self.kf.H = np.eye(dim_x)
        self.kf.Q = np.eye(dim_x) * 0.05
        self.kf.R = np.eye(dim_x) * 0.2
        self.kf.P = np.eye(dim_x) * 1.0
        self.kf.x = np.array([24.0, 24.0, 24.0, 24.0, 24.0, 5.0, 5.0, 5.0, 5.0, 5.0])

        self.prediction_errors = collections.deque(maxlen=30)
        self.corrections_history = collections.deque(maxlen=30)
        self.last_predicted = {z: 24.0 for z in self.zone_names}
        self.last_actual = {z: 24.0 for z in self.zone_names}
        self.last_innovation = {z: 0.0 for z in self.zone_names}
        self.last_innov_norm = 0.12

    def predict(self, proposed_temps: list) -> np.ndarray:
        for i in range(self.n_zones):
            if i < len(proposed_temps):
                self.kf.x[i] = proposed_temps[i]
                self.last_predicted[self.zone_names[i]] = float(proposed_temps[i])
        self.kf.predict()
        return self.kf.x.copy()

    def update(self, actual_temps: list, actual_powers: list) -> dict:
        z = np.array(actual_temps + actual_powers)
        prior_x = self.kf.x.copy()
        self.kf.update(z)

        innovation = z - prior_x
        temp_innov = innovation[:self.n_zones]
        innovation_norm = float(np.linalg.norm(temp_innov))
        self.prediction_errors.append(innovation_norm)
        self.last_innov_norm = innovation_norm

        for i, zone in enumerate(self.zone_names):
            if i < len(actual_temps):
                self.last_actual[zone] = float(actual_temps[i])
                self.last_innovation[zone] = float(temp_innov[i])

        corr_prompt = self._generate_correction_prompt(innovation)
        worst_idx = np.argmax(np.abs(temp_innov)) if len(temp_innov) else 0
        worst_zone = self.zone_names[worst_idx] if worst_idx < len(self.zone_names) else 'Global'

        self.corrections_history.append({
            'timestamp': datetime.now().isoformat(),
            'zone': worst_zone,
            'correction': corr_prompt,
            'norm': round(innovation_norm, 3)
        })

        return {
            'corrected_state': self.kf.x.tolist(),
            'innovation': temp_innov.tolist(),
            'innovation_norm': innovation_norm,
            'model_confidence': self.get_confidence(),
            'correction_prompt': corr_prompt,
            'prediction_errors': list(self.prediction_errors)
        }

    def get_confidence(self) -> float:
        if not self.prediction_errors:
            return 92.0
        avg_err = float(np.mean(self.prediction_errors))
        return float(max(15.0, min(100.0, 100.0 - (avg_err * 20.0))))

    def _generate_correction_prompt(self, innovation: np.ndarray) -> str:
        temp_innov = innovation[:self.n_zones]
        innovation_norm = float(np.linalg.norm(temp_innov))
        if innovation_norm < 0.3:
            return 'Kalman: Thermal predictions match sensor readings within 0.3°C threshold. Maintain current control policy.'

        temp_innovations = np.abs(temp_innov)
        worst_idx = np.argmax(temp_innovations)
        worst_zone = self.zone_names[worst_idx] if worst_idx < len(self.zone_names) else f"Zone {worst_idx}"
        error_val = temp_innov[worst_idx]

        direction = "underestimated" if error_val > 0 else "overestimated"
        adjustment = "+" if error_val > 0 else ""
        return f"Kalman correction: Thermal model {direction} cooling demand by {abs(error_val):.1f}°C in {worst_zone}. Apply {adjustment}{error_val:.1f}°C offset to next cycle setpoint recommendation."

    def state_to_dict(self) -> dict:
        result = {}
        for i, zone in enumerate(self.zone_names):
            if i < self.n_zones:
                result[zone] = {
                    'temp_c': float(self.kf.x[i]),
                    'power_kw': float(self.kf.x[i + self.n_zones])
                }
        return result

    def get_state(self) -> dict:
        """Return full Kalman observer state for API consumption."""
        errors = list(self.prediction_errors)
        norm = self.last_innov_norm if self.last_innov_norm > 0 else (float(np.mean(errors)) if errors else 0.15)
        accuracy = float(max(10.0, min(100.0, 100.0 - (norm * 15.0))))

        return {
            'predicted_temps': self.last_predicted,
            'actual_temps': self.last_actual,
            'innovation': self.last_innovation,
            'innovation_norm': round(norm, 3),
            'prediction_accuracy': round(accuracy, 1),
            'corrections': list(self.corrections_history),
            'confidence': round(self.get_confidence(), 1),
            'n_updates': len(self.prediction_errors),
        }
