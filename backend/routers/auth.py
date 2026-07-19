"""Auth router — Login, /me."""
import uuid
from fastapi import APIRouter, HTTPException, Depends
from core.database import get_db
from core.security import verify_password, create_token, get_current_user
from core.models import LoginRequest
from core.serialization import serialize
from services.hr_service import fetch_employee

router = APIRouter()


@router.post("/api/login")
async def login(body: LoginRequest, conn=Depends(get_db)):
    mat = body.matricule.upper().strip()
    row = await conn.fetchrow(
        "SELECT * FROM employees WHERE matricule = $1 AND is_active = TRUE", mat
    )
    if not row:
        raise HTTPException(401, "Matricule introuvable")
    emp = dict(row)
    if not verify_password(body.password, emp["password_hash"]):
        raise HTTPException(401, "Mot de passe incorrect")
    session_id = str(uuid.uuid4())
    token = create_token(emp["matricule"], emp.get("role", "employee"))
    safe = serialize({k: v for k, v in emp.items() if k != "password_hash"})
    return {"token": token, "employee": safe, "session_id": session_id}


@router.get("/api/me")
async def me(user=Depends(get_current_user), conn=Depends(get_db)):
    emp = await fetch_employee(conn, user["matricule"])
    if not emp:
        raise HTTPException(404, "Employé introuvable")
    return serialize({k: v for k, v in emp.items() if k != "password_hash"})
