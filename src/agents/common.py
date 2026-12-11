"""Utilidades de modelado compartidas por los agentes NoSQL."""
import base64
import datetime as dt
import re
import uuid
from decimal import Decimal


def is_bridge(info):
    """Tabla puente N:M: ≥2 FK y (PK formada solo por FK, o pocas columnas propias)."""
    fks = info["fks"]
    if len(fks) < 2:
        return False
    fk_cols = {f["col"] for f in fks}
    pk = set(info["pk"])
    own = [c for c in info["columns"] if c["name"] not in fk_cols and c["name"] not in pk]
    return (bool(pk) and pk <= fk_cols) or len(own) <= 2


def referenced_by(schema):
    ref = {t: set() for t in schema["tables"]}
    for t, info in schema["tables"].items():
        for fk in info["fks"]:
            if fk["ref_table"] != t and fk["ref_table"] in ref:
                ref[fk["ref_table"]].add(t)
    return ref


def to_label(name):
    return "".join(p.capitalize() for p in re.split(r"[_\W]+", name) if p)


def target_name(base, run_id, max_length=48):
    base = re.sub(r"[^a-zA-Z0-9_]", "_", base).strip("_").lower() or "migration"
    suffix = re.sub(r"[^a-zA-Z0-9_]", "", run_id).lower()[:max_length - 1]
    return base[:max_length - len(suffix) - 1] + "_" + suffix


def safe_value(v, iso=False):
    """Convierte tipos SQL a tipos serializables."""
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, uuid.UUID):
        return str(v)
    if isinstance(v, (bytes, bytearray, memoryview)):
        return base64.b64encode(bytes(v)).decode()
    if isinstance(v, dt.datetime):
        return v.isoformat() if iso else v
    if isinstance(v, dt.date):
        return v.isoformat() if iso else dt.datetime(v.year, v.month, v.day)
    if isinstance(v, (dt.time, dt.timedelta)):
        return str(v)
    return v
