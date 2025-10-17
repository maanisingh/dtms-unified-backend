"""
Energy Data Service
Fetches live UK grid data from public APIs (no registration needed)
"""

import httpx
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Optional
import logging

logger = logging.getLogger(__name__)

# Public API endpoints (free, no API keys)
CARBON_INTENSITY_API = "https://api.carbonintensity.org.uk"
OPEN_METEO_API = "https://api.open-meteo.com/v1"

async def get_live_energy_data() -> Dict:
    """
    Fetch comprehensive live UK energy data
    Combines: Carbon intensity + Weather + Generation mix
    """
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            # Fetch data in parallel
            carbon_task = fetch_carbon_intensity(client)
            weather_task = fetch_weather_data(client, 51.5, -0.1)  # London
            gen_mix_task = fetch_generation_mix(client)

            carbon_data, weather_data, gen_data = await asyncio.gather(
                carbon_task,
                weather_task,
                gen_mix_task,
                return_exceptions=True
            )

            # Calculate renewable percentage from generation mix
            renewable_pct = 0
            generation_mix = {}
            generation_mix_mw = {}
            total_demand_mw = 35000  # Mock value for UK grid demand

            if not isinstance(gen_data, Exception) and "generation_mix" in gen_data:
                generation_mix = gen_data["generation_mix"]

                # Calculate MW values from percentages
                for fuel, percentage in generation_mix.items():
                    mw_value = (percentage / 100) * total_demand_mw
                    generation_mix_mw[fuel] = {
                        "percentage": percentage,
                        "mw": round(mw_value, 0)
                    }

                # Sum up renewable sources
                renewable_pct = (
                    generation_mix.get("wind", 0) +
                    generation_mix.get("solar", 0) +
                    generation_mix.get("hydro", 0) +
                    generation_mix.get("biomass", 0)
                )

            # Transform carbon_intensity to match frontend expectations
            carbon_intensity_formatted = {}
            if not isinstance(carbon_data, Exception) and carbon_data:
                carbon_intensity_formatted = {
                    "intensity_gco2_kwh": carbon_data.get("actual", 0),
                    "intensity_index": carbon_data.get("index", "moderate")
                }

            # Combine data in the format expected by frontend
            live_data = {
                "timestamp": datetime.now().isoformat(),
                "carbon_intensity": carbon_intensity_formatted,
                "current_grid": {
                    "renewable_percentage": renewable_pct,
                    "demand_mw": total_demand_mw,
                    "total_generation_mw": total_demand_mw,  # Total generation equals demand in steady state
                    "generation_mix": generation_mix_mw  # New format with both % and MW
                },
                "weather": weather_data if not isinstance(weather_data, Exception) else {},
                "is_live_data": True,
                # Keep original format for backward compatibility
                "demand_mw": total_demand_mw,
                "renewable_pct": renewable_pct,
                "generation_mix": generation_mix  # Keep old format for compatibility
            }

            return live_data

    except Exception as e:
        logger.error(f"Error fetching live energy data: {e}")
        # Return synthetic/fallback data
        return get_synthetic_data()

async def fetch_carbon_intensity(client: httpx.AsyncClient) -> Dict:
    """Fetch UK carbon intensity from public API"""
    try:
        response = await client.get(f"{CARBON_INTENSITY_API}/intensity")
        response.raise_for_status()
        data = response.json()

        if data and "data" in data and len(data["data"]) > 0:
            intensity_data = data["data"][0]["intensity"]

            return {
                "actual": intensity_data.get("actual", 0),
                "forecast": intensity_data.get("forecast", 0),
                "index": intensity_data.get("index", "moderate")
            }
    except Exception as e:
        logger.error(f"Error fetching carbon intensity: {e}")
        return {}

async def fetch_weather_data(client: httpx.AsyncClient, lat: float, lon: float) -> Dict:
    """Fetch weather data from Open-Meteo (free, no API key)"""
    try:
        params = {
            "latitude": lat,
            "longitude": lon,
            "current_weather": "true",
            "hourly": "temperature_2m,windspeed_10m,direct_radiation"
        }

        response = await client.get(f"{OPEN_METEO_API}/forecast", params=params)
        response.raise_for_status()
        data = response.json()

        current = data.get("current_weather", {})
        hourly = data.get("hourly", {})

        # Get solar radiation from hourly data (current hour)
        solar_radiation = 0
        if "direct_radiation" in hourly and len(hourly["direct_radiation"]) > 0:
            solar_radiation = hourly["direct_radiation"][0]

        # Return data structure matching frontend expectations
        return {
            "current": {
                "temperature_c": current.get("temperature", 0),
                "wind_speed_ms": current.get("windspeed", 0),
                "solar_radiation_wm2": solar_radiation,
                "wind_direction": current.get("winddirection", 0)
            },
            "hourly": {
                "temperature": hourly.get("temperature_2m", []),
                "wind_speed": hourly.get("windspeed_10m", []),
                "solar_radiation": hourly.get("direct_radiation", [])
            }
        }

    except Exception as e:
        logger.error(f"Error fetching weather data: {e}")
        return {}

