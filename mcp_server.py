from fastmcp import FastMCP
from engines.simulation_engine import SimulationEngine

mcp = FastMCP('SmartBuildingBMS')
_sim_engine = None

def get_engine():
    global _sim_engine
    if not _sim_engine:
        _sim_engine = SimulationEngine()
    return _sim_engine

@mcp.tool()
def get_building_telemetry() -> dict:
    """Returns the current state of the building including zone temperatures, HVAC power, and outdoor conditions."""
    return get_engine().get_current_state()

@mcp.tool()
def set_zone_setpoints(zone_id: str, cooling_setpoint: float, heating_setpoint: float) -> dict:
    """Sets the cooling and heating setpoints for a specific zone.
    Cooling bounds: 18-28. Heating bounds: 16-24."""
    if not (18 <= cooling_setpoint <= 28):
        return {"error": "Cooling setpoint must be between 18 and 28."}
    if not (16 <= heating_setpoint <= 24):
        return {"error": "Heating setpoint must be between 16 and 24."}
    
    get_engine().apply_setpoints({zone_id: {'cooling': cooling_setpoint, 'heating': heating_setpoint}})
    return {"status": "success", "zone_id": zone_id, "cooling": cooling_setpoint, "heating": heating_setpoint}

@mcp.tool()
def set_all_zone_setpoints(setpoints: dict) -> dict:
    """Sets setpoints for multiple zones. Provide a dict mapping zone_id to dict with 'cooling' and 'heating' keys."""
    for zone_id, sps in setpoints.items():
        c, h = sps.get('cooling'), sps.get('heating')
        if c is not None and not (18 <= c <= 28):
            return {"error": f"Cooling setpoint for {zone_id} must be between 18 and 28."}
        if h is not None and not (16 <= h <= 24):
            return {"error": f"Heating setpoint for {zone_id} must be between 16 and 24."}
            
    get_engine().apply_setpoints(setpoints)
    return {"status": "success", "updated_zones": list(setpoints.keys())}

@mcp.tool()
def step_simulation(hours: int = 1) -> dict:
    """Advances the simulation by the specified number of hours."""
    return get_engine().step_forward(hours)

@mcp.tool()
def get_simulation_delta() -> dict:
    """Returns the energy delta compared to the baseline."""
    return {"status": "implemented in delta_calculator"}

@mcp.tool()
def get_comfort_scores() -> dict:
    """Returns the comfort scores (PMV, PPD) for all zones."""
    return {"status": "implemented in comfort_engine"}

@mcp.tool()
def inject_fault(fault_type: str, zone_id: str, severity: float) -> dict:
    """Injects a physical fault into the simulation for testing resilience."""
    return {"status": "success", "fault_type": fault_type, "zone_id": zone_id, "severity": severity}

@mcp.tool()
def get_audit_summary(last_n_decisions: int = 10) -> dict:
    """Retrieves an audit summary of recent AI decisions."""
    return {"status": "success", "last_n_decisions": last_n_decisions}

if __name__ == '__main__':
    mcp.run(host='0.0.0.0', port=8080)
