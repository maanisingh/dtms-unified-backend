"""
Renewable Generation Forecasting using XGBoost
Predicts wind and solar generation 48 hours ahead
"""

import pandas as pd
import numpy as np
from xgboost import XGBRegressor
import joblib
from pathlib import Path
from datetime import datetime
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, mean_squared_error
import json

# Directories
DATA_DIR = Path(__file__).parent / 'data'
MODEL_DIR = Path(__file__).parent / 'models'
MODEL_DIR.mkdir(exist_ok=True)

WIND_MODEL_PATH = MODEL_DIR / 'wind_forecast_xgboost.pkl'
SOLAR_MODEL_PATH = MODEL_DIR / 'solar_forecast_xgboost.pkl'


def load_historical_data():
    """Load historical grid data"""
    data_file = DATA_DIR / 'historical_grid_data_12months.csv'

    if not data_file.exists():
        raise FileNotFoundError(f"Historical data not found: {data_file}")

    df = pd.read_csv(data_file)
    df['timestamp'] = pd.to_datetime(df['timestamp'])

    print(f"✅ Loaded {len(df)} historical records")
    return df


def create_time_features(df: pd.DataFrame):
    """Create time-based features for XGBoost"""
    df['hour'] = df['timestamp'].dt.hour
    df['day_of_week'] = df['timestamp'].dt.dayofweek
    df['month'] = df['timestamp'].dt.month
    df['day_of_year'] = df['timestamp'].dt.dayofyear
    df['week_of_year'] = df['timestamp'].dt.isocalendar().week

    # Cyclical encoding for hour (0-23)
    df['hour_sin'] = np.sin(2 * np.pi * df['hour'] / 24)
    df['hour_cos'] = np.cos(2 * np.pi * df['hour'] / 24)

    # Cyclical encoding for day of year (1-365)
    df['day_sin'] = np.sin(2 * np.pi * df['day_of_year'] / 365)
    df['day_cos'] = np.cos(2 * np.pi * df['day_of_year'] / 365)

    return df


def train_wind_model(df: pd.DataFrame):
    """
    Train XGBoost model for wind generation forecasting
    """
    print("\n🌪️ Training wind generation forecasting model...")

    # Create features
    df = create_time_features(df)

    # Features for wind generation
    feature_cols = [
        'wind_speed_ms',
        'temperature_c',
        'hour', 'day_of_week', 'month',
        'hour_sin', 'hour_cos',
        'day_sin', 'day_cos'
    ]

    X = df[feature_cols]
    y = df['wind_generation_mw']

    # Train-test split (80/20)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, shuffle=False
    )

    # Train XGBoost
    model = XGBRegressor(
        n_estimators=100,
        learning_rate=0.1,
        max_depth=6,
        random_state=42,
        n_jobs=-1
    )

    print("   Training in progress...")
    model.fit(X_train, y_train)

    # Evaluate
    y_pred = model.predict(X_test)
    mae = mean_absolute_error(y_test, y_pred)
    mape = np.mean(np.abs((y_test - y_pred) / (y_test + 1))) * 100  # +1 to avoid div by 0
    rmse = np.sqrt(mean_squared_error(y_test, y_pred))

    print(f"✅ Wind model trained")
    print(f"   MAE:  {mae:.2f} MW")
    print(f"   MAPE: {mape:.2f}%")
    print(f"   RMSE: {rmse:.2f} MW")

    metrics = {
        'mae': float(mae),
        'mape': float(mape),
        'rmse': float(rmse),
        'test_samples': len(y_test)
    }

    return model, metrics


def train_solar_model(df: pd.DataFrame):
    """
    Train XGBoost model for solar generation forecasting
    """
    print("\n☀️ Training solar generation forecasting model...")

    # Create features
    df = create_time_features(df)

    # Features for solar generation
    feature_cols = [
        'solar_radiation_wm2',
        'temperature_c',
        'hour', 'day_of_week', 'month',
        'hour_sin', 'hour_cos',
        'day_sin', 'day_cos'
    ]

    X = df[feature_cols]
    y = df['solar_generation_mw']

    # Train-test split (80/20)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, shuffle=False
    )

    # Train XGBoost
    model = XGBRegressor(
        n_estimators=100,
        learning_rate=0.1,
        max_depth=6,
        random_state=42,
        n_jobs=-1
    )

    print("   Training in progress...")
    model.fit(X_train, y_train)

    # Evaluate
    y_pred = model.predict(X_test)
    mae = mean_absolute_error(y_test, y_pred)
    # For solar, avoid MAPE at night (y_test=0)
    mask = y_test > 50  # Only calculate MAPE for daytime
    if mask.sum() > 0:
        mape = np.mean(np.abs((y_test[mask] - y_pred[mask]) / y_test[mask])) * 100
    else:
        mape = 0.0
    rmse = np.sqrt(mean_squared_error(y_test, y_pred))

    print(f"✅ Solar model trained")
    print(f"   MAE:  {mae:.2f} MW")
    print(f"   MAPE: {mape:.2f}% (daytime only)")
    print(f"   RMSE: {rmse:.2f} MW")

    metrics = {
        'mae': float(mae),
        'mape': float(mape),
        'rmse': float(rmse),
        'test_samples': len(y_test)
    }

    return model, metrics


