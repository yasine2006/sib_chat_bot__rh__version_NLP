"""
security_context.py — SecurityContext for chatbot
Extends JWT to include scope (self, team, org)
"""

from dataclasses import dataclass
from enum import Enum


class Scope(Enum):
    SELF = "self"      # ghir rasso
    TEAM = "team"      # l-equipe dyalo
    ORG = "org"        # ga3 l-mojtama3


# Role → Scope mapping
ROLE_SCOPE_MAP = {
    "employee": Scope.SELF,
    "manager": Scope.TEAM,
    "rh": Scope.ORG,
    "admin": Scope.ORG,
}


@dataclass
class SecurityContext:
    matricule: str
    role: str
    scope: Scope

    @classmethod
    def from_jwt(cls, jwt_payload: dict) -> "SecurityContext":
        """
        Khassek t-dir SecurityContext men JWT payload.
        JWT fih: matricule, role
        """
        matricule = jwt_payload.get("matricule", "")
        role = jwt_payload.get("role", "employee")
        scope = ROLE_SCOPE_MAP.get(role, Scope.SELF)

        return cls(matricule=matricule, role=role, scope=scope)

    def can_view_own_data(self) -> bool:
        """Wach y-t-t7ell y-chuf data dyalo?"""
        return True  # dima

    def can_view_team_data(self) -> bool:
        """Wach y-t-t7ell y-chuf data dial l-equipe?"""
        return self.scope in (Scope.TEAM, Scope.ORG)

    def can_view_org_data(self) -> bool:
        """Wach y-t-t7ell y-chuf ga3 l-ma3loumat?"""
        return self.scope == Scope.ORG

    def get_scope_description(self) -> str:
        """Y-dir l-description dyal l-scope."""
        if self.scope == Scope.SELF:
            return "Ghir l-ma3loumat dyalek"
        elif self.scope == Scope.TEAM:
            return "L-ma3loumat dial l-equipe dyalek"
        else:
            return "Ga3 l-ma3loumat"
