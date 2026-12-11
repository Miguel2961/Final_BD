"""Agente 4: migración documental a MongoDB (embeber vs referenciar)."""
from src import config as C
from src.agents import common
from src.db import relational
from src.db.connections import mongo_client


def plan(schema):
    """Decide qué tablas se embeben en su padre. Devuelve (embedded {hijo: fk}, bridges, texto)."""
    tables = schema["tables"]
    bridges = {t for t, i in tables.items() if common.is_bridge(i)}
    refs = common.referenced_by(schema)
    embedded, notes = {}, []
    for t, info in tables.items():
        if t in bridges or len(info["fks"]) != 1 or refs[t]:
            continue
        fk = info["fks"][0]
        if fk["ref_table"] == t or fk["ref_table"] in bridges:
            continue
        if fk["col"] in info["pk"] or not next(c for c in info["columns"] if c["name"] == fk["col"])["nullable"]:
            embedded[t] = fk
    for t, fk in embedded.items():
        notes.append(f"EMBEBIDO: '{t}' dentro de '{fk['ref_table']}' (relación 1:N fuerte: depende de un único padre, "
                     f"{fk['col']} es obligatorio y nadie más lo referencia).")
    for t in bridges:
        ends = [f"{f['ref_table']}" for f in tables[t]["fks"]]
        notes.append(f"REFERENCIA: '{t}' es una relación N:M entre {', '.join(ends)}; queda como colección propia "
                     f"con referencias (conserva los atributos de la relación).")
    for t, info in tables.items():
        if t in embedded or t in bridges:
            continue
        for fk in info["fks"]:
            if fk["ref_table"] not in embedded:
                notes.append(f"REFERENCIA: '{t}.{fk['col']}' guarda el _id de '{fk['ref_table']}' "
                             f"(entidad independiente, evita duplicar datos).")
        if not info["fks"]:
            notes.append(f"COLECCIÓN INDEPENDIENTE: '{t}' no depende de otras tablas.")
    return embedded, bridges, notes


def run(dialect, schema, log, run_id):
    tables = schema["tables"]
    embedded, bridges, notes = plan(schema)
    log("[Agente 4] Leyendo datos del motor relacional…")
    data = {t: relational.fetch_all(dialect, t) for t in tables}

    children = {}
    for child, fk in embedded.items():
        grouped = {}
        for r in data[child]:
            sub = {k: common.safe_value(v) for k, v in r.items() if k != fk["col"]}
            grouped.setdefault(r[fk["col"]], []).append(sub)
        children.setdefault(fk["ref_table"], []).append((child, fk, grouped))

    target_db = common.target_name(C.MONGO_DB, run_id, max_length=48)
    client = mongo_client()
    try:
        db = client[target_db]
        summary = {}
        for t, info in tables.items():
            if t in embedded:
                continue
            docs = []
            for r in data[t]:
                d = {k: common.safe_value(v) for k, v in r.items()}
                if len(info["pk"]) == 1:
                    d = {"_id": d.pop(info["pk"][0]), **d}
                for child, fk, grouped in children.get(t, []):
                    d[child] = grouped.get(r[fk["ref_col"]], [])
                docs.append(d)
            if docs:
                db[t].insert_many(docs)
            for fk in info["fks"]:
                if fk["col"] in docs[0] if docs else False:
                    db[t].create_index(fk["col"])
            actual_count = db[t].count_documents({})
            if actual_count != len(docs):
                raise RuntimeError(
                    f"MongoDB verificó {actual_count} documentos en {t}; se esperaban {len(docs)}."
                )
            summary[t] = actual_count
            log(f"[Agente 4] Colección '{t}': {actual_count} documentos"
                + (f" (con {', '.join(c for c, _, _ in children[t])} embebido)" if t in children else ""))
    finally:
        client.close()
    log("[Agente 4] ✓ Migración a MongoDB completada.")
    return {"database": target_db, "collections": summary, "justification": notes}
