"""
Demand Forecasting Model using Prophet
Predicts UK grid demand 7 days ahead with confidence intervals
"""

import pandas as pd
import numpy as np
from prophet import Prophet
import joblib
from pathlib import Path
from datetime import datetime, timedelta
import json

# Directories
DATA_DIR = Path(__file__).parent / 'data'
MODEL_DIR = Path(__file__).parent / 'models'
MODEL_DIR.mkdir(exist_ok=True)

MODEL_PATH = MODEL_DIR / 'demand_forecast_prophet.pkl'


def load_historical_data():
    """Load historical grid data"""
    data_file = DATA_DIR / 'historical_grid_data_12months.csv'

    if not data_file.exists():
        raise FileNotFoundError(f"Historical data not found: {data_file}")

    df = pd.read_csv(data_file)
    df['timestamp'] = pd.to_datetime(df['timestamp'])

    print(f"✅ Loaded {len(df)} historical records")
    return df


def prepare_prophet_data(df: pd.DataFrame):
    """
    Prepare data for Prophet model
    Prophet requires columns: ds (datetime), y (target variable)
    """
    prophet_df = pd.DataFrame({
        'ds': df['timestamp'],
        'y': df['demand_mw']
    })

    # Add regressors (features that influence demand)
    prophet_df['temperature'] = df['temperature_c']
    prophet_df['wind_speed'] = df['wind_speed_ms']
    prophet_df['solar_radiation'] = df['solar_radiation_wm2']
    prophet_df['hour'] = df['hour']
    prophet_df['day_of_week'] = df['day_of_week']
    prophet_df['month'] = df['month']

    return prophet_df


def train_prophet_model(df: pd.DataFrame):
    """
    Train Prophet model on historical data
    """
    print("\n🤖 Training Prophet demand forecasting model...")

    # Initialize Prophet with custom seasonality
    model = Prophet(
        yearly_seasonality=True,
        weekly_seasonality=True,
        daily_seasonality=True,
        changepoint_prior_scale=0.05,  # Flexibility of trend changes
        seasonality_prior_scale=10.0,   # Strength of seasonality
        interval_width=0.95             # 95% confidence interval
    )

    # Add additional regressors
    model.add_regressor('temperature', standardize=True)
    model.add_regressor('wind_speed', standardize=True)
    model.add_regressor('solar_radiation', standardize=True)
    model.add_regressor('hour', standardize=True)
    model.add_regressor('day_of_week', standardize=True)
    model.add_regressor('month', standardize=True)

    # Fit model
    print("   Training in progress...")
    model.fit(df)

    print("✅ Model trained successfully")
    return model


def evaluate_model(model: Prophet, df: pd.DataFrame, test_size: int = 168):
    """
    Evaluate model on last 7 days (168 hours)
    """
    print(f"\n📊 Evaluating model on last {test_size} hours...")

    # Split data
    train_df = df[:-test_size]
    test_df = df[-test_size:]

    # Make predictions
    forecast = model.predict(test_df)

    # Calculate metrics
    actual = test_df['y'].values
    predicted = forecast['yhat'].values

    mae = np.mean(np.abs(actual - predicted))
    mape = np.mean(np.abs((actual - predicted) / actual)) * 100
    rmse = np.sqrt(np.mean((actual - predicted) ** 2))

    print(f"   MAE:  {mae:.2f} MW")
    print(f"   MAPE: {mape:.2f}%")
    print(f"   RMSE: {rmse:.2f} MW")

    return {
        'mae': float(mae),
        'mape': float(mape),
        'rmse': float(rmse),
        'test_samples': test_size
    }


def forecast_demand(model: Prophet, df: pd.DataFrame, days: int = 7):
    """
    Forecast demand for next N days
    """
    print(f"\n🔮 Forecasting demand for next {days} days...")

    # Create future dataframe
    future = model.make_future_dataframe(periods=days*24, freq='H')

    # Add regressors for future dates
    # For simplicity, use recent averages (in production, use weather forecasts)
    last_168h = df.tail(168)  # Last 7 days

    # Repeat last week's patterns for future
    future_hours = len(future) - len(df)
    for col in ['temperature', 'wind_speed', 'solar_radiation', 'hour', 'day_of_week', 'month']:
        # Fill historical values
        future.loc[:len(df)-1, col] = df[col].values

        # For future, use cyclic patterns
        if col == 'hour':
            future.loc[len(df):, col] = [h % 24 for h in range(future_hours)]
        elif col == 'day_of_week':
            start_dow = df.iloc[-1]['day_of_week']
            future.loc[len(df):, col] = [(start_dow + i // 24) % 7 for i in range(future_hours)]
        elif col == 'month':
            future.loc[len(df):, col] = df.iloc[-1]['month']
        else:
            # Use rolling average for weather variables
            avg_value = last_168h[col].mean()
            future.loc[len(df):, col] = avg_value

    # Make forecast
    forecast = model.predict(future)

    # Extract only future predictions
    future_forecast = forecast.iloc[len(df):]

    print(f"✅ Generated {len(future_forecast)} hourly forecasts")
    print(f"   Forecast range: {future_forecast['yhat'].min():.0f} - {future_forecast['yhat'].max():.0f} MW")

    return future_forecast


def save_model(model: Prophet, metrics: dict):
    """Save trained model and metadata"""
    # Save model
    joblib.dump(model, MODEL_PATH)
    print(f"💾 Model saved: {MODEL_PATH}")

    # Save metadata
    metadata = {
        'model_type': 'Prophet',
        'trained_at': datetime.now().isoformat(),
        'metrics': metrics,
        'target': 'demand_mw',
        'forecast_horizon': '7 days (168 hours)',
        'regressors': ['temperature', 'wind_speed', 'solar_radiation', 'hour', 'day_of_week', 'month']
    }

    metadata_path = MODEL_DIR / 'demand_forecast_metadata.json'
    with open(metadata_path, 'w') as f:
        json.dump(metadata, f, indent=2)

    print(f"💾 Metadata saved: {metadata_path}")


def load_model():
    """Load trained model"""
    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"Model not found: {MODEL_PATH}")

    model = joblib.load(MODEL_PATH)
    print(f"✅ Model loaded: {MODEL_PATH}")
    return model


def main():
    """Train and evaluate demand forecasting model"""
    print("="*60)
    print("🚀 DTMS Energy ML - Demand Forecasting")
    print("="*60)

    # Load data
    df_raw = load_historical_data()

    # Prepare for Prophet
    df = prepare_prophet_data(df_raw)

    # Train model
    model = train_prophet_model(df)

    # Evaluate
    metrics = evaluate_model(model, df, test_size=168)

    # Save model
    save_model(model, metrics)

    # Generate sample forecast
    forecast_7d = forecast_demand(model, df, days=7)

    # Show sample predictions
    print("\n📅 Sample 7-day forecast (next 24 hours):")
    print(forecast_7d[['ds', 'yhat', 'yhat_lower', 'yhat_upper']].head(24).to_string(index=False))

    print("\n✅ Demand forecasting model ready!")
    print(f"   Model: {MODEL_PATH}")
    print(f"   MAPE: {metrics['mape']:.2f}% (target: <5%)")


if __name__ == "__main__":
    main()
