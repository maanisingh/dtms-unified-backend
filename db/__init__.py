"""
Database module
PostgreSQL + TimescaleDB connection
"""

from .connection import get_db, engine
from .users import create_user, get_user_by_email

__all__ = ['get_db', 'engine', 'create_user', 'get_user_by_email']
