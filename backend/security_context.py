class Scope:
    SELF = "self"
    TEAM = "team"
    ORG = "org"

ROLE_SCOPE_MAP = {
    "employee": "self",
    "manager": "team",
    "rh": "org",
    "admin": "org",
}

class SecurityContext:
    def __init__(self, matricule, role):
        self.matricule = matricule
        self.role = role
        self.scope = ROLE_SCOPE_MAP.get(role, "self")

    @classmethod
    def from_jwt(cls, payload):
        return cls(
            matricule=payload.get("matricule", ""),
            role=payload.get("role", "employee"),
        )