"""Agente 2: materializa el DDL e inspecciona information_schema."""
from src.db import relational


def run(script, dialect, log):
    log("[Agente 2] Aplicando DDL corregido en la base sandbox…")
    ignored = relational.apply_script(script, dialect)
    if ignored:
        log(f"[Agente 2] Se omitieron {ignored} INSERT del script (los datos los genera el poblador).")
    log("[Agente 2] Consultando information_schema…")
    schema = relational.introspect(dialect)
    n_fk = sum(len(t["fks"]) for t in schema["tables"].values())
    log(f"[Agente 2] ✓ {len(schema['tables'])} tablas, {n_fk} llaves foráneas verificadas.")
    return schema


def format_schema(schema):
    lines = []
    for name, t in schema["tables"].items():
        lines.append(f"TABLA {name}")
        for c in t["columns"]:
            extra = []
            if c["name"] in t["pk"]:
                extra.append("PK")
            if c.get("auto"):
                extra.append("AUTO")
            if not c["nullable"]:
                extra.append("NOT NULL")
            length = f"({c['maxlen']})" if c["maxlen"] else ""
            lines.append(f"    {c['name']:<22} {c['type']}{length} {' '.join(extra)}")
        for fk in t["fks"]:
            lines.append(f"    FK {fk['col']} -> {fk['ref_table']}.{fk['ref_col']}")
        for u in t["unique"]:
            lines.append(f"    UNIQUE ({', '.join(u)})")
        for ck in t["checks"]:
            lines.append(f"    CHECK {ck}")
        lines.append("")
    return "\n".join(lines)
