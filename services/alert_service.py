"""
Alert Service
Rule-based alert detection + ML anomaly detection
"""

import asyncio
from datetime import datetime, timedelta
from typing import List, Optional
import logging
import uuid

logger = logging.getLogger(__name__)

# In-memory storage for demo (use database in production)
alerts_storage = []
alert_rules = [
    {
        "id": "rule_carbon_spike",
        "alert_type": "carbon_spike",
        "threshold": 300.0,  # gCO2/kWh
        "enabled": True
    },
    {
        "id": "rule_demand_surge",
        "alert_type": "demand_surge",
        "threshold": 10.0,  # % change
        "enabled": True
    },
    {
        "id": "rule_renewable_drop",
        "alert_type": "renewable_drop",
        "threshold": 20.0,  # % change
        "enabled": True
    },
    {
        "id": "rule_grid_stress",
        "alert_type": "grid_stress",
        "threshold": 95.0,  # % capacity
        "enabled": True
    }
]

async def check_alerts() -> List[dict]:
    """
    Check current grid state against alert rules
    Returns list of triggered alerts
    """
    from .energy_service import get_live_energy_data

    alerts = []

    try:
        # Get current data
        live_data = await get_live_energy_data()

        # Check each rule
        for rule in alert_rules:
            if not rule["enabled"]:
                continue

            alert = None

            if rule["alert_type"] == "carbon_spike":
                carbon = live_data.get("carbon_intensity", {}).get("actual", 0)
                if carbon > rule["threshold"]:
                    alert = {
                        "id": str(uuid.uuid4()),
                        "timestamp": datetime.now(),
                        "severity": "critical" if carbon > 400 else "warning",
                        "alert_type": "carbon_spike",
                        "message": f"Carbon intensity spike: {carbon} gCO2/kWh",
                        "value": carbon,
                        "threshold": rule["threshold"],
                        "action": "Reduce demand or delay non-critical loads",
                        "acknowledged": False
                    }

            elif rule["alert_type"] == "demand_surge":
                # Calculate demand change (need historical comparison)
                # For now, use placeholder logic
                demand_change = live_data.get("demand_change_pct", 0)
                if abs(demand_change) > rule["threshold"]:
                    alert = {
                        "id": str(uuid.uuid4()),
                        "timestamp": datetime.now(),
                        "severity": "warning",
                        "alert_type": "demand_surge",
                        "message": f"Demand changed {demand_change:+.1f}% in 15 minutes",
                        "value": demand_change,
                        "threshold": rule["threshold"],
                        "action": "Monitor grid stability",
                        "acknowledged": False
                    }

            elif rule["alert_type"] == "renewable_drop":
                # Calculate renewable generation change
                renewable_drop = live_data.get("renewable_drop_pct", 0)
                if renewable_drop > rule["threshold"]:
                    alert = {
                        "id": str(uuid.uuid4()),
                        "timestamp": datetime.now(),
                        "severity": "warning",
                        "alert_type": "renewable_drop",
                        "message": f"Renewable generation dropped {renewable_drop:.1f}%",
                        "value": renewable_drop,
                        "threshold": rule["threshold"],
                        "action": "Prepare backup generation",
                        "acknowledged": False
                    }

            elif rule["alert_type"] == "grid_stress":
                # Check grid stress (demand vs capacity)
                capacity_pct = live_data.get("capacity_percent", 0)
                if capacity_pct > rule["threshold"]:
                    alert = {
                        "id": str(uuid.uuid4()),
                        "timestamp": datetime.now(),
                        "severity": "critical",
                        "alert_type": "grid_stress",
                        "message": f"Grid at {capacity_pct:.1f}% capacity",
                        "value": capacity_pct,
                        "threshold": rule["threshold"],
                        "action": "Initiate demand response or load shedding",
                        "acknowledged": False
                    }

            if alert:
                alerts.append(alert)
                alerts_storage.append(alert)
                logger.warning(f"⚠️  ALERT: {alert['message']}")

        return alerts

    except Exception as e:
        logger.error(f"Error checking alerts: {e}")
        return []

async def get_alerts(severity=None, acknowledged=False, limit=100):
    """Get recent alerts from storage"""
    filtered = alerts_storage

    if severity:
        filtered = [a for a in filtered if a["severity"] == severity]

    filtered = [a for a in filtered if a["acknowledged"] == acknowledged]

    # Sort by timestamp descending
    filtered = sorted(filtered, key=lambda x: x["timestamp"], reverse=True)

    return filtered[:limit]

async def get_active_alerts():
    """Get alerts that haven't been acknowledged"""
    return await get_alerts(acknowledged=False)

async def create_alert_rule(rule):
    """Create new alert rule"""
    rule_dict = {
        "id": f"rule_{rule.alert_type}_{uuid.uuid4().hex[:8]}",
        **rule.dict()
    }
    alert_rules.append(rule_dict)
    return rule_dict

async def get_alert_rules():
    """Get all alert rules"""
    return alert_rules

async def acknowledge_alert(alert_id: str):
    """Acknowledge an alert"""
    for alert in alerts_storage:
        if alert["id"] == alert_id:
            alert["acknowledged"] = True
            alert["acknowledged_at"] = datetime.now()
            return {"message": "Alert acknowledged", "alert_id": alert_id}

    raise ValueError(f"Alert {alert_id} not found")

async def ml_anomaly_detection(live_data):
    """
    ML-based anomaly detection (Week 10 feature)
    For now, placeholder
    """
    # TODO: Implement Isolation Forest anomaly detection
    pass
