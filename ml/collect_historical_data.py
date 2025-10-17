"""
Historical UK Grid Data Collection Script
Collects 12 months of demand, generation, carbon intensity, and weather data
"""

import asyncio
import httpx
import pandas as pd
from datetime import datetime, timedelta
import json
from pathlib import Path

# Data storage directory
DATA_DIR = Path(__file__).parent / 'data'
DATA_DIR.mkdir(exist_ok=True)


async def collect_carbon_intensity_historical(start_date: str, end_date: str):
    """
    Collect historical carbon intensity data from UK Carbon Intensity API
    API: https://api.carbonintensity.org.uk/
    """
    print(f"📊 Collecting carbon intensity data: {start_date} to {end_date}")

    url = f"https://api.carbonintensity.org.uk/intensity/{start_date}/{end_date}"

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.get(url)
            if response.status_code == 200:
                data = response.json()
                df = pd.DataFrame(data['data'])

                # Parse and flatten the structure
                records = []
                for item in data['data']:
                    records.append({
                        'timestamp': item['from'],
                        'intensity_forecast': item['intensity']['forecast'],
                        'intensity_actual': item['intensity']['actual'],
                        'intensity_index': item['intensity']['index']
                    })

                df = pd.DataFrame(records)
                df['timestamp'] = pd.to_datetime(df['timestamp'])

                print(f"✅ Collected {len(df)} carbon intensity records")
                return df
            else:
                print(f"❌ Carbon Intensity API error: {response.status_code}")
                return pd.DataFrame()
        except Exception as e:
            print(f"❌ Error collecting carbon data: {e}")
            return pd.DataFrame()


async def collect_weather_historical(latitude: float = 51.5074, longitude: float = -0.1278, days: int = 365):
    """
    Collect historical weather data from Open-Meteo Archive API
    """
    print(f"🌤️ Collecting {days} days of weather data for London")

    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=days)

    # Use archive API for historical data
    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        'latitude': latitude,
        'longitude': longitude,
        'start_date': start_date.strftime('%Y-%m-%d'),
        'end_date': end_date.strftime('%Y-%m-%d'),
        'hourly': 'temperature_2m,wind_speed_10m,shortwave_radiation',
        'timezone': 'Europe/London'
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.get(url, params=params)
            if response.status_code == 200:
                data = response.json()

                df = pd.DataFrame({
                    'timestamp': pd.to_datetime(data['hourly']['time']),
                    'temperature_c': data['hourly']['temperature_2m'],
                    'wind_speed_ms': data['hourly']['wind_speed_10m'],
                    'solar_radiation_wm2': data['hourly']['shortwave_radiation']
                })

                print(f"✅ Collected {len(df)} weather records")
                return df
            else:
                print(f"❌ Weather API error: {response.status_code}")
                return pd.DataFrame()
        except Exception as e:
            print(f"❌ Error collecting weather data: {e}")
            return pd.DataFrame()


