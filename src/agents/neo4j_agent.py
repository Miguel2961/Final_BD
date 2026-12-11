"""Agente 6: migración a grafos (Neo4j)."""
import re

from src.agents import common
from src.db import relational
from src.db.connections import neo4j_driver

BATCH = 500


def _rel(name):
    return re.sub(r"\W", "_", name).upper()


def _nid(row, pk, idx, migration_id):
    row_id = "|".join(str(row[c]) for c in pk) if pk else f"row{idx}"
    return f"{migration_id}|{row_id}"


def _batches(rows):
    for i in range(0, len(rows), BATCH):
        yield rows[i:i + BATCH]


def run(dialect, schema, log, migration_id):
    tables = schema["tables"]
    bridges = {t for t, i in tables.items() if common.is_bridge(i)}
    data = {t: relational.fetch_all(dialect, t) for t in tables}
    notes, nodes_ct, rels_ct = [], {}, {}
    drv = neo4j_driver()
    try:
        with drv.session() as s:
            for t, info in tables.items():
                if t in bridges:
                    continue
                label = common.to_label(t)
                fk_cols = {f["col"] for f in info["fks"]} - set(info["pk"])
                rows = []
                for i, r in enumerate(data[t]):
                    props = {k: common.safe_value(v, iso=True) for k, v in r.items() if k not in fk_cols}
                    props["_nid"] = _nid(r, info["pk"], i, migration_id)
                    props["_migration_id"] = migration_id
                    rows.append(props)
                s.run(f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:{label}) REQUIRE n._nid IS UNIQUE")
                for b in _batches(rows):
                    s.run(f"UNWIND $rows AS row CREATE (n:{label}) SET n = row", rows=b)
                actual = s.run(
                    f"MATCH (n:{label}) WHERE n._migration_id = $migration_id "
                    "RETURN count(n) AS count",
                    migration_id=migration_id,
                ).single()["count"]
                if actual != len(rows):
                    raise RuntimeError(
                        f"Neo4j verificó {actual} nodos :{label}; se esperaban {len(rows)}."
                    )
                nodes_ct[label] = actual
                notes.append(f"NODO :{label} ← tabla '{t}' ({actual} nodos). "
                             + (f"Las FK {sorted(fk_cols)} se convirtieron en relaciones, no en propiedades." if fk_cols else ""))
                log(f"[Agente 6] Nodos :{label}: {actual}")

            for t, info in tables.items():
                if t in bridges:
                    continue
                for fk in info["fks"]:
                    child, parent = common.to_label(t), common.to_label(fk["ref_table"])
                    same = [f for f in info["fks"] if f["ref_table"] == fk["ref_table"]]
                    rtype = "PERTENECE_A" if len(same) == 1 else _rel(fk["col"])
                    s.run(f"CREATE INDEX IF NOT EXISTS FOR (n:{parent}) ON (n.`{fk['ref_col']}`)")
                    pairs = [{"a": _nid(r, info["pk"], i, migration_id), "b": r[fk["col"]]}
                             for i, r in enumerate(data[t]) if r[fk["col"]] is not None]
                    for b in _batches(pairs):
                        s.run(f"UNWIND $rows AS r MATCH (a:{child} {{_nid: r.a}}) "
                              f"MATCH (b:{parent} {{`{fk['ref_col']}`: r.b}}) "
                              f"CREATE (a)-[x:{rtype}]->(b) SET x._migration_id = $migration_id",
                              rows=b, migration_id=migration_id)
                    key = f"(:{child})-[:{rtype}]->(:{parent})"
                    actual = s.run(
                        f"MATCH (:{child})-[r:{rtype}]->(:{parent}) "
                        "WHERE r._migration_id = $migration_id "
                        "RETURN count(r) AS count",
                        migration_id=migration_id,
                    ).single()["count"]
                    rels_ct[key] = actual
                    notes.append(f"RELACIÓN {key} ← FK {t}.{fk['col']} → {fk['ref_table']}.{fk['ref_col']}")
                    log(f"[Agente 6] Relaciones {key}: {actual}")

            for t in bridges:
                info = tables[t]
                a, b = info["fks"][0], info["fks"][1]
                la, lb = common.to_label(a["ref_table"]), common.to_label(b["ref_table"])
                skip = {f["col"] for f in info["fks"]}
                rtype = _rel(t)
                for lab, fk in ((la, a), (lb, b)):
                    s.run(f"CREATE INDEX IF NOT EXISTS FOR (n:{lab}) ON (n.`{fk['ref_col']}`)")
                rows = [{"a": r[a["col"]], "b": r[b["col"]],
                         "props": {k: common.safe_value(v, iso=True) for k, v in r.items() if k not in skip and v is not None}}
                        for r in data[t] if r[a["col"]] is not None and r[b["col"]] is not None]
                for bt in _batches(rows):
                    s.run(f"UNWIND $rows AS r MATCH (a:{la} {{`{a['ref_col']}`: r.a}}) "
                          f"MATCH (b:{lb} {{`{b['ref_col']}`: r.b}}) "
                          f"CREATE (a)-[x:{rtype}]->(b) SET x = r.props "
                          "SET x._migration_id = $migration_id",
                          rows=bt, migration_id=migration_id)
                key = f"(:{la})-[:{rtype}]->(:{lb})"
                actual = s.run(
                    f"MATCH (:{la})-[r:{rtype}]->(:{lb}) "
                    "WHERE r._migration_id = $migration_id "
                    "RETURN count(r) AS count",
                    migration_id=migration_id,
                ).single()["count"]
                rels_ct[key] = actual
                extra = [c["name"] for c in info["columns"] if c["name"] not in skip]
                notes.append(f"RELACIÓN {key} ← tabla puente '{t}' (N:M) con propiedades {extra}")
                log(f"[Agente 6] Relaciones {key}: {actual}")
    finally:
        drv.close()
    log("[Agente 6] ✓ Migración a Neo4j completada.")
    return {"migration_id": migration_id, "nodes": nodes_ct, "relationships": rels_ct,
            "justification": notes}
