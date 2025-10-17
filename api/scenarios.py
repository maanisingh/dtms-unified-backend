"""
Scenarios Router
Save/load/compare grid scenarios
"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import uuid

router = APIRouter()

# In-memory storage for demo (use database in production)
scenarios_storage = {}

class ScenarioCreate(BaseModel):
    name: str
    description: Optional[str] = None
    parameters: dict

class Scenario(BaseModel):
    id: str
    name: str
    description: Optional[str]
    parameters: dict
    created_at: datetime
    user_id: Optional[str] = None

@router.post("/", response_model=Scenario)
async def create_scenario(scenario: ScenarioCreate):
    """Create new scenario"""
    scenario_id = str(uuid.uuid4())

    new_scenario = Scenario(
        id=scenario_id,
        name=scenario.name,
        description=scenario.description,
        parameters=scenario.parameters,
        created_at=datetime.now()
    )

    scenarios_storage[scenario_id] = new_scenario
    return new_scenario

@router.get("/", response_model=List[Scenario])
async def list_scenarios():
    """List all scenarios"""
    return list(scenarios_storage.values())

@router.get("/{scenario_id}", response_model=Scenario)
async def get_scenario(scenario_id: str):
    """Get specific scenario"""
    if scenario_id not in scenarios_storage:
        raise HTTPException(status_code=404, detail="Scenario not found")

    return scenarios_storage[scenario_id]

@router.delete("/{scenario_id}")
async def delete_scenario(scenario_id: str):
    """Delete scenario"""
    if scenario_id not in scenarios_storage:
        raise HTTPException(status_code=404, detail="Scenario not found")

    del scenarios_storage[scenario_id]
    return {"message": "Scenario deleted", "id": scenario_id}

@router.post("/{scenario_id}/compare")
async def compare_scenarios(scenario_id: str, compare_to_id: str):
    """Compare two scenarios"""
    if scenario_id not in scenarios_storage or compare_to_id not in scenarios_storage:
        raise HTTPException(status_code=404, detail="One or both scenarios not found")

    scenario1 = scenarios_storage[scenario_id]
    scenario2 = scenarios_storage[compare_to_id]

    return {
        "scenario_1": scenario1,
        "scenario_2": scenario2,
        "differences": {
            "parameters": {
                k: {
                    "scenario_1": scenario1.parameters.get(k),
                    "scenario_2": scenario2.parameters.get(k)
                }
                for k in set(scenario1.parameters.keys()) | set(scenario2.parameters.keys())
            }
        }
    }