def generate_synthetic_demand_data(df_weather: pd.DataFrame, df_carbon: pd.DataFrame):
    """
    Generate synthetic demand data based on patterns

    In production, you would fetch from National Grid ESO API:
    https://data.nationalgrideso.com/

    For now, we create realistic synthetic data based on:
    - Time of day patterns (peak hours)
    - Day of week patterns (weekday vs weekend)
    - Seasonal patterns (summer vs winter)
    - Weather correlation (temperature affects demand)
    """
    print("🔧 Generating synthetic demand data (realistic patterns)")

    # Start with weather timestamps
    df = df_weather.copy()
    df = df.set_index('timestamp')

    # Base demand (MW)
    base_demand = 30000

    # Hour of day factor (peak during day, low at night)
    df['hour'] = df.index.hour
    hour_factors = {
        0: 0.70, 1: 0.65, 2: 0.62, 3: 0.60, 4: 0.62, 5: 0.70,
        6: 0.85, 7: 0.95, 8: 1.05, 9: 1.10, 10: 1.12, 11: 1.15,
        12: 1.12, 13: 1.10, 14: 1.08, 15: 1.10, 16: 1.15, 17: 1.20,
        18: 1.18, 19: 1.15, 20: 1.10, 21: 1.00, 22: 0.90, 23: 0.80
    }
    df['hour_factor'] = df['hour'].map(hour_factors)

    # Day of week factor (lower on weekends)
    df['day_of_week'] = df.index.dayofweek
    df['weekend_factor'] = df['day_of_week'].apply(lambda x: 0.85 if x >= 5 else 1.0)

    # Seasonal factor (higher in winter, lower in summer)
    df['month'] = df.index.month
    seasonal_factors = {
        1: 1.15, 2: 1.12, 3: 1.05, 4: 0.98, 5: 0.92, 6: 0.88,
        7: 0.85, 8: 0.87, 9: 0.92, 10: 1.00, 11: 1.08, 12: 1.12
    }
    df['seasonal_factor'] = df['month'].map(seasonal_factors)

    # Temperature correlation (extreme temps increase demand)
    df['temp_factor'] = 1.0
    df.loc[df['temperature_c'] < 5, 'temp_factor'] = 1.10  # Cold weather
    df.loc[df['temperature_c'] > 25, 'temp_factor'] = 1.05  # Hot weather

    # Calculate demand
    df['demand_mw'] = (base_demand *
                       df['hour_factor'] *
                       df['weekend_factor'] *
                       df['seasonal_factor'] *
                       df['temp_factor'])

    # Add some random noise (±2%)
    import numpy as np
    np.random.seed(42)
    noise = np.random.normal(1.0, 0.02, len(df))
    df['demand_mw'] = df['demand_mw'] * noise

    # Calculate renewable generation (wind + solar)
    # Wind generation correlates with wind speed
    df['wind_generation_mw'] = df['wind_speed_ms'] * 800  # ~8 GW max at 10 m/s
    df['wind_generation_mw'] = df['wind_generation_mw'].clip(upper=8000)

    # Solar generation correlates with solar radiation and hour
    df['solar_generation_mw'] = df['solar_radiation_wm2'] * 3  # ~3 GW max
    df.loc[(df['hour'] < 6) | (df['hour'] > 20), 'solar_generation_mw'] = 0
    df['solar_generation_mw'] = df['solar_generation_mw'].clip(upper=3000)

    # Total renewable
    df['renewable_generation_mw'] = df['wind_generation_mw'] + df['solar_generation_mw']

    # Renewable percentage
    df['renewable_pct'] = (df['renewable_generation_mw'] / df['demand_mw'] * 100).clip(upper=100)

    print(f"✅ Generated {len(df)} demand/generation records")
    print(f"   Demand range: {df['demand_mw'].min():.0f} - {df['demand_mw'].max():.0f} MW")
    print(f"   Renewable %: {df['renewable_pct'].min():.1f}% - {df['renewable_pct'].max():.1f}%")

    return df.reset_index()


async def main():
    """Collect all historical data"""
    print("="*60)
    print("🚀 DTMS Energy ML - Historical Data Collection")
    print("="*60)
    print()

    # Define time range (last 12 months)
    end_date = datetime.now()
    start_date = end_date - timedelta(days=365)

    print(f"📅 Collection period: {start_date.date()} to {end_date.date()}")
    print()

    # Collect data sources
    # 1. Carbon intensity (available for recent data only)
    start_iso = start_date.strftime('%Y-%m-%dT%H:%MZ')
    end_iso = end_date.strftime('%Y-%m-%dT%H:%MZ')

    # Note: Carbon Intensity API has limits, we'll collect last 30 days only
    recent_start = (end_date - timedelta(days=30)).strftime('%Y-%m-%dT%H:%MZ')
    df_carbon = await collect_carbon_intensity_historical(recent_start, end_iso)

    # 2. Weather data (Open-Meteo supports historical)
    df_weather = await collect_weather_historical(days=365)

    # 3. Generate synthetic demand/generation data
    if not df_weather.empty:
        df_grid = generate_synthetic_demand_data(df_weather, df_carbon)

        # Merge weather and grid data
        df_combined = df_grid

        # Save to CSV
        output_file = DATA_DIR / 'historical_grid_data_12months.csv'
        df_combined.to_csv(output_file, index=False)
        print()
        print(f"💾 Saved combined dataset: {output_file}")
        print(f"   Total records: {len(df_combined)}")
        print(f"   Columns: {', '.join(df_combined.columns)}")

        # Save carbon intensity separately (recent 30 days only)
        if not df_carbon.empty:
            carbon_file = DATA_DIR / 'carbon_intensity_recent.csv'
            df_carbon.to_csv(carbon_file, index=False)
            print(f"💾 Saved carbon data: {carbon_file}")

        # Generate summary statistics
        print()
        print("="*60)
        print("📊 DATASET SUMMARY")
        print("="*60)
        print(df_combined.describe())

        print()
        print("✅ Data collection complete!")
        print(f"   Ready for ML model training")

    else:
        print("❌ Failed to collect weather data. Cannot proceed.")


if __name__ == "__main__":
    asyncio.run(main())
