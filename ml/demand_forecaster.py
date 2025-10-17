"""
Demand Forecasting Module
Uses synthetic data for demo (Prophet model integration planned for Week 4)
"""

import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List

def forecast_demand(days: int = 7) -> Dict:
    """
    Generate demand forecast for specified number of days

    Args:
        days: Number of days to forecast (1-14)

    Returns:
        Forecast data with daily predictions
    """
    now = datetime.now()
    forecast_data = []

    # Base demand pattern (MW)
    base_demand = 30000  # 30 GW average UK demand

    for day in range(days):
        forecast_date = now + timedelta(days=day)

        # Weekly pattern (lower on weekends)
        weekday = forecast_date.weekday()
        if weekday >= 5:  # Weekend
            day_factor = 0.85
        else:
            day_factor = 1.0

        # Seasonal variation
        month = forecast_date.month
        if month in [12, 1, 2]:  # Winter - higher demand
            season_factor = 1.2
        elif month in [6, 7, 8]:  # Summer - lower demand
            season_factor = 0.9
        else:
            season_factor = 1.0

        # Add some randomness
        random_factor = 1.0 + np.random.uniform(-0.05, 0.05)

        predicted_demand = base_demand * day_factor * season_factor * random_factor

        # Confidence interval
        lower_bound = predicted_demand * 0.95
        upper_bound = predicted_demand * 1.05

        forecast_data.append({
            'date': forecast_date.strftime('%Y-%m-%d'),
            'day_offset': day,
            'predicted_demand_mw': round(predicted_demand, 2),
            'lower_bound_mw': round(lower_bound, 2),
            'upper_bound_mw': round(upper_bound, 2),
            'confidence': 0.95
        })

    # Generate hourly forecast data for charts
    hourly_forecast = []
    for day_data in forecast_data:
        day_date = datetime.strptime(day_data['date'], '%Y-%m-%d')
        daily_avg = day_data['predicted_demand_mw']

        for hour in range(24):
            hour_time = day_date + timedelta(hours=hour)

            # Hourly demand pattern (realistic UK grid behavior)
            if 17 <= hour <= 20:  # Evening peak
                hour_factor = 1.15
            elif 7 <= hour <= 9:  # Morning peak
                hour_factor = 1.10
            elif 0 <= hour <= 5:  # Night valley
                hour_factor = 0.85
            else:
                hour_factor = 1.0

            hourly_demand = daily_avg * hour_factor

            hourly_forecast.append({
                'timestamp': hour_time.isoformat(),
                'hour_offset': day_data['day_offset'] * 24 + hour,
                'demand_mw': round(hourly_demand, 2),
                'confidence_lower': round(hourly_demand * 0.95, 2),
                'confidence_upper': round(hourly_demand * 1.05, 2)
            })

    # Calculate summary statistics
    avg_demand = np.mean([d['predicted_demand_mw'] for d in forecast_data])
    min_demand = min([d['predicted_demand_mw'] for d in forecast_data])
    max_demand = max([d['predicted_demand_mw'] for d in forecast_data])

    return {
        'model': 'synthetic_prophet',
        'forecast_days': days,
        'generated_at': now.isoformat(),
        'daily_forecast': forecast_data,
        'hourly_forecast': hourly_forecast,  # Added hourly data for charts
        'summary': {
            'avg_demand_mw': round(avg_demand, 2),
            'min_demand_mw': round(min_demand, 2),
            'max_demand_mw': round(max_demand, 2),
            'total_energy_mwh': round(avg_demand * 24 * days, 2)
        },
        'notes': 'Synthetic data for demo. Prophet model integration planned for Week 4.'
    }