async def get_carbon_intensity() -> Dict:
    """Get current UK carbon intensity only"""
    async with httpx.AsyncClient(timeout=10.0) as client:
        return await fetch_carbon_intensity(client)

async def get_weather_data(lat: float, lon: float) -> Dict:
    """Get weather data for specific location"""
    async with httpx.AsyncClient(timeout=10.0) as client:
        return await fetch_weather_data(client, lat, lon)

async def get_renewable_forecast(hours: int = 48) -> Dict:
    """
    Get renewable generation forecast
    Uses pre-trained ML models
    """
    from ml.renewable_forecaster import forecast_renewable

    try:
        forecast = forecast_renewable(hours)
        return forecast
    except Exception as e:
        logger.error(f"Error generating renewable forecast: {e}")
        return {"error": str(e)}

async def fetch_generation_mix(client: httpx.AsyncClient) -> Dict:
    """Fetch UK generation mix from Carbon Intensity API"""
    try:
        response = await client.get(f"{CARBON_INTENSITY_API}/generation")
        response.raise_for_status()
        data = response.json()

        if data and "data" in data:
            gen_mix = data["data"].get("generationmix", [])

            mix = {}
            for source in gen_mix:
                mix[source["fuel"]] = source["perc"]

            return {
                "timestamp": datetime.now().isoformat(),
                "generation_mix": mix
            }

    except Exception as e:
        logger.error(f"Error fetching generation mix: {e}")
        return {}

async def get_generation_mix() -> Dict:
    """
    Get current UK generation mix
    From Carbon Intensity API
    """
    async with httpx.AsyncClient(timeout=10.0) as client:
        return await fetch_generation_mix(client)

async def get_historical_data(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 1000
) -> Dict:
    """
    Get historical grid data from database
    Uses pre-loaded 2-year dataset
    """
    from db.timeseries import get_historical_data as db_get_historical

    try:
        data = await db_get_historical(start_date, end_date, limit)
        return data
    except Exception as e:
        logger.error(f"Error fetching historical data: {e}")
        return {"error": str(e)}

def get_synthetic_data() -> Dict:
    """
    Generate synthetic data for demo mode
    Based on realistic patterns (no external API needed)
    """
    import random
    from datetime import datetime

    hour = datetime.now().hour

    # Realistic demand pattern (higher during day, lower at night)
    base_demand = 25000 if 6 <= hour <= 22 else 18000
    demand = base_demand + random.uniform(-2000, 2000)

    # Realistic carbon intensity
    carbon = 200 + random.uniform(-50, 100)

    # Wind varies
    wind_speed = 5 + random.uniform(-3, 8)

    # Solar (zero at night)
    solar_radiation = max(0, 500 * (1 - abs(hour - 12) / 12)) if 6 <= hour <= 18 else 0

    renewable_percentage = 30 + random.uniform(-10, 20)

    return {
        "timestamp": datetime.now().isoformat(),
        "synthetic": True,
        "carbon_intensity": {
            "intensity_gco2_kwh": carbon,
            "intensity_index": "moderate"
        },
        "current_grid": {
            "renewable_percentage": renewable_percentage,
            "demand_mw": demand
        },
        "weather": {
            "current": {
                "temperature_c": 12 + random.uniform(-5, 5),
                "wind_speed_ms": wind_speed,
                "solar_radiation_wm2": solar_radiation,
                "wind_direction": random.uniform(0, 360)
            }
        },
        "is_live_data": False,
        # Keep original format for backward compatibility
        "demand_mw": demand,
        "renewable_pct": renewable_percentage,
        "generation_mix": {
            "gas": 40 + random.uniform(-10, 10),
            "nuclear": 15 + random.uniform(-3, 3),
            "wind": 25 + random.uniform(-10, 15),
            "solar": 5 + random.uniform(-3, 7) if 6 <= hour <= 18 else 0,
            "biomass": 5 + random.uniform(-2, 2),
            "coal": 2 + random.uniform(-1, 1)
        }
    }
