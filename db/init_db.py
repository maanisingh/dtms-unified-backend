"""
Initialize database tables for DTMS Energy Platform
Creates all tables and sets up TimescaleDB hypertables for time-series data
"""

from sqlalchemy import text
from .connection import engine, Base
from .models import (
    User,
    Scenario,
    HistoricalGridData,
    CarbonIntensityHistory,
    WeatherHistory,
    Alert,
    DataQualityMetrics
)
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def init_database():
    """Initialize all database tables"""
    logger.info("🔧 Initializing DTMS Energy database...")

    try:
        # Create TimescaleDB extension (if not exists)
        with engine.connect() as conn:
            logger.info("📊 Enabling TimescaleDB extension...")
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;"))
            conn.commit()
            logger.info("✅ TimescaleDB extension enabled")

        # Create all tables
        logger.info("📋 Creating database tables...")
        Base.metadata.create_all(bind=engine)
        logger.info("✅ All tables created")

        # Convert time-series tables to TimescaleDB hypertables
        with engine.connect() as conn:
            logger.info("⏰ Converting tables to TimescaleDB hypertables...")

            # Historical grid data hypertable
            try:
                conn.execute(text("""
                    SELECT create_hypertable(
                        'historical_grid_data',
                        'timestamp',
                        if_not_exists => TRUE,
                        chunk_time_interval => INTERVAL '1 week'
                    );
                """))
                logger.info("✅ historical_grid_data → hypertable (1 week chunks)")
            except Exception as e:
                logger.warning(f"⚠️  historical_grid_data already a hypertable: {e}")

            # Carbon intensity history hypertable
            try:
                conn.execute(text("""
                    SELECT create_hypertable(
                        'carbon_intensity_history',
                        'timestamp',
                        if_not_exists => TRUE,
                        chunk_time_interval => INTERVAL '1 week'
                    );
                """))
                logger.info("✅ carbon_intensity_history → hypertable (1 week chunks)")
            except Exception as e:
                logger.warning(f"⚠️  carbon_intensity_history already a hypertable: {e}")

            # Weather history hypertable
            try:
                conn.execute(text("""
                    SELECT create_hypertable(
                        'weather_history',
                        'timestamp',
                        if_not_exists => TRUE,
                        chunk_time_interval => INTERVAL '1 month'
                    );
                """))
                logger.info("✅ weather_history → hypertable (1 month chunks)")
            except Exception as e:
                logger.warning(f"⚠️  weather_history already a hypertable: {e}")

            # Alerts hypertable
            try:
                conn.execute(text("""
                    SELECT create_hypertable(
                        'alerts',
                        'timestamp',
                        if_not_exists => TRUE,
                        chunk_time_interval => INTERVAL '1 month'
                    );
                """))
                logger.info("✅ alerts → hypertable (1 month chunks)")
            except Exception as e:
                logger.warning(f"⚠️  alerts already a hypertable: {e}")

            conn.commit()

        # Create continuous aggregates for faster queries
        with engine.connect() as conn:
            logger.info("📈 Creating continuous aggregates...")

            # Daily aggregates for historical grid data
            try:
                conn.execute(text("""
                    CREATE MATERIALIZED VIEW IF NOT EXISTS historical_grid_data_daily
                    WITH (timescaledb.continuous) AS
                    SELECT
                        time_bucket('1 day', timestamp) AS day,
                        AVG(demand_mw) as avg_demand_mw,
                        MAX(demand_mw) as max_demand_mw,
                        MIN(demand_mw) as min_demand_mw,
                        AVG(renewable_pct) as avg_renewable_pct,
                        AVG(carbon_intensity_gco2_kwh) as avg_carbon_intensity,
                        COUNT(*) as record_count
                    FROM historical_grid_data
                    GROUP BY day
                    WITH NO DATA;
                """))

                # Add refresh policy
                conn.execute(text("""
                    SELECT add_continuous_aggregate_policy('historical_grid_data_daily',
                        start_offset => INTERVAL '3 days',
                        end_offset => INTERVAL '1 hour',
                        schedule_interval => INTERVAL '1 hour',
                        if_not_exists => TRUE
                    );
                """))
                logger.info("✅ Created continuous aggregate: historical_grid_data_daily")
            except Exception as e:
                logger.warning(f"⚠️  Continuous aggregate already exists: {e}")

            conn.commit()

        # Create helper functions
        with engine.connect() as conn:
            logger.info("🔧 Creating helper functions...")

            # Function to get data quality score for a date range
            conn.execute(text("""
                CREATE OR REPLACE FUNCTION get_data_quality_score(
                    start_date TIMESTAMP,
                    end_date TIMESTAMP
                ) RETURNS FLOAT AS $$
                DECLARE
                    expected_records INTEGER;
                    actual_records INTEGER;
                    quality_score FLOAT;
                BEGIN
                    -- Calculate expected records (hourly data)
                    expected_records := EXTRACT(EPOCH FROM (end_date - start_date)) / 3600;

                    -- Count actual records
                    SELECT COUNT(*) INTO actual_records
                    FROM historical_grid_data
                    WHERE timestamp BETWEEN start_date AND end_date;

                    -- Calculate quality score
                    quality_score := LEAST(actual_records::FLOAT / expected_records, 1.0);

                    RETURN quality_score;
                END;
                $$ LANGUAGE plpgsql;
            """))
            logger.info("✅ Created function: get_data_quality_score()")

            conn.commit()

        logger.info("✅ Database initialization complete!")
        return True

    except Exception as e:
        logger.error(f"❌ Database initialization failed: {e}")
        return False


def get_database_stats():
    """Get current database statistics"""
    with engine.connect() as conn:
        # Count records in each table
        result = conn.execute(text("""
            SELECT
                'historical_grid_data' as table_name,
                COUNT(*) as record_count,
                MIN(timestamp) as earliest_record,
                MAX(timestamp) as latest_record
            FROM historical_grid_data
            UNION ALL
            SELECT
                'carbon_intensity_history' as table_name,
                COUNT(*) as record_count,
                MIN(timestamp) as earliest_record,
                MAX(timestamp) as latest_record
            FROM carbon_intensity_history
            UNION ALL
            SELECT
                'weather_history' as table_name,
                COUNT(*) as record_count,
                MIN(timestamp) as earliest_record,
                MAX(timestamp) as latest_record
            FROM weather_history;
        """))

        stats = result.fetchall()
        return stats


if __name__ == "__main__":
    print("="*70)
    print("🚀 DTMS Energy Platform - Database Initialization")
    print("="*70)
    print()

    success = init_database()

    if success:
        print()
        print("="*70)
        print("📊 Database Statistics")
        print("="*70)
        try:
            stats = get_database_stats()
            for stat in stats:
                print(f"\n{stat[0]}:")
                print(f"  Records: {stat[1]}")
                print(f"  Earliest: {stat[2]}")
                print(f"  Latest: {stat[3]}")
        except Exception as e:
            print(f"⚠️  Could not retrieve stats (tables may be empty): {e}")

        print()
        print("✅ Ready to collect historical data!")
    else:
        print("❌ Database initialization failed. Check logs above.")
