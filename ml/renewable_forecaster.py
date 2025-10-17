"""
Renewable Generation Forecasting Module
Uses synthetic data for demo (XGBoost model integration planned for Week 4)
"""

import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List

def forecast_renewable(hours: int = 48) -> Dict:
    """
    Generate renewable generation forecast (wind + solar)

    Args:
        hours: Number of hours to forecast (1-168)

    Returns:
        Forecast data with hourly predictions
    """
    now = datetime.now()
    forecast_data = []

    # UK renewable capacity (approximate)
    wind_capacity_mw = 28000  # ~28 GW wind capacity
    solar_capacity_mw = 15000  # ~15 GW solar capacity

    for hour in range(hours):
        forecast_time = now + timedelta(hours=hour)
        hour_of_day = forecast_time.hour

        # Wind generation (varies but relatively constant throughout day)
        # Higher capacity factor in winter
        month = forecast_time.month
        if month in [12, 1, 2, 3]:
            wind_cf = 0.45  # Higher in winter
        else:
            wind_cf = 0.35  # Lower in summer

        wind_variation = np.random.uniform(-0.1, 0.1)
        wind_generation = wind_capacity_mw * (wind_cf + wind_variation)
        wind_generation = max(0, min(wind_capacity_mw, wind_generation))

        # Solar generation (follows sun pattern)
        if 6 <= hour_of_day <= 18:  # Daylight hours
            # Peak at noon (12)
            sun_factor = np.sin(((hour_of_day - 6) / 12) * np.pi)
            solar_cf = 0.3 * sun_factor  # Max 30% capacity factor
            solar_variation = np.random.uniform(-0.05, 0.05)
            solar_generation = solar_capacity_mw * (solar_cf + solar_variation)
        else:
            solar_generation = 0

        solar_generation = max(0, min(solar_capacity_mw, solar_generation))

        # Total renewable
        total_renewable = wind_generation + solar_generation

        forecast_data.append({
            'timestamp': forecast_time.isoformat(),
            'hour_offset': hour,
            'wind_mw': round(wind_generation, 2),
            'solar_mw': round(solar_generation, 2),
            'total_renewable_mw': round(total_renewable, 2),
            'capacity_factor': round(total_renewable / (wind_capacity_mw + solar_capacity_mw), 3)
        })

    # Calculate summary statistics
    avg_renewable = np.mean([d['total_renewable_mw'] for d in forecast_data])
    avg_wind = np.mean([d['wind_mw'] for d in forecast_data])
    avg_solar = np.mean([d['solar_mw'] for d in forecast_data])

    return {
        'model': 'synthetic_xgboost',
        'forecast_hours': hours,
        'generated_at': now.isoformat(),
        'hourly_forecast': forecast_data,
        'summary': {
            'avg_total_mw': round(avg_renewable, 2),
            'avg_wind_mw': round(avg_wind, 2),
            'avg_solar_mw': round(avg_solar, 2),
            'total_capacity_mw': wind_capacity_mw + solar_capacity_mw,
            'avg_capacity_factor': round(avg_renewable / (wind_capacity_mw + solar_capacity_mw), 3)
        },
        'notes': 'Synthetic data for demo. XGBoost model integration planned for Week 4.'
    }
