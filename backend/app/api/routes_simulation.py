from fastapi import APIRouter, HTTPException
from backend.app.services.simulation_service import simulation_service
from backend.app.services.audit_service import audit_service

router = APIRouter(prefix="/api/simulation", tags=["Simulation Laboratory"])

@router.get("/scenarios")
def list_scenarios():
    """Lists all 18 reproducible simulation scenarios."""
    return simulation_service.list_scenarios()

@router.post("/run/{scenario_id}")
def run_scenario(scenario_id: str):
    """Executes a simulation scenario with real cryptographic primitives and synthetic fixtures."""
    try:
        res = simulation_service.run_scenario(scenario_id)
        audit_service.log_event(
            event_type="SIMULATION_EXECUTED",
            description=f"Executed synthetic simulation scenario {scenario_id}: {res['scenario']['title']}.",
            severity="INFO",
            actor="SIMULATION_LAB",
            details={"scenario_id": scenario_id, "is_simulated": True}
        )
        return res
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Simulation error: {e}")
