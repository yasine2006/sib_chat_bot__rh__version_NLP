"""Pydantic schemas for SIB Chatbot RH."""
from typing import Optional
from pydantic import BaseModel


class LoginRequest(BaseModel):
    matricule: str
    password: str


class ChatRequest(BaseModel):
    question: str
    lang: str = "fr"
    session_id: Optional[str] = None


class ChatRequestV2(BaseModel):
    message: str
    lang: str = "fr"
    session_id: Optional[str] = None


class EmployeeUpdate(BaseModel):
    nom: Optional[str] = None
    prenom: Optional[str] = None
    email: Optional[str] = None
    telephone: Optional[str] = None
    poste: Optional[str] = None
    departement: Optional[str] = None
    is_active: Optional[bool] = None
    role: Optional[str] = None


class LeaveUpdate(BaseModel):
    total: Optional[int] = None
    pris: Optional[int] = None
    planifie: Optional[int] = None


class SalaryUpdate(BaseModel):
    base: Optional[float] = None
    jour_versement: Optional[int] = None


class ContractUpdate(BaseModel):
    type: Optional[str] = None
    date_debut: Optional[str] = None
    date_fin: Optional[str] = None
    departement: Optional[str] = None
    statut: Optional[str] = None


class LogisticsUpdate(BaseModel):
    vehicule: Optional[str] = None
    immatriculation: Optional[str] = None
    permis_expiry: Optional[str] = None
    visite_expiry: Optional[str] = None
    carte_carburant: Optional[str] = None
    telephone_pro: Optional[str] = None
