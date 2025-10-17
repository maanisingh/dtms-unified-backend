"""
Energy Data Router
Live UK grid data from public APIs (no registration needed)
"""

from fastapi import APIRouter, HTTPException, Query
from datetime import datetime
from typing import Optional

router = APIRouter()

@router.get("/live")
async def get_live_energy_data():
    """
    Get comprehensive live UK energy data
    Sources: Carbon Intensity API + Open-Meteo (both free, no keys)
    """
    from services.energy_service import get_live_energy_data as fetch_live

    try:
        data = await fetch_live()
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching live data: {str(e)}")

@router.get("/carbon")
async def get_carbon_intensity():
    """Get current UK carbon intensity"""
    from services.energy_service import get_carbon_intensity

    try:
        data = await get_carbon_intensity()
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/weather")
async def get_weather_data(lat: float = 51.5, lon: float = -0.1):
    """
    Get weather data for renewable forecasting
    Defaults to London coordinates
    """
    from services.energy_service import get_weather_data

    try:
        data = await get_weather_data(lat, lon)
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/forecast/renewable")
async def get_renewable_forecast(hours: int = Query(48, ge=1, le=168)):
    """
    Get renewable generation forecast (wind + solar)
    Uses pre-trained XGBoost models
    """
    from services.energy_service import get_renewable_forecast

    try:
        forecast = await get_renewable_forecast(hours)
        return forecast
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/generation-mix")
async def get_generation_mix():
    """Get current generation mix (coal, gas, nuclear, wind, solar, etc.)"""
    from services.energy_service import get_generation_mix

    try:
        data = await get_generation_mix()
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/historical")
async def get_historical_data(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = Query(1000, le=10000)
):
    """
    Get historical grid data
    Uses pre-loaded 2-year dataset (no external API needed)
    """
    from services.energy_service import get_historical_data

    try:
        data = await get_historical_data(start_date, end_date, limit)
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Compatibility endpoints - redirects to ML router
# These are kept for backward compatibility with older frontend versions
@router.get("/ml-demand-forecast")
async def ml_demand_forecast_compat(days: int = Query(7, ge=1, le=14)):
    """
    Backward compatibility endpoint for ML demand forecast
    Redirects to /api/ml/demand-forecast
    """
    from api.ml_forecasting import get_demand_forecast
    return await get_demand_forecast(days)

@router.get("/ml-renewable-forecast")
async def ml_renewable_forecast_compat(hours: int = Query(48, ge=1, le=168)):
    """
    Backward compatibility endpoint for ML renewable forecast
    Redirects to /api/ml/renewable-forecast
    """
    from api.ml_forecasting import get_renewable_forecast
    return await get_renewable_forecast(hours)

@router.get("/ml-price-forecast")
async def ml_price_forecast_compat(hours: int = Query(24, ge=1, le=72)):
    """
    Backward compatibility endpoint for ML price forecast
    Redirects to /api/ml/price-forecast
    """
    from api.ml_forecasting import get_price_forecast
    return await get_price_forecast(hours)

@router.get("/ai-insights")
async def get_ai_insights():
    """
    AI-powered grid optimization insights
    Week 4 Feature: Mistral 7B local AI analysis
    """
    return {
        "status": "coming_soon",
        "model": "Mistral 7B",
        "message": "AI insights powered by Mistral 7B coming in Week 4",
        "timestamp": datetime.now().isoformat(),
        "recommendations": [],
        "optimization_potential": {
            "renewable_increase": "0%",
            "cost_reduction": "£0/day",
            "carbon_reduction": "0 tonnes CO2/day"
        },
        "note": "This feature will provide real-time AI-powered recommendations for grid optimization, renewable integration, and cost reduction based on live data analysis."
    }
