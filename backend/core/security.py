"""
core/security.py — JWT + bcrypt password hashing
"""

import os
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
from fastapi import HTTPException, Header

JWT_SECRET    = os.getenv("JWT_SECRET", "sib_secret_2025_change_in_production")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_H  = int(os.getenv("JWT_EXPIRE_HOURS", "8"))


# ── Password ───────────────────────────────────────────────────
def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt(12)).decode()


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode(), hashed.encode())
    except Exception:
        # Legacy: comparaison directe (old JSON DB passwords)
        return plain == hashed


# ── JWT ────────────────────────────────────────────────────────
def create_token(matricule: str, role: str = "employee") -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRE_H)
    payload = {
        "matricule": matricule,
        "role":      role,
        "exp":       exp,
        "iat":       datetime.now(timezone.utc),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "Token expiré — veuillez vous reconnecter")
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Token invalide")


def get_current_user(authorization: str = Header(...)) -> dict:
    """FastAPI dependency — retourne le payload JWT."""
    token = authorization.removeprefix("Bearer ").strip()
    return decode_token(token)
