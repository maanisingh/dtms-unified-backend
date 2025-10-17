"""
Grid Simulation Router
Physics-based power flow simulation (PandaPower)
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, List, Optional

router = APIRouter()

class SimulationRequest(BaseModel):
    modifications: Dict
    scenario_name: Optional[str] = None

@router.post("/run")
async def run_simulation(request: SimulationRequest):
    """
    Run grid simulation with modifications
    Week 6 feature: Physics-based using PandaPower
    """
    from services.simulation_service import run_power_flow_simulation

    try:
        results = await run_power_flow_simulation(request.modifications)
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/n-minus-1")
async def run_n_minus_1_analysis():
    """
    Run N-1 contingency analysis
    Test grid stability if any single line fails
    """
    from services.simulation_service import run_n_minus_1_analysis

    try:
        results = await run_n_minus_1_analysis()
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/grid-model")
async def get_grid_model():
    """Get current grid model structure"""
    from services.simulation_service import get_grid_model

    try:
        model = await get_grid_model()
        return model
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
