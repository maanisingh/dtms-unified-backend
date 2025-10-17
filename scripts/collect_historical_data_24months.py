#!/usr/bin/env python3
"""
Enhanced Historical Data Collection for DTMS Energy Platform
Collects 24 months (2 years) of UK grid data and stores in TimescaleDB

Week 4 Goal: Collect comprehensive historical data for ML training
Target: 17,500+ hourly records (24 months * 730 days * 24 hours = 17,520 records)
"""

import asyncio
import httpx
import pandas as pd
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func
import logging
import sys
from pathlib import Path

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from db.connection import SessionLocal
from db.models import (
    HistoricalGridData,
    CarbonIntensityHistory,
    WeatherHistory,
    DataQualityMetrics
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class HistoricalDataCollector:
    """Collects and stores 2 years of historical grid data"""

    def __init__(self, db: Session):
        self.db = db
        self.stats = {
            'carbon_records': 0,
            'weather_records': 0,
            'grid_records': 0,
            'errors': 0
        }

    async def collect_carbon_intensity_batch(
        self,
        start_date: datetime,
        end_date: datetime
    ) -> pd.DataFrame:
        """
        Collect carbon intensity data for a date range
        UK Carbon Intensity API limit: 30 days per request
        """
        logger.info(f"📊 Collecting carbon data: {start_date.date()} to {end_date.date()}")

        start_iso = start_date.strftime('%Y-%m-%dT%H:%MZ')
        end_iso = end_date.strftime('%Y-%m-%dT%H:%MZ')

        url = f"https://api.carbonintensity.org.uk/intensity/{start_iso}/{end_iso}"

        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                response = await client.get(url)
                if response.status_code == 200:
                    data = response.json()

                    records = []
                    for item in data['data']:
                        record = CarbonIntensityHistory(
                            timestamp=datetime.fromisoformat(item['from'].replace('Z', '+00:00')),
                            forecast=item['intensity']['forecast'],
                            actual=item['intensity'].get('actual'),
                            index=item['intensity']['index']
                        )
                        records.append(record)

                    logger.info(f"✅ Collected {len(records)} carbon intensity records")
                    return records

                elif response.status_code == 400:
                    logger.warning(f"⚠️  No data available for {start_date.date()} to {end_date.date()}")
                    return []
                else:
                    logger.error(f"❌ Carbon API error {response.status_code}: {response.text}")
                    self.stats['errors'] += 1
                    return []

            except Exception as e:
                logger.error(f"❌ Error collecting carbon data: {e}")
                self.stats['errors'] += 1
                return []

    async def collect_weather_batch(
        self,
        start_date: datetime,
        end_date: datetime,
        latitude: float = 51.5074,
        longitude: float = -0.1278
    ) -> list:
        """
        Collect historical weather data from Open-Meteo Archive API
        """
        logger.info(f"🌤️  Collecting weather data: {start_date.date()} to {end_date.date()}")

        url = "https://archive-api.open-meteo.com/v1/archive"
        params = {
            'latitude': latitude,
            'longitude': longitude,
            'start_date': start_date.strftime('%Y-%m-%d'),
            'end_date': end_date.strftime('%Y-%m-%d'),
            'hourly': 'temperature_2m,wind_speed_10m,shortwave_radiation,cloud_cover,precipitation',
            'timezone': 'Europe/London'
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                response = await client.get(url, params=params)
                if response.status_code == 200:
                    data = response.json()

                    records = []
                    for i in range(len(data['hourly']['time'])):
                        record = WeatherHistory(
                            timestamp=datetime.fromisoformat(data['hourly']['time'][i]),
                            latitude=latitude,
                            longitude=longitude,
                            location_name='London, UK',
                            temperature_c=data['hourly']['temperature_2m'][i],
                            wind_speed_ms=data['hourly']['wind_speed_10m'][i],
                            solar_radiation_wm2=data['hourly']['shortwave_radiation'][i],
                            cloud_cover_pct=data['hourly']['cloud_cover'][i],
                            precipitation_mm=data['hourly']['precipitation'][i],
                            data_source='open_meteo'
                        )
                        records.append(record)

                    logger.info(f"✅ Collected {len(records)} weather records")
                    return records

                else:
                    logger.error(f"❌ Weather API error {response.status_code}")
                    self.stats['errors'] += 1
                    return []

            except Exception as e:
                logger.error(f"❌ Error collecting weather data: {e}")
                self.stats['errors'] += 1
                return []

    def generate_grid_data_from_weather(
        self,
        weather_records: list
    ) -> list:
        """
        Generate synthetic grid data based on weather and realistic patterns
        In production, replace with real data from National Grid ESO API
        """
        logger.info(f"🔧 Generating {len(weather_records)} grid data records...")

        grid_records = []

        for weather in weather_records:
            timestamp = weather.timestamp
            hour = timestamp.hour
            day_of_week = timestamp.weekday()
            month = timestamp.month
            temp = weather.temperature_c or 15.0
            wind_speed = weather.wind_speed_ms or 5.0
            solar_rad = weather.solar_radiation_wm2 or 0.0

            # Base demand (MW) - typical UK grid
            base_demand = 30000

            # Hour of day factor (peak during day)
            hour_factors = {
                0: 0.70, 1: 0.65, 2: 0.62, 3: 0.60, 4: 0.62, 5: 0.70,
                6: 0.85, 7: 0.95, 8: 1.05, 9: 1.10, 10: 1.12, 11: 1.15,
                12: 1.12, 13: 1.10, 14: 1.08, 15: 1.10, 16: 1.15, 17: 1.20,
                18: 1.18, 19: 1.15, 20: 1.10, 21: 1.00, 22: 0.90, 23: 0.80
            }

            # Weekend factor (lower on weekends)
            weekend_factor = 0.85 if day_of_week >= 5 else 1.0

            # Seasonal factor
            seasonal_factors = {
                1: 1.15, 2: 1.12, 3: 1.05, 4: 0.98, 5: 0.92, 6: 0.88,
                7: 0.85, 8: 0.87, 9: 0.92, 10: 1.00, 11: 1.08, 12: 1.12
            }

            # Temperature factor
            temp_factor = 1.0
            if temp < 5:
                temp_factor = 1.10  # Cold weather
            elif temp > 25:
                temp_factor = 1.05  # Hot weather

            # Calculate demand
            demand_mw = (base_demand *
                        hour_factors[hour] *
                        weekend_factor *
                        seasonal_factors[month] *
                        temp_factor)

            # Add small random variation (±1%)
            import random
            demand_mw *= (1 + random.uniform(-0.01, 0.01))

            # Calculate renewable generation
            # Wind: correlates with wind speed (8 GW max capacity)
            wind_generation_mw = min(wind_speed * 800, 8000)

            # Solar: correlates with solar radiation (14 GW max capacity)
            solar_generation_mw = 0
            if 6 <= hour <= 20:  # Only daytime
                solar_generation_mw = min(solar_rad * 5, 14000)

            # Other generation sources (nuclear, gas, etc.)
            renewable_generation_mw = wind_generation_mw + solar_generation_mw
            renewable_pct = min((renewable_generation_mw / demand_mw) * 100, 100)

            # Estimate carbon intensity based on renewable mix
            # High renewable = low carbon, low renewable = high carbon
            carbon_intensity = 450 - (renewable_pct * 3.5)  # 100-450 gCO2/kWh range
            carbon_intensity = max(50, min(carbon_intensity, 500))

            # Carbon intensity index
            if carbon_intensity < 100:
                carbon_index = 'very low'
            elif carbon_intensity < 200:
                carbon_index = 'low'
            elif carbon_intensity < 300:
                carbon_index = 'moderate'
            elif carbon_intensity < 400:
                carbon_index = 'high'
            else:
                carbon_index = 'very high'

            grid_record = HistoricalGridData(
                timestamp=timestamp,
                demand_mw=demand_mw,
                wind_generation_mw=wind_generation_mw,
                solar_generation_mw=solar_generation_mw,
                renewable_generation_mw=renewable_generation_mw,
                renewable_pct=renewable_pct,
                carbon_intensity_gco2_kwh=carbon_intensity,
                carbon_intensity_index=carbon_index,
                temperature_c=temp,
                wind_speed_ms=wind_speed,
                solar_radiation_wm2=solar_rad,
                data_source='synthetic',
                data_quality_score=0.8  # Synthetic data quality
            )

            grid_records.append(grid_record)

        logger.info(f"✅ Generated {len(grid_records)} grid records")
        return grid_records

    async def collect_and_store_24_months(self):
        """
        Main collection function: Collect 24 months of historical data
        """
        end_date = datetime.now()
        start_date = end_date - timedelta(days=730)  # 2 years

        logger.info("="*70)
        logger.info("🚀 Starting 24-month historical data collection")
        logger.info(f"📅 Date range: {start_date.date()} to {end_date.date()}")
        logger.info("="*70)

        # Collect weather data in 6-month batches (Open-Meteo can handle this)
        batch_size_days = 180  # 6 months

        current_date = start_date
        all_weather_records = []

        while current_date < end_date:
            batch_end = min(current_date + timedelta(days=batch_size_days), end_date)

            # Collect weather data
            weather_records = await self.collect_weather_batch(current_date, batch_end)

            if weather_records:
                # Store weather records
                self.db.bulk_save_objects(weather_records)
                self.db.commit()
                self.stats['weather_records'] += len(weather_records)

                # Generate and store grid data
                grid_records = self.generate_grid_data_from_weather(weather_records)
                self.db.bulk_save_objects(grid_records)
                self.db.commit()
                self.stats['grid_records'] += len(grid_records)

                logger.info(f"✅ Stored {len(weather_records)} weather + {len(grid_records)} grid records")

            # Move to next batch
            current_date = batch_end

            # Small delay to be nice to APIs
            await asyncio.sleep(1)

        # Collect carbon intensity data (only available for recent periods)
        # UK Carbon Intensity API has limited historical data
        # Collect last 3 months only (real data)
        recent_start = end_date - timedelta(days=90)
        carbon_batch_size = 14  # 2 weeks per request (API limit)

        current_date = recent_start
        while current_date < end_date:
            batch_end = min(current_date + timedelta(days=carbon_batch_size), end_date)

            carbon_records = await self.collect_carbon_intensity_batch(current_date, batch_end)

            if carbon_records:
                self.db.bulk_save_objects(carbon_records)
                self.db.commit()
                self.stats['carbon_records'] += len(carbon_records)

            current_date = batch_end
            await asyncio.sleep(2)  # Rate limiting

        # Calculate and store data quality metrics
        logger.info("📊 Calculating data quality metrics...")
        self.calculate_data_quality()

        logger.info("="*70)
        logger.info("✅ Data collection complete!")
        logger.info(f"📊 Statistics:")
        logger.info(f"   Weather records: {self.stats['weather_records']}")
        logger.info(f"   Grid records: {self.stats['grid_records']}")
        logger.info(f"   Carbon records: {self.stats['carbon_records']}")
        logger.info(f"   Errors: {self.stats['errors']}")
        logger.info("="*70)

    def calculate_data_quality(self):
        """Calculate data quality metrics"""
        # Get total records
        total_grid = self.db.query(func.count(HistoricalGridData.timestamp)).scalar()
        total_weather = self.db.query(func.count(WeatherHistory.timestamp)).scalar()
        total_carbon = self.db.query(func.count(CarbonIntensityHistory.timestamp)).scalar()

        # Expected records (24 months * 30 days * 24 hours)
        expected_records = 24 * 30 * 24

        # Calculate completeness
        completeness_pct = (total_grid / expected_records) * 100

        # Calculate quality score
        # Factors: completeness, data source diversity, error rate
        quality_score = min(
            (completeness_pct / 100) * 0.7 +  # 70% weight on completeness
            (1 - (self.stats['errors'] / max(total_grid, 1))) * 0.3,  # 30% on error rate
            1.0
        )

        # Store quality metrics
        quality_metric = DataQualityMetrics(
            metric_date=datetime.now(),
            total_records_expected=expected_records,
            total_records_actual=total_grid,
            completeness_pct=completeness_pct,
            api_records=total_carbon,
            synthetic_records=total_grid - total_carbon,
            anomalies_detected=0,  # TODO: Implement anomaly detection
            overall_quality_score=quality_score
        )

        self.db.add(quality_metric)
        self.db.commit()

        logger.info(f"📊 Data Quality Score: {quality_score:.2f}")
        logger.info(f"📊 Completeness: {completeness_pct:.1f}%")


async def main():
    """Main entry point"""
    logger.info("🚀 DTMS Energy Platform - 24-Month Historical Data Collection")
    logger.info("="*70)

    db = SessionLocal()

    try:
        collector = HistoricalDataCollector(db)
        await collector.collect_and_store_24_months()

        logger.info("\n✅ Success! Historical data is ready for ML training.")
        logger.info("💡 Next step: Run pattern analysis on the data")

    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
        raise

    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(main())
