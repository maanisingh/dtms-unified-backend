"""
Database models for DTMS Energy Platform
Using SQLAlchemy ORM with TimescaleDB (PostgreSQL extension)
"""

from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, ForeignKey, Index
from sqlalchemy.orm import relationship
from datetime import datetime
from .connection import Base


class User(Base):
    """User accounts"""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    username = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)
    is_admin = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    scenarios = relationship("Scenario", back_populates="owner")


class Scenario(Base):
    """Grid scenarios"""
    __tablename__ = "scenarios"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    description = Column(String)
    owner_id = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    owner = relationship("User", back_populates="scenarios")


class HistoricalGridData(Base):
    """
    Historical grid data - TimescaleDB hypertable
    Stores 2+ years of UK grid data for ML training and analysis
    """
    __tablename__ = "historical_grid_data"

    timestamp = Column(DateTime, primary_key=True, nullable=False)
    id = Column(Integer, primary_key=True, autoincrement=True)

    # Demand data
    demand_mw = Column(Float, nullable=False)

    # Generation data
    wind_generation_mw = Column(Float, default=0.0)
    solar_generation_mw = Column(Float, default=0.0)
    nuclear_generation_mw = Column(Float, default=0.0)
    gas_generation_mw = Column(Float, default=0.0)
    coal_generation_mw = Column(Float, default=0.0)
    biomass_generation_mw = Column(Float, default=0.0)
    hydro_generation_mw = Column(Float, default=0.0)
    imports_mw = Column(Float, default=0.0)

    # Carbon intensity
    carbon_intensity_gco2_kwh = Column(Float)
    carbon_intensity_index = Column(String)  # very low, low, moderate, high, very high

    # Renewable metrics
    renewable_generation_mw = Column(Float)
    renewable_pct = Column(Float)

    # Weather data (affects demand and renewables)
    temperature_c = Column(Float)
    wind_speed_ms = Column(Float)
    solar_radiation_wm2 = Column(Float)

    # Price data (if available)
    electricity_price_gbp_mwh = Column(Float)

    # Data quality
    data_source = Column(String)  # 'api', 'synthetic', 'interpolated'
    data_quality_score = Column(Float, default=1.0)  # 0.0-1.0

    created_at = Column(DateTime, default=datetime.utcnow)

    # Indexes for common queries
    __table_args__ = (
        Index('idx_historical_timestamp', 'timestamp'),
        Index('idx_historical_carbon', 'carbon_intensity_gco2_kwh'),
    )


class CarbonIntensityHistory(Base):
    """
    Carbon intensity historical data from UK Carbon Intensity API
    Separate table for high-resolution carbon data
    """
    __tablename__ = "carbon_intensity_history"

    timestamp = Column(DateTime, primary_key=True, nullable=False)
    id = Column(Integer, primary_key=True, autoincrement=True)

    # Carbon intensity
    forecast = Column(Float)
    actual = Column(Float)
    index = Column(String)  # very low, low, moderate, high, very high

    # Generation mix percentages
    biomass_pct = Column(Float)
    coal_pct = Column(Float)
    imports_pct = Column(Float)
    gas_pct = Column(Float)
    nuclear_pct = Column(Float)
    other_pct = Column(Float)
    hydro_pct = Column(Float)
    solar_pct = Column(Float)
    wind_pct = Column(Float)

    data_source = Column(String, default='carbon_intensity_api')
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index('idx_carbon_timestamp', 'timestamp'),
    )


class WeatherHistory(Base):
    """
    Historical weather data from Open-Meteo API
    Used for demand forecasting and renewable generation analysis
    """
    __tablename__ = "weather_history"

    timestamp = Column(DateTime, primary_key=True, nullable=False)
    id = Column(Integer, primary_key=True, autoincrement=True)

    # Location
    latitude = Column(Float, default=51.5074)  # London
    longitude = Column(Float, default=-0.1278)
    location_name = Column(String, default='London, UK')

    # Weather metrics
    temperature_c = Column(Float)
    temperature_min_c = Column(Float)
    temperature_max_c = Column(Float)
    wind_speed_ms = Column(Float)
    wind_direction_deg = Column(Float)
    solar_radiation_wm2 = Column(Float)
    precipitation_mm = Column(Float)
    cloud_cover_pct = Column(Float)

    data_source = Column(String, default='open_meteo')
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index('idx_weather_timestamp', 'timestamp'),
    )


class Alert(Base):
    """Grid alerts from alert engine"""
    __tablename__ = "alerts"

    timestamp = Column(DateTime, primary_key=True, nullable=False, default=datetime.utcnow)
    id = Column(Integer, primary_key=True, autoincrement=True)

    alert_type = Column(String, nullable=False)  # carbon_spike, demand_surge, etc.
    severity = Column(String, nullable=False)  # critical, warning, info
    message = Column(String, nullable=False)
    rule_name = Column(String)

    # Values that triggered the alert
    value = Column(Float)
    threshold = Column(Float)

    # Recommended action
    action = Column(String)

    # Status
    is_active = Column(Boolean, default=True)
    resolved_at = Column(DateTime)

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index('idx_alert_timestamp', 'timestamp'),
        Index('idx_alert_type', 'alert_type'),
        Index('idx_alert_severity', 'severity'),
    )


class DataQualityMetrics(Base):
    """
    Track data quality metrics for validation
    """
    __tablename__ = "data_quality_metrics"

    id = Column(Integer, primary_key=True, index=True)
    metric_date = Column(DateTime, nullable=False, index=True)

    # Completeness
    total_records_expected = Column(Integer)
    total_records_actual = Column(Integer)
    completeness_pct = Column(Float)
    missing_hours = Column(Integer)

    # Data sources
    api_records = Column(Integer, default=0)
    synthetic_records = Column(Integer, default=0)
    interpolated_records = Column(Integer, default=0)

    # Anomalies
    anomalies_detected = Column(Integer, default=0)
    outliers_detected = Column(Integer, default=0)

    # Quality score (0.0-1.0)
    overall_quality_score = Column(Float)

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index('idx_quality_date', 'metric_date'),
    )
