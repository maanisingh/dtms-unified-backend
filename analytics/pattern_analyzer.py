"""
Pattern Analysis Engine for DTMS Energy Platform
Analyzes 2 years of historical grid data to identify patterns and trends

Week 4 Goal: Extract actionable insights from historical data
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from sqlalchemy import func, extract
from sqlalchemy.orm import Session
import logging
from typing import Dict, List, Tuple

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

from db.connection import SessionLocal
from db.models import HistoricalGridData, WeatherHistory

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class GridPatternAnalyzer:
    """Analyzes historical grid data to identify patterns and trends"""

    def __init__(self, db: Session):
        self.db = db
        self.insights = {}

    def analyze_seasonal_patterns(self) -> Dict:
        """
        Analyze seasonal demand patterns across 2 years
        Returns insights about winter vs summer demand
        """
        logger.info("🍂 Analyzing seasonal patterns...")

        # Query monthly aggregates
        monthly_data = self.db.query(
            extract('month', HistoricalGridData.timestamp).label('month'),
            func.avg(HistoricalGridData.demand_mw).label('avg_demand'),
            func.max(HistoricalGridData.demand_mw).label('max_demand'),
            func.min(HistoricalGridData.demand_mw).label('min_demand'),
            func.avg(HistoricalGridData.renewable_pct).label('avg_renewable'),
            func.avg(HistoricalGridData.carbon_intensity_gco2_kwh).label('avg_carbon')
        ).group_by('month').order_by('month').all()

        months_df = pd.DataFrame([{
            'month': int(row.month),
            'avg_demand': float(row.avg_demand),
            'max_demand': float(row.max_demand),
            'min_demand': float(row.min_demand),
            'avg_renewable': float(row.avg_renewable or 0),
            'avg_carbon': float(row.avg_carbon or 0)
        } for row in monthly_data])

        # Identify peak and off-peak seasons
        peak_month = months_df.loc[months_df['avg_demand'].idxmax()]
        lowest_month = months_df.loc[months_df['avg_demand'].idxmin()]

        # Calculate seasonal factors
        winter_months = [12, 1, 2]
        summer_months = [6, 7, 8]

        winter_demand = months_df[months_df['month'].isin(winter_months)]['avg_demand'].mean()
        summer_demand = months_df[months_df['month'].isin(summer_months)]['avg_demand'].mean()

        seasonal_swing = ((winter_demand - summer_demand) / summer_demand) * 100

        insights = {
            'peak_demand_month': int(peak_month['month']),
            'peak_demand_value': float(peak_month['avg_demand']),
            'lowest_demand_month': int(lowest_month['month']),
            'lowest_demand_value': float(lowest_month['avg_demand']),
            'winter_avg_demand_mw': float(winter_demand),
            'summer_avg_demand_mw': float(summer_demand),
            'seasonal_swing_pct': float(seasonal_swing),
            'monthly_breakdown': months_df.to_dict(orient='records')
        }

        logger.info(f"✅ Seasonal analysis complete")
        logger.info(f"   Peak month: {insights['peak_demand_month']} ({insights['peak_demand_value']:.0f} MW)")
        logger.info(f"   Seasonal swing: {insights['seasonal_swing_pct']:.1f}%")

        return insights

    def analyze_peak_hours(self) -> Dict:
        """
        Identify peak demand hours across the day
        Useful for demand response and load shifting strategies
        """
        logger.info("⏰ Analyzing peak hours...")

        # Query hourly aggregates
        hourly_data = self.db.query(
            extract('hour', HistoricalGridData.timestamp).label('hour'),
            func.avg(HistoricalGridData.demand_mw).label('avg_demand'),
            func.max(HistoricalGridData.demand_mw).label('max_demand'),
            func.avg(HistoricalGridData.renewable_pct).label('avg_renewable'),
            func.avg(HistoricalGridData.carbon_intensity_gco2_kwh).label('avg_carbon')
        ).group_by('hour').order_by('hour').all()

        hours_df = pd.DataFrame([{
            'hour': int(row.hour),
            'avg_demand': float(row.avg_demand),
            'max_demand': float(row.max_demand),
            'avg_renewable': float(row.avg_renewable or 0),
            'avg_carbon': float(row.avg_carbon or 0)
        } for row in hourly_data])

        # Identify peak hours (top 6 hours)
        peak_hours = hours_df.nlargest(6, 'avg_demand')['hour'].tolist()
        off_peak_hours = hours_df.nsmallest(6, 'avg_demand')['hour'].tolist()

        # Identify evening peak (typically 17:00-20:00)
        evening_peak = hours_df[(hours_df['hour'] >= 17) & (hours_df['hour'] <= 20)]
        evening_peak_avg = evening_peak['avg_demand'].mean()

        # Morning peak (typically 7:00-9:00)
        morning_peak = hours_df[(hours_df['hour'] >= 7) & (hours_df['hour'] <= 9)]
        morning_peak_avg = morning_peak['avg_demand'].mean()

        insights = {
            'peak_hours': [int(h) for h in peak_hours],
            'off_peak_hours': [int(h) for h in off_peak_hours],
            'evening_peak_avg_mw': float(evening_peak_avg),
            'morning_peak_avg_mw': float(morning_peak_avg),
            'hourly_breakdown': hours_df.to_dict(orient='records')
        }

        logger.info(f"✅ Peak hours analysis complete")
        logger.info(f"   Peak hours: {insights['peak_hours']}")
        logger.info(f"   Evening peak: {insights['evening_peak_avg_mw']:.0f} MW")

        return insights

    def analyze_weekday_weekend_patterns(self) -> Dict:
        """
        Compare weekday vs weekend demand patterns
        """
        logger.info("📅 Analyzing weekday vs weekend patterns...")

        # Query by day of week
        dow_data = self.db.query(
            extract('dow', HistoricalGridData.timestamp).label('day_of_week'),
            func.avg(HistoricalGridData.demand_mw).label('avg_demand'),
            func.avg(HistoricalGridData.renewable_pct).label('avg_renewable'),
            func.avg(HistoricalGridData.carbon_intensity_gco2_kwh).label('avg_carbon')
        ).group_by('day_of_week').order_by('day_of_week').all()

        dow_df = pd.DataFrame([{
            'day_of_week': int(row.day_of_week),
            'day_name': ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'][int(row.day_of_week)],
            'avg_demand': float(row.avg_demand),
            'avg_renewable': float(row.avg_renewable or 0),
            'avg_carbon': float(row.avg_carbon or 0)
        } for row in dow_data])

        # Weekday vs weekend
        weekday_avg = dow_df[dow_df['day_of_week'].isin([0,1,2,3,4])]['avg_demand'].mean()
        weekend_avg = dow_df[dow_df['day_of_week'].isin([5,6])]['avg_demand'].mean()

        weekend_reduction_pct = ((weekday_avg - weekend_avg) / weekday_avg) * 100

        insights = {
            'weekday_avg_demand_mw': float(weekday_avg),
            'weekend_avg_demand_mw': float(weekend_avg),
            'weekend_reduction_pct': float(weekend_reduction_pct),
            'daily_breakdown': dow_df.to_dict(orient='records')
        }

        logger.info(f"✅ Weekday/weekend analysis complete")
        logger.info(f"   Weekday avg: {insights['weekday_avg_demand_mw']:.0f} MW")
        logger.info(f"   Weekend reduction: {insights['weekend_reduction_pct']:.1f}%")

        return insights

    def analyze_renewable_trends(self) -> Dict:
        """
        Analyze renewable energy penetration trends over 2 years
        """
        logger.info("🌱 Analyzing renewable energy trends...")

        # Monthly renewable trends
        monthly_renewable = self.db.query(
            extract('year', HistoricalGridData.timestamp).label('year'),
            extract('month', HistoricalGridData.timestamp).label('month'),
            func.avg(HistoricalGridData.renewable_pct).label('avg_renewable'),
            func.avg(HistoricalGridData.wind_generation_mw).label('avg_wind'),
            func.avg(HistoricalGridData.solar_generation_mw).label('avg_solar')
        ).group_by('year', 'month').order_by('year', 'month').all()

        renewable_df = pd.DataFrame([{
            'year': int(row.year),
            'month': int(row.month),
            'avg_renewable_pct': float(row.avg_renewable or 0),
            'avg_wind_mw': float(row.avg_wind or 0),
            'avg_solar_mw': float(row.avg_solar or 0)
        } for row in monthly_renewable])

        # Calculate trend (linear regression)
        if len(renewable_df) > 1:
            x = np.arange(len(renewable_df))
            y = renewable_df['avg_renewable_pct'].values
            trend = np.polyfit(x, y, 1)[0]  # Slope
        else:
            trend = 0

        # Best and worst renewable months
        best_month = renewable_df.loc[renewable_df['avg_renewable_pct'].idxmax()]
        worst_month = renewable_df.loc[renewable_df['avg_renewable_pct'].idxmin()]

        insights = {
            'overall_trend_pct_per_month': float(trend),
            'best_renewable_month': f"{int(best_month['year'])}-{int(best_month['month']):02d}",
            'best_renewable_pct': float(best_month['avg_renewable_pct']),
            'worst_renewable_month': f"{int(worst_month['year'])}-{int(worst_month['month']):02d}",
            'worst_renewable_pct': float(worst_month['avg_renewable_pct']),
            'monthly_trends': renewable_df.to_dict(orient='records')
        }

        logger.info(f"✅ Renewable trends analysis complete")
        logger.info(f"   Trend: {insights['overall_trend_pct_per_month']:.2f}% per month")
        logger.info(f"   Best month: {insights['best_renewable_month']} ({insights['best_renewable_pct']:.1f}%)")

        return insights

    def analyze_carbon_intensity_patterns(self) -> Dict:
        """
        Analyze carbon intensity patterns and correlations
        """
        logger.info("🔥 Analyzing carbon intensity patterns...")

        # Query carbon intensity data
        carbon_data = self.db.query(
            extract('hour', HistoricalGridData.timestamp).label('hour'),
            func.avg(HistoricalGridData.carbon_intensity_gco2_kwh).label('avg_carbon'),
            func.avg(HistoricalGridData.renewable_pct).label('avg_renewable')
        ).group_by('hour').order_by('hour').all()

        carbon_df = pd.DataFrame([{
            'hour': int(row.hour),
            'avg_carbon': float(row.avg_carbon or 0),
            'avg_renewable': float(row.avg_renewable or 0)
        } for row in carbon_data])

        # Calculate correlation between renewable % and carbon intensity
        if len(carbon_df) > 1:
            correlation = carbon_df['avg_renewable'].corr(carbon_df['avg_carbon'])
        else:
            correlation = 0

        # Identify cleanest and dirtiest hours
        cleanest_hour = carbon_df.loc[carbon_df['avg_carbon'].idxmin()]
        dirtiest_hour = carbon_df.loc[carbon_df['avg_carbon'].idxmax()]

        insights = {
            'renewable_carbon_correlation': float(correlation),
            'cleanest_hour': int(cleanest_hour['hour']),
            'cleanest_carbon_gco2_kwh': float(cleanest_hour['avg_carbon']),
            'dirtiest_hour': int(dirtiest_hour['hour']),
            'dirtiest_carbon_gco2_kwh': float(dirtiest_hour['avg_carbon']),
            'hourly_carbon_breakdown': carbon_df.to_dict(orient='records')
        }

        logger.info(f"✅ Carbon intensity analysis complete")
        logger.info(f"   Renewable-carbon correlation: {insights['renewable_carbon_correlation']:.2f}")
        logger.info(f"   Cleanest hour: {insights['cleanest_hour']:02d}:00")

        return insights

    def analyze_weather_impact(self) -> Dict:
        """
        Analyze weather impact on demand and renewable generation
        """
        logger.info("🌤️  Analyzing weather impact...")

        # Join grid data with weather data
        weather_impact = self.db.query(
            func.round(HistoricalGridData.temperature_c / 5) * 5,  # 5°C buckets
            func.avg(HistoricalGridData.demand_mw).label('avg_demand'),
            func.avg(HistoricalGridData.wind_generation_mw).label('avg_wind'),
            func.avg(HistoricalGridData.solar_generation_mw).label('avg_solar')
        ).group_by(func.round(HistoricalGridData.temperature_c / 5)).all()

        weather_df = pd.DataFrame([{
            'temp_bucket': float(row[0]) if row[0] else 15.0,
            'avg_demand': float(row.avg_demand),
            'avg_wind': float(row.avg_wind or 0),
            'avg_solar': float(row.avg_solar or 0)
        } for row in weather_impact])

        # Identify temperature-demand relationship
        cold_weather = weather_df[weather_df['temp_bucket'] < 5]['avg_demand'].mean() if len(weather_df[weather_df['temp_bucket'] < 5]) > 0 else 0
        mild_weather = weather_df[(weather_df['temp_bucket'] >= 10) & (weather_df['temp_bucket'] <= 20)]['avg_demand'].mean() if len(weather_df[(weather_df['temp_bucket'] >= 10) & (weather_df['temp_bucket'] <= 20)]) > 0 else 0
        hot_weather = weather_df[weather_df['temp_bucket'] > 25]['avg_demand'].mean() if len(weather_df[weather_df['temp_bucket'] > 25]) > 0 else 0

        insights = {
            'cold_weather_demand_mw': float(cold_weather) if cold_weather > 0 else None,
            'mild_weather_demand_mw': float(mild_weather) if mild_weather > 0 else None,
            'hot_weather_demand_mw': float(hot_weather) if hot_weather > 0 else None,
            'temperature_impact_breakdown': weather_df.to_dict(orient='records')
        }

        logger.info(f"✅ Weather impact analysis complete")
        if insights['cold_weather_demand_mw']:
            logger.info(f"   Cold weather (<5°C): {insights['cold_weather_demand_mw']:.0f} MW")
        if insights['mild_weather_demand_mw']:
            logger.info(f"   Mild weather (10-20°C): {insights['mild_weather_demand_mw']:.0f} MW")

        return insights

    def generate_comprehensive_report(self) -> Dict:
        """
        Generate comprehensive pattern analysis report
        Combines all analyses into one report
        """
        logger.info("="*70)
        logger.info("📊 DTMS Pattern Analysis Engine - Comprehensive Report")
        logger.info("="*70)

        report = {
            'timestamp': datetime.now().isoformat(),
            'analysis_period_days': 730,  # 2 years
            'total_records_analyzed': self.db.query(func.count(HistoricalGridData.timestamp)).scalar(),
            'patterns': {}
        }

        # Run all analyses
        try:
            report['patterns']['seasonal'] = self.analyze_seasonal_patterns()
        except Exception as e:
            logger.error(f"Seasonal analysis failed: {e}")

        try:
            report['patterns']['peak_hours'] = self.analyze_peak_hours()
        except Exception as e:
            logger.error(f"Peak hours analysis failed: {e}")

        try:
            report['patterns']['weekday_weekend'] = self.analyze_weekday_weekend_patterns()
        except Exception as e:
            logger.error(f"Weekday/weekend analysis failed: {e}")

        try:
            report['patterns']['renewable_trends'] = self.analyze_renewable_trends()
        except Exception as e:
            logger.error(f"Renewable trends analysis failed: {e}")

        try:
            report['patterns']['carbon_intensity'] = self.analyze_carbon_intensity_patterns()
        except Exception as e:
            logger.error(f"Carbon analysis failed: {e}")

        try:
            report['patterns']['weather_impact'] = self.analyze_weather_impact()
        except Exception as e:
            logger.error(f"Weather analysis failed: {e}")

        logger.info("="*70)
        logger.info("✅ Pattern analysis complete!")
        logger.info("="*70)

        return report


def main():
    """Main entry point for pattern analysis"""
    db = SessionLocal()

    try:
        analyzer = GridPatternAnalyzer(db)
        report = analyzer.generate_comprehensive_report()

        # Save report to file
        import json
        output_file = Path(__file__).parent / 'pattern_analysis_report.json'
        with open(output_file, 'w') as f:
            json.dump(report, f, indent=2)

        logger.info(f"\n💾 Report saved to: {output_file}")
        logger.info(f"\n📊 Key Insights:")
        logger.info(f"   Total records: {report['total_records_analyzed']}")

        if 'seasonal' in report['patterns']:
            seasonal = report['patterns']['seasonal']
            logger.info(f"   Seasonal swing: {seasonal['seasonal_swing_pct']:.1f}%")

        if 'renewable_trends' in report['patterns']:
            renewable = report['patterns']['renewable_trends']
            logger.info(f"   Renewable trend: {renewable['overall_trend_pct_per_month']:.2f}% per month")

        return report

    finally:
        db.close()


if __name__ == "__main__":
    main()
