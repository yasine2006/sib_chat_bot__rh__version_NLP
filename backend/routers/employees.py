"""Employees router — CRUD for all HR entities."""
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends
from core.database import get_db
from core.security import get_current_user
from core.models import EmployeeUpdate, LeaveUpdate, SalaryUpdate, LogisticsUpdate
from core.serialization import serialize
from services.hr_service import fetch_employee

router = APIRouter()


@router.get("/api/employees")
async def list_employees(user=Depends(get_current_user), conn=Depends(get_db)):
    if user.get("role") not in ("rh", "admin", "manager"):
        raise HTTPException(403, "Accès non autorisé")
    rows = await conn.fetch("SELECT * FROM employees ORDER BY matricule")
    return [serialize({k: v for k, v in dict(r).items() if k != "password_hash"}) for r in rows]


@router.get("/api/employees/{matricule}")
async def get_employee(matricule: str, user=Depends(get_current_user), conn=Depends(get_db)):
    if user["matricule"] != matricule and user.get("role") not in ("rh", "admin", "manager"):
        raise HTTPException(403, "Accès non autorisé")
    emp = await fetch_employee(conn, matricule.upper())
    if not emp:
        raise HTTPException(404, "Employé introuvable")
    return serialize({k: v for k, v in emp.items() if k != "password_hash"})


@router.patch("/api/employees/{matricule}")
async def update_employee(matricule: str, body: EmployeeUpdate,
                          user=Depends(get_current_user), conn=Depends(get_db)):
    if user.get("role") not in ("rh", "admin"):
        raise HTTPException(403, "Réservé aux RH/Admin")
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(400, "Aucune donnée à mettre à jour")
    fields = ", ".join(f"{k} = ${i+2}" for i, k in enumerate(updates))
    await conn.execute(f"UPDATE employees SET {fields} WHERE matricule = $1",
                       matricule.upper(), *list(updates.values()))
    return {"message": "Employé mis à jour", "matricule": matricule.upper()}


@router.get("/api/leaves/{matricule}")
async def get_leaves(matricule: str, annee: Optional[int] = None,
                     user=Depends(get_current_user), conn=Depends(get_db)):
    from datetime import date as dt
    annee = annee or dt.today().year
    if user["matricule"] != matricule and user.get("role") not in ("rh", "admin", "manager"):
        raise HTTPException(403, "Accès non autorisé")
    row = await conn.fetchrow("SELECT * FROM leaves WHERE matricule = $1 AND annee = $2",
                               matricule.upper(), annee)
    if not row:
        raise HTTPException(404, "Données de congés introuvables")
    return serialize(dict(row))


@router.patch("/api/leaves/{matricule}")
async def update_leaves(matricule: str, body: LeaveUpdate,
                        user=Depends(get_current_user), conn=Depends(get_db)):
    if user.get("role") not in ("rh", "admin"):
        raise HTTPException(403, "Réservé aux RH/Admin")
    from datetime import date as dt
    annee = dt.today().year
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(400, "Rien à mettre à jour")
    fields = ", ".join(f"{k} = ${i+3}" for i, k in enumerate(updates))
    await conn.execute(f"UPDATE leaves SET {fields} WHERE matricule = $1 AND annee = $2",
                       matricule.upper(), annee, *list(updates.values()))
    return {"message": "Congés mis à jour"}


@router.get("/api/salary/{matricule}")
async def get_salary(matricule: str, user=Depends(get_current_user), conn=Depends(get_db)):
    if user["matricule"] != matricule and user.get("role") not in ("rh", "admin"):
        raise HTTPException(403, "Accès non autorisé")
    row = await conn.fetchrow("SELECT * FROM salaries WHERE matricule = $1", matricule.upper())
    if not row:
        raise HTTPException(404, "Données de salaire introuvables")
    sal = dict(row)
    primes = await conn.fetch("SELECT * FROM salary_primes WHERE matricule = $1", matricule.upper())
    sal["primes"] = [dict(p) for p in primes]
    return serialize(sal)


@router.patch("/api/salary/{matricule}")
async def update_salary(matricule: str, body: SalaryUpdate,
                        user=Depends(get_current_user), conn=Depends(get_db)):
    if user.get("role") not in ("rh", "admin"):
        raise HTTPException(403, "Réservé aux RH/Admin")
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(400, "Rien à mettre à jour")
    fields = ", ".join(f"{k} = ${i+2}" for i, k in enumerate(updates))
    await conn.execute(f"UPDATE salaries SET {fields} WHERE matricule = $1",
                       matricule.upper(), *list(updates.values()))
    return {"message": "Salaire mis à jour"}


@router.get("/api/assignments/{matricule}")
async def get_assignments(matricule: str, user=Depends(get_current_user), conn=Depends(get_db)):
    if user["matricule"] != matricule and user.get("role") not in ("rh", "admin", "manager"):
        raise HTTPException(403, "Accès non autorisé")
    rows = await conn.fetch("SELECT * FROM assignments WHERE matricule = $1 ORDER BY date_debut DESC",
                            matricule.upper())
    return [serialize(dict(r)) for r in rows]


@router.get("/api/logistics/{matricule}")
async def get_logistics(matricule: str, user=Depends(get_current_user), conn=Depends(get_db)):
    if user["matricule"] != matricule and user.get("role") not in ("rh", "admin"):
        raise HTTPException(403, "Accès non autorisé")
    row = await conn.fetchrow("SELECT * FROM logistics WHERE matricule = $1", matricule.upper())
    if not row:
        raise HTTPException(404, "Logistique introuvable")
    return serialize(dict(row))


@router.patch("/api/logistics/{matricule}")
async def update_logistics(matricule: str, body: LogisticsUpdate,
                           user=Depends(get_current_user), conn=Depends(get_db)):
    if user.get("role") not in ("rh", "admin"):
        raise HTTPException(403, "Réservé aux RH/Admin")
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(400, "Rien à mettre à jour")
    fields = ", ".join(f"{k} = ${i+2}" for i, k in enumerate(updates))
    await conn.execute(f"UPDATE logistics SET {fields} WHERE matricule = $1",
                       matricule.upper(), *list(updates.values()))
    return {"message": "Logistique mise à jour"}


@router.get("/api/contracts/{matricule}")
async def get_contracts(matricule: str, user=Depends(get_current_user), conn=Depends(get_db)):
    if user["matricule"] != matricule and user.get("role") not in ("rh", "admin", "manager"):
        raise HTTPException(403, "Accès non autorisé")
    rows = await conn.fetch("SELECT * FROM contracts WHERE matricule = $1 ORDER BY date_debut DESC",
                            matricule.upper())
    return [serialize(dict(r)) for r in rows]
