"""
Alert Management Router
Rule-based alerts + ML anomaly detection
"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
from enum import Enum

router = APIRouter()

class AlertSeverity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"
    EMERGENCY = "emergency"

class AlertType(str, Enum):
    CARBON_SPIKE = "carbon_spike"
    DEMAND_SURGE = "demand_surge"
    RENEWABLE_DROP = "renewable_drop"
    PRICE_ANOMALY = "price_anomaly"
    FREQUENCY_DEVIATION = "frequency_deviation"
    GRID_STRESS = "grid_stress"
    EQUIPMENT_FAILURE = "equipment_failure"

class Alert(BaseModel):
    id: str
    timestamp: datetime
    severity: AlertSeverity
    alert_type: AlertType
    message: str
    value: float
    threshold: float
    action: str
    acknowledged: bool = False

class AlertRule(BaseModel):
    alert_type: AlertType
    threshold: float
    enabled: bool = True

@router.get("/", response_model=List[Alert])
async def get_alerts(
    severity: Optional[AlertSeverity] = None,
    acknowledged: bool = False,
    limit: int = 100
):
    """Get recent alerts"""
    from services.alert_service import get_alerts as fetch_alerts

    try:
        alerts = await fetch_alerts(severity, acknowledged, limit)
        return alerts
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/active", response_model=List[Alert])
async def get_active_alerts():
    """Get currently active alerts (not acknowledged)"""
    from services.alert_service import get_active_alerts

    try:
        alerts = await get_active_alerts()
        return alerts
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/rules", response_model=AlertRule)
async def create_alert_rule(rule: AlertRule):
    """Create new alert rule"""
    from services.alert_service import create_alert_rule as create_rule

    try:
        created = await create_rule(rule)
        return created
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/rules", response_model=List[AlertRule])
async def get_alert_rules():
    """Get all alert rules"""
    from services.alert_service import get_alert_rules as fetch_rules

    try:
        rules = await fetch_rules()
        return rules
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.put("/{alert_id}/acknowledge")
async def acknowledge_alert(alert_id: str):
    """Acknowledge an alert"""
    from services.alert_service import acknowledge_alert as ack

    try:
        result = await ack(alert_id)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/check")
async def check_alerts_now():
    """Manually trigger alert check"""
    from services.alert_service import check_alerts

    try:
        alerts = await check_alerts()
        return {
            "checked_at": datetime.now().isoformat(),
            "alerts_found": len(alerts),
            "alerts": alerts
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