def save_models(wind_model, wind_metrics, solar_model, solar_metrics):
    """Save trained models and metadata"""
    # Save wind model
    joblib.dump(wind_model, WIND_MODEL_PATH)
    print(f"\n💾 Wind model saved: {WIND_MODEL_PATH}")

    wind_metadata = {
        'model_type': 'XGBoost',
        'target': 'wind_generation_mw',
        'trained_at': datetime.now().isoformat(),
        'metrics': wind_metrics,
        'forecast_horizon': '48 hours'
    }

    wind_meta_path = MODEL_DIR / 'wind_forecast_metadata.json'
    with open(wind_meta_path, 'w') as f:
        json.dump(wind_metadata, f, indent=2)

    # Save solar model
    joblib.dump(solar_model, SOLAR_MODEL_PATH)
    print(f"💾 Solar model saved: {SOLAR_MODEL_PATH}")

    solar_metadata = {
        'model_type': 'XGBoost',
        'target': 'solar_generation_mw',
        'trained_at': datetime.now().isoformat(),
        'metrics': solar_metrics,
        'forecast_horizon': '48 hours'
    }

    solar_meta_path = MODEL_DIR / 'solar_forecast_metadata.json'
    with open(solar_meta_path, 'w') as f:
        json.dump(solar_metadata, f, indent=2)

    print(f"💾 Metadata saved")


def forecast_renewable(wind_model, solar_model, df: pd.DataFrame, hours: int = 48):
    """
    Forecast renewable generation for next N hours
    """
    print(f"\n🔮 Forecasting renewable generation for next {hours} hours...")

    # Create features
    df = create_time_features(df)

    # Use last known values as baseline for future weather
    last_row = df.iloc[-1]

    # Generate future timestamps
    from datetime import timedelta
    future_timestamps = [last_row['timestamp'] + timedelta(hours=i+1) for i in range(hours)]

    # Create future dataframe
    future_df = pd.DataFrame({'timestamp': future_timestamps})
    future_df = create_time_features(future_df)

    # Use historical averages for weather (in production, use weather forecasts)
    future_df['wind_speed_ms'] = df.tail(168)['wind_speed_ms'].mean()  # Last week average
    future_df['solar_radiation_wm2'] = df.tail(168)['solar_radiation_wm2'].mean()
    future_df['temperature_c'] = df.tail(168)['temperature_c'].mean()

    # Features for wind
    wind_features = [
        'wind_speed_ms', 'temperature_c',
        'hour', 'day_of_week', 'month',
        'hour_sin', 'hour_cos', 'day_sin', 'day_cos'
    ]

    # Features for solar
    solar_features = [
        'solar_radiation_wm2', 'temperature_c',
        'hour', 'day_of_week', 'month',
        'hour_sin', 'hour_cos', 'day_sin', 'day_cos'
    ]

    # Predict
    future_df['wind_generation_mw'] = wind_model.predict(future_df[wind_features])
    future_df['solar_generation_mw'] = solar_model.predict(future_df[solar_features])

    # Solar is zero at night
    future_df.loc[(future_df['hour'] < 6) | (future_df['hour'] > 20), 'solar_generation_mw'] = 0

    # Total renewable
    future_df['total_renewable_mw'] = future_df['wind_generation_mw'] + future_df['solar_generation_mw']

    print(f"✅ Generated {len(future_df)} hourly forecasts")
    print(f"   Wind:  {future_df['wind_generation_mw'].min():.0f} - {future_df['wind_generation_mw'].max():.0f} MW")
    print(f"   Solar: {future_df['solar_generation_mw'].min():.0f} - {future_df['solar_generation_mw'].max():.0f} MW")
    print(f"   Total: {future_df['total_renewable_mw'].min():.0f} - {future_df['total_renewable_mw'].max():.0f} MW")

    return future_df


def main():
    """Train renewable forecasting models"""
    print("="*60)
    print("🚀 DTMS Energy ML - Renewable Generation Forecasting")
    print("="*60)

    # Load data
    df = load_historical_data()

    # Train models
    wind_model, wind_metrics = train_wind_model(df)
    solar_model, solar_metrics = train_solar_model(df)

    # Save models
    save_models(wind_model, wind_metrics, solar_model, solar_metrics)

    # Generate sample forecast
    forecast_48h = forecast_renewable(wind_model, solar_model, df, hours=48)

    # Show sample predictions
    print("\n📅 Sample 48-hour forecast (next 12 hours):")
    print(forecast_48h[['timestamp', 'wind_generation_mw', 'solar_generation_mw', 'total_renewable_mw']].head(12).to_string(index=False))

    print("\n✅ Renewable forecasting models ready!")
    print(f"   Wind MAPE:  {wind_metrics['mape']:.2f}%")
    print(f"   Solar MAPE: {solar_metrics['mape']:.2f}%")


if __name__ == "__main__":
    main()
