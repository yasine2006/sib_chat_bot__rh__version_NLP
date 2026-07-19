"""JSON serialization helpers for asyncpg types."""
import json
import uuid
from decimal import Decimal


class SafeEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        if isinstance(obj, uuid.UUID):
            return str(obj)
        if hasattr(obj, "isoformat"):
            return obj.isoformat()
        return super().default(obj)


def safe_json_dumps(obj):
    return json.dumps(obj, cls=SafeEncoder)


def serialize(data):
    """Convert asyncpg types to JSON-safe dicts."""
    if not data:
        return None
    if isinstance(data, dict):
        result = {}
        for k, v in data.items():
            if hasattr(v, "isoformat"):
                result[k] = v.isoformat()
            elif isinstance(v, Decimal):
                result[k] = float(v)
            elif isinstance(v, uuid.UUID):
                result[k] = str(v)
            else:
                result[k] = v
        return result
    if isinstance(data, list):
        return [serialize(item) for item in data]
    return data


def serialize_employee(emp: dict) -> dict:
    if not emp:
        return None
    safe = {k: v for k, v in emp.items() if k != "password_hash"}
    return serialize(safe)
