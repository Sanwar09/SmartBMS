import os
import base64
import datetime
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

class ThermalVision:
    def generate_floorplan(self, zone_data: dict, hour: int = 0, outdoor_temp: float = 25.0, output_path: str = None) -> str:
        if output_path is None:
            timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
            out_dir = r"c:\Honeywell\tmp\thermal"
            os.makedirs(out_dir, exist_ok=True)
            output_path = os.path.join(out_dir, f"floorplan_{timestamp}.png")

        fig, ax = plt.subplots(figsize=(12, 8))
        
        grid = np.zeros((3, 2))
        zones = [
            [('PERIMETER_ZN_1', 0, 0), ('PERIMETER_ZN_2', 0, 1)],
            [('CORE_ZN', 1, 0), ('CORE_ZN', 1, 1)],
            [('PERIMETER_ZN_3', 2, 0), ('PERIMETER_ZN_4', 2, 1)]
        ]
        
        for row in zones:
            for z, r, c in row:
                temp = zone_data.get(z, {}).get('temp_c', 22.0)
                grid[r, c] = temp

        cax = ax.imshow(grid, cmap='RdYlGn_r', vmin=18, vmax=30)
        cbar = fig.colorbar(cax, ax=ax)
        cbar.set_label('Temperature (C)')

        for row in zones:
            for z, r, c in row:
                data = zone_data.get(z, {})
                temp = data.get('temp_c', 22.0)
                pmv = data.get('pmv', 0.0)
                
                if pmv < -0.5: status_str = '[COLD]'
                elif -0.5 <= pmv <= 0.5: status_str = '[OK]'
                elif pmv <= 1.0: status_str = '[WARM]'
                else: status_str = '[HOT]'
                
                text = f"{z}\n{temp:.1f}C {status_str}"
                ax.text(c, r, text, ha='center', va='center', color='black', fontsize=12, fontweight='bold')

        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_title(f'Building Thermal Map — Hour {hour:02d}:00 | Outdoor: {outdoor_temp:.1f}C')
        
        plt.tight_layout()
        plt.savefig(output_path)
        plt.close(fig)
        
        return os.path.abspath(output_path)

    def encode_to_base64(self, image_path: str) -> str:
        with open(image_path, "rb") as image_file:
            encoded_string = base64.b64encode(image_file.read()).decode('utf-8')
        return encoded_string

    def generate_trend_chart(self, history: list, output_path: str = None) -> str:
        if output_path is None:
            timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
            out_dir = r"c:\Honeywell\tmp\thermal"
            os.makedirs(out_dir, exist_ok=True)
            output_path = os.path.join(out_dir, f"trend_{timestamp}.png")

        fig, ax = plt.subplots(figsize=(12, 6))
        
        hours = [state.get('simulation_hour', i) for i, state in enumerate(history)]
        
        if history:
            zone_names = history[0].get('zones', {}).keys()
            for z in zone_names:
                temps = [state.get('zones', {}).get(z, {}).get('temp_c', 22.0) for state in history]
                ax.plot(hours, temps, label=z, marker='o')

        ax.set_xlabel('Hour')
        ax.set_ylabel('Temperature (C)')
        ax.set_title('Zone Temperature Trend')
        ax.legend()
        ax.grid(True)
        
        plt.tight_layout()
        plt.savefig(output_path)
        plt.close(fig)
        
        return os.path.abspath(output_path)
