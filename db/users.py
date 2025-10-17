"""
User database operations
"""

import uuid
from datetime import datetime
from typing import Optional

# In-memory storage for demo (use SQLAlchemy models in production)
users_db = {
    "demo@dtms.energy": {
        "id": "demo-user-123",
        "email": "demo@dtms.energy",
        "password_hash": "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5NU2NWh9.QZ6K",  # "demo123"
        "full_name": "Demo User",
        "created_at": datetime.now()
    }
}

async def create_user(email: str, password_hash: str, full_name: str) -> Optional[dict]:
    """Create new user"""
    if email in users_db:
        return None

    user = {
        "id": str(uuid.uuid4()),
        "email": email,
        "password_hash": password_hash,
        "full_name": full_name,
        "created_at": datetime.now()
    }

    users_db[email] = user
    return user

async def get_user_by_email(email: str) -> Optional[dict]:
    """Get user by email"""
    return users_db.get(email)

async def get_user_by_id(user_id: str) -> Optional[dict]:
    """Get user by ID"""
    for user in users_db.values():
        if user["id"] == user_id:
            return user
    return None
