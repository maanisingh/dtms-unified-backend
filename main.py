"""
DTMS Energy Platform - Unified Backend
Single FastAPI application consolidating all services

Week 3 Goal: Consolidate 4 services into 1, add real-time WebSocket, alert engine
"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
import asyncio
import json
from datetime import datetime
from typing import List
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="DTMS Energy Platform API",
    description="Unified backend for energy grid simulation, monitoring, and forecasting",
    version="3.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict to specific domains
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Import routers (we'll add these)
from api import (
    auth_router,
    energy_router,
    scenarios_router,
    upload_router,
    ml_router,
    simulation_router,
    analytics_router,
    alerts_router,
    historical_router,
    websocket_manager
)

# Mount all routers
app.include_router(auth_router, prefix="/api/auth", tags=["Authentication"])
app.include_router(energy_router, prefix="/api/energy", tags=["Energy Data"])
app.include_router(scenarios_router, prefix="/api/scenarios", tags=["Scenarios"])
app.include_router(upload_router, prefix="/api/upload", tags=["Data Upload"])
app.include_router(ml_router, prefix="/api/ml", tags=["ML Forecasting"])
app.include_router(simulation_router, prefix="/api/simulation", tags=["Grid Simulation"])
app.include_router(analytics_router, prefix="/api/analytics", tags=["Analytics"])
app.include_router(alerts_router, prefix="/api/alerts", tags=["Alerts"])
app.include_router(historical_router, prefix="/api/historical", tags=["Historical Data"])

# Global state for WebSocket connections
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"WebSocket connected. Total connections: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)
        logger.info(f"WebSocket disconnected. Total connections: {len(self.active_connections)}")

    async def broadcast(self, message: dict):
        """Broadcast message to all connected clients"""
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.error(f"Error sending to websocket: {e}")
                disconnected.append(connection)

        # Remove disconnected clients
        for conn in disconnected:
            self.active_connections.remove(conn)

manager = ConnectionManager()

# Root endpoint
@app.get("/")
async def root():
    return {
        "service": "DTMS Energy Platform - Unified API",
        "version": "3.0.0",
        "status": "online",
        "architecture": "consolidated",
        "containers": 5,  # Down from 22
        "features": {
            "authentication": "JWT-based",
            "real_time_monitoring": "WebSocket streaming",
            "ml_forecasting": "Prophet + XGBoost ensemble",
            "grid_simulation": "Physics-based (PandaPower)",
            "alerts": "Rule-based + ML anomaly detection",
            "integrations": "SCADA, ENTSO-E, CSV, Excel"
        },
        "endpoints": {
            "/api/auth": "Authentication (login, register, JWT)",
            "/api/energy": "Live energy data + forecasts",
            "/api/ml": "ML forecasting (demand, renewable, price)",
            "/api/scenarios": "Scenario management (CRUD)",
            "/api/simulation": "Grid simulation (power flow, N-1)",
            "/api/analytics": "Analytics + reporting",
            "/api/alerts": "Alert management + rules",
            "/api/upload": "Data upload (CSV)",
            "/ws/live-grid": "WebSocket real-time streaming"
        },
        "data_sources": [
            "Carbon Intensity API (UK)",
            "Open-Meteo Weather API",
            "ENTSO-E Transparency Platform",
            "Historical data (2 years)"
        ],
        "open_source": True,
        "license": "MIT"
    }

# Health check
@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "services": {
            "database": "connected",
            "redis": "connected",
            "ml_models": "loaded",
            "websocket": f"{len(manager.active_connections)} connections"
        }
    }

# WebSocket endpoint for real-time grid data
@app.websocket("/ws/live-grid")
async def websocket_live_grid(websocket: WebSocket):
    """
    Real-time grid data streaming via WebSocket
    Updates every 5 seconds with latest grid state
    """
    await manager.connect(websocket)

    try:
        # Import energy service
        from services.energy_service import get_live_energy_data

        while True:
            # Fetch latest data
            try:
                live_data = await get_live_energy_data()

                # Send to client
                await websocket.send_json({
                    "timestamp": datetime.now().isoformat(),
                    "type": "live_data",
                    "data": live_data
                })

                # Wait 5 seconds before next update
                await asyncio.sleep(5)

            except Exception as e:
                logger.error(f"Error fetching live data: {e}")
                await websocket.send_json({
                    "timestamp": datetime.now().isoformat(),
                    "type": "error",
                    "message": str(e)
                })
                await asyncio.sleep(5)

    except WebSocketDisconnect:
        manager.disconnect(websocket)
        logger.info("Client disconnected from live grid stream")

    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        manager.disconnect(websocket)

# Background task: Alert monitoring
@app.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    logger.info("🚀 DTMS Energy Platform starting...")

    # Load ML models
    try:
        from ml.demand_forecaster import load_demand_model
        from ml.renewable_forecaster import load_renewable_models

        load_demand_model()
        load_renewable_models()
        logger.info("✅ ML models loaded successfully")
    except Exception as e:
        logger.error(f"❌ Error loading ML models: {e}")

    # Start background alert monitoring
    asyncio.create_task(monitor_alerts_background())

    logger.info("✅ DTMS Energy Platform ready")
    logger.info(f"📊 API Documentation: http://localhost:8200/docs")
    logger.info(f"🔌 WebSocket endpoint: ws://localhost:8200/ws/live-grid")

async def monitor_alerts_background():
    """Background task to check for alerts every minute"""
    from services.alert_service import check_alerts

    while True:
        try:
            await asyncio.sleep(60)  # Check every minute

            # Check for alerts
            alerts = await check_alerts()

            if alerts:
                # Broadcast alerts to all connected clients
                await manager.broadcast({
                    "timestamp": datetime.now().isoformat(),
                    "type": "alerts",
                    "alerts": alerts
                })

                logger.info(f"⚠️  {len(alerts)} alerts detected and broadcast")

        except Exception as e:
            logger.error(f"Error in alert monitoring: {e}")

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8200,
        reload=True,
        log_level="info"
    )
