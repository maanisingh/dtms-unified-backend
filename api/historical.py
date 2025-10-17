"""
Historical Data & Pattern Analysis API
Provides insights from 2 years of UK grid historical data
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, extract
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import json
from pathlib import Path

from db.connection import get_db
from db.models import HistoricalGridData, WeatherHistory, DataQualityMetrics
from analytics.pattern_analyzer import GridPatternAnalyzer

router = APIRouter()


@router.get("/patterns/summary")
async def get_pattern_summary(db: Session = Depends(get_db)):
    """
    Get comprehensive pattern analysis summary
    Returns insights from 2 years of historical data
    """
    try:
        # Try to load cached report first
        report_file = Path(__file__).parent.parent / 'analytics' / 'pattern_analysis_report.json'

        if report_file.exists():
            # Check if report is recent (less than 24 hours old)
            file_age = datetime.now() - datetime.fromtimestamp(report_file.stat().st_mtime)

            if file_age < timedelta(hours=24):
                with open(report_file, 'r') as f:
                    return json.load(f)

        # Generate new report if cached one doesn't exist or is old
        analyzer = GridPatternAnalyzer(db)
        report = analyzer.generate_comprehensive_report()

        # Save report for caching
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)

        return report

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating pattern summary: {str(e)}")


@router.get("/patterns/seasonal")
async def get_seasonal_patterns(db: Session = Depends(get_db)):
    """Get seasonal demand patterns (monthly breakdown)"""
    try:
        analyzer = GridPatternAnalyzer(db)
        return analyzer.analyze_seasonal_patterns()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/patterns/peak-hours")
async def get_peak_hours(db: Session = Depends(get_db)):
    """Get peak demand hours analysis"""
    try:
        analyzer = GridPatternAnalyzer(db)
        return analyzer.analyze_peak_hours()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/patterns/renewable-trends")
async def get_renewable_trends(db: Session = Depends(get_db)):
    """Get renewable energy penetration trends over 2 years"""
    try:
        analyzer = GridPatternAnalyzer(db)
        return analyzer.analyze_renewable_trends()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/patterns/carbon-intensity")
async def get_carbon_patterns(db: Session = Depends(get_db)):
    """Get carbon intensity patterns and correlations"""
    try:
        analyzer = GridPatternAnalyzer(db)
        return analyzer.analyze_carbon_intensity_patterns()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/patterns/weather-impact")
async def get_weather_impact(db: Session = Depends(get_db)):
    """Get weather impact analysis on demand"""
    try:
        analyzer = GridPatternAnalyzer(db)
        return analyzer.analyze_weather_impact()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/historical/stats")
async def get_historical_stats(db: Session = Depends(get_db)):
    """
    Get overall statistics for historical data
    """
    try:
        # Count records
        total_records = db.query(func.count(HistoricalGridData.timestamp)).scalar()
        total_weather = db.query(func.count(WeatherHistory.timestamp)).scalar()

        # Date range
        earliest = db.query(func.min(HistoricalGridData.timestamp)).scalar()
        latest = db.query(func.max(HistoricalGridData.timestamp)).scalar()

        # Aggregate statistics
        stats = db.query(
            func.avg(HistoricalGridData.demand_mw).label('avg_demand'),
            func.max(HistoricalGridData.demand_mw).label('max_demand'),
            func.min(HistoricalGridData.demand_mw).label('min_demand'),
            func.avg(HistoricalGridData.renewable_pct).label('avg_renewable'),
            func.avg(HistoricalGridData.carbon_intensity_gco2_kwh).label('avg_carbon')
        ).first()

        return {
            'total_records': total_records,
            'total_weather_records': total_weather,
            'date_range': {
                'earliest': earliest.isoformat() if earliest else None,
                'latest': latest.isoformat() if latest else None,
                'days': (latest - earliest).days if (earliest and latest) else 0
            },
            'aggregates': {
                'avg_demand_mw': float(stats.avg_demand or 0),
                'max_demand_mw': float(stats.max_demand or 0),
                'min_demand_mw': float(stats.min_demand or 0),
                'avg_renewable_pct': float(stats.avg_renewable or 0),
                'avg_carbon_intensity': float(stats.avg_carbon or 0)
            }
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/historical/data")
async def get_historical_data(
    start_date: Optional[str] = Query(None, description="Start date (ISO format)"),
    end_date: Optional[str] = Query(None, description="End date (ISO format)"),
    limit: int = Query(1000, ge=1, le=10000, description="Max records to return"),
    db: Session = Depends(get_db)
):
    """
    Get historical grid data for a date range
    Limited to 10,000 records per request for performance
    """
    try:
        query = db.query(HistoricalGridData)

        # Apply date filters
        if start_date:
            query = query.filter(HistoricalGridData.timestamp >= datetime.fromisoformat(start_date))

        if end_date:
            query = query.filter(HistoricalGridData.timestamp <= datetime.fromisoformat(end_date))

        # Order by timestamp and limit
        query = query.order_by(HistoricalGridData.timestamp.desc()).limit(limit)

        records = query.all()

        return {
            'count': len(records),
            'data': [{
                'timestamp': record.timestamp.isoformat(),
                'demand_mw': record.demand_mw,
                'wind_generation_mw': record.wind_generation_mw,
                'solar_generation_mw': record.solar_generation_mw,
                'renewable_generation_mw': record.renewable_generation_mw,
                'renewable_pct': record.renewable_pct,
                'carbon_intensity': record.carbon_intensity_gco2_kwh,
                'carbon_index': record.carbon_intensity_index,
                'temperature_c': record.temperature_c,
                'wind_speed_ms': record.wind_speed_ms,
                'data_source': record.data_source
            } for record in records]
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/data-quality/metrics")
async def get_data_quality_metrics(db: Session = Depends(get_db)):
    """
    Get data quality metrics for historical data
    """
    try:
        # Get latest quality metrics
        latest_metric = db.query(DataQualityMetrics).order_by(
            DataQualityMetrics.metric_date.desc()
        ).first()

        if not latest_metric:
            return {
                'status': 'no_metrics',
                'message': 'No data quality metrics available yet'
            }

        return {
            'metric_date': latest_metric.metric_date.isoformat(),
            'completeness': {
                'expected_records': latest_metric.total_records_expected,
                'actual_records': latest_metric.total_records_actual,
                'completeness_pct': latest_metric.completeness_pct,
                'missing_hours': latest_metric.missing_hours
            },
            'data_sources': {
                'api_records': latest_metric.api_records,
                'synthetic_records': latest_metric.synthetic_records,
                'interpolated_records': latest_metric.interpolated_records
            },
            'quality': {
                'anomalies_detected': latest_metric.anomalies_detected,
                'outliers_detected': latest_metric.outliers_detected,
                'overall_quality_score': latest_metric.overall_quality_score
            }
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/historical/regenerate-patterns")
async def regenerate_pattern_analysis(db: Session = Depends(get_db)):
    """
    Force regeneration of pattern analysis report
    (Useful after new data is added)
    """
    try:
        analyzer = GridPatternAnalyzer(db)
        report = analyzer.generate_comprehensive_report()

        # Save report
        report_file = Path(__file__).parent.parent / 'analytics' / 'pattern_analysis_report.json'
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)

        return {
            'status': 'success',
            'message': 'Pattern analysis report regenerated',
            'report_path': str(report_file),
            'total_records_analyzed': report['total_records_analyzed']
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
