"""
API Routers for DTMS Energy Platform
Consolidated from multiple services into single backend
"""

from .auth import router as auth_router
from .energy import router as energy_router
from .scenarios import router as scenarios_router
from .upload import router as upload_router
from .ml_forecasting import router as ml_router
from .simulation import router as simulation_router
from .analytics import router as analytics_router
from .alerts import router as alerts_router
from .historical import router as historical_router
from .websocket import manager as websocket_manager

__all__ = [
    'auth_router',
    'energy_router',
    'scenarios_router',
    'upload_router',
    'ml_router',
    'simulation_router',
    'analytics_router',
    'alerts_router',
    'historical_router',
    'websocket_manager'
]
