"""
Analytics Router
Cost savings, carbon reduction, performance metrics
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from datetime import datetime, timedelta

router = APIRouter()

@router.get("/cost-savings")
async def get_cost_savings(days: int = Query(30, ge=1, le=365)):
    """Calculate potential cost savings"""
    from services.analytics_service import calculate_cost_savings

    try:
        savings = await calculate_cost_savings(days)
        return savings
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/carbon-reduction")
async def get_carbon_reduction(days: int = Query(30, ge=1, le=365)):
    """Calculate carbon reduction opportunities"""
    from services.analytics_service import calculate_carbon_reduction

    try:
        reduction = await calculate_carbon_reduction(days)
        return reduction
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/efficiency")
async def get_efficiency_metrics():
    """Get grid efficiency metrics"""
    from services.analytics_service import get_efficiency_metrics

    try:
        metrics = await get_efficiency_metrics()
        return metrics
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/summary")
async def get_analytics_summary():
    """Get comprehensive analytics summary"""
    from services.analytics_service import get_analytics_summary

    try:
        summary = await get_analytics_summary()
        return summary
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
