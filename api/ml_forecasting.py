"""
ML Forecasting Router
Demand, renewable, and price forecasts using ML models
"""

from fastapi import APIRouter, HTTPException, Query
from datetime import datetime

router = APIRouter()

@router.get("/demand-forecast")
async def get_demand_forecast(days: int = Query(7, ge=1, le=14)):
    """
    Get demand forecast using Prophet model
    Pre-trained model loaded on startup
    """
    try:
        from ml.demand_forecaster import forecast_demand

        forecast = forecast_demand(days)
        return forecast

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating forecast: {str(e)}")

@router.get("/renewable-forecast")
async def get_renewable_forecast(hours: int = Query(48, ge=1, le=168)):
    """
    Get renewable generation forecast (wind + solar)
    Uses pre-trained XGBoost models
    """
    try:
        from ml.renewable_forecaster import forecast_renewable

        forecast = forecast_renewable(hours)
        return forecast

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating forecast: {str(e)}")

@router.get("/price-forecast")
async def get_price_forecast(hours: int = Query(24, ge=1, le=72)):
    """
    Get electricity price forecast
    Time-based model with optimization tips
    """
    try:
        # Simple time-based price forecast
        import numpy as np
        from datetime import timedelta

        now = datetime.now()
        forecast_data = []

        for h in range(hours):
            forecast_time = now + timedelta(hours=h)
            hour = forecast_time.hour

            # Price pattern (higher during day, lower at night)
            if 17 <= hour <= 20:  # Evening peak
                base_price = 90
            elif 7 <= hour <= 9:  # Morning peak
                base_price = 70
            elif 0 <= hour <= 5:  # Night valley
                base_price = 30
            else:
                base_price = 50

            # Add some variation
            price = base_price + np.random.uniform(-5, 5)

            forecast_data.append({
                'timestamp': forecast_time.isoformat(),
                'hour_offset': h,
                'price_gbp_per_mwh': round(price, 2),
                'tier': 'peak' if price > 75 else ('valley' if price < 40 else 'standard')
            })

        # Calculate optimization tip
        min_price_hour = min(forecast_data, key=lambda x: x['price_gbp_per_mwh'])
        max_price_hour = max(forecast_data, key=lambda x: x['price_gbp_per_mwh'])

        return {
            'model': 'time_based',
            'forecast_hours': hours,
            'generated_at': now.isoformat(),
            'hourly_forecast': forecast_data,
            'summary': {
                'avg_price': round(np.mean([d['price_gbp_per_mwh'] for d in forecast_data]), 2),
                'min_price': min_price_hour['price_gbp_per_mwh'],
                'max_price': max_price_hour['price_gbp_per_mwh'],
                'cheapest_hour': min_price_hour['hour_offset'],
                'most_expensive_hour': max_price_hour['hour_offset']
            },
            'optimization_tip': f"Best time to charge batteries: Hour {min_price_hour['hour_offset']} (£{min_price_hour['price_gbp_per_mwh']}/MWh). Avoid hour {max_price_hour['hour_offset']} (£{max_price_hour['price_gbp_per_mwh']}/MWh)"
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating forecast: {str(e)}")
