"""
core/database.py — Connexion PostgreSQL avec pool asyncpg
"""

import os
import asyncpg
from typing import Optional

# ── Config depuis variables d'environnement ────────────────────
DB_CONFIG = {
    "host":     os.getenv("DB_HOST", "localhost"),
    "port":     int(os.getenv("DB_PORT", "5432")),
    "database": os.getenv("DB_NAME", "sib_rh"),
    "user":     os.getenv("DB_USER", "sib_user"),
    "password": os.getenv("DB_PASSWORD", "sib_password"),
}

DSN = "postgresql://{user}:{password}@{host}:{port}/{database}".format(**DB_CONFIG)

_pool: Optional[asyncpg.Pool] = None


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            dsn=DSN,
            min_size=2,
            max_size=10,
            command_timeout=60,
        )
    return _pool


async def close_pool():
    global _pool
    if _pool:
        await _pool.close()
        _pool = None


async def get_db():
    """FastAPI dependency — retourne une connexion du pool."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        yield conn
