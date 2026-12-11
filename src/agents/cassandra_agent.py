"""Agente 5: migración columnar a Cassandra (modelo desnormalizado por consultas)."""
import datetime as dt
import re
from decimal import Decimal

from src import config as C
from src.agents import common
from src.db import relational
from src.db.connections import cassandra_session


def cql_type(col):
    t = col["type"]
    if t in ("bigint", "bigserial"): return "bigint"
    if t in ("integer", "int", "smallint", "tinyint", "mediumint", "serial", "year", "bit"): return "int"
    if t in ("numeric", "decimal", "money"): return "decimal"
    if t in ("float", "double", "double precision", "real"): return "double"
    if t in ("boolean", "bool"): return "boolean"
    if t == "date": return "date"
    if t.startswith("time") and t not in ("timestamp", "timestamp without time zone", "timestamp with time zone"):
        return "time"
    if t in ("timestamp", "datetime", "timestamp without time zone", "timestamp with time zone"): return "timestamp"
    if "blob" in t or t in ("bytea", "binary", "varbinary"): return "blob"
    return "text"


def conv(v, ct):
    if v is None: return None
    if ct == "text": return str(v)
    if ct in ("int", "bigint"): return int(v)
    if ct == "decimal": return Decimal(str(v))
    if ct == "double": return float(v)
    if ct == "boolean": return bool(v)
    if ct == "date": return v.date() if isinstance(v, dt.datetime) else v
    if ct == "timestamp": return v if isinstance(v, dt.datetime) else dt.datetime(v.year, v.month, v.day)
    if ct == "time": return v if isinstance(v, dt.time) else (dt.datetime.min + v).time()
    if ct == "blob": return bytes(v)
    return v


def _n(name):
    return re.sub(r"\W", "_", name.lower())


def build_plans(schema, data):
    tables = schema["tables"]
    bridges = {t for t, i in tables.items() if common.is_bridge(i)}
    ctypes = {t: {c["name"]: cql_type(c) for c in i["columns"]} for t, i in tables.items()}
    plans, notes = [], []

    def add(name, table, extra_cols, part, clust, rows, why):
        cols = [(c["name"], ctypes[table][c["name"]]) for c in tables[table]["columns"]] + extra_cols
        plans.append({"name": _n(name), "cols": cols, "part": part, "clust": clust, "rows": rows})
        notes.append(f"Tabla '{_n(name)}': PARTITION KEY ({', '.join(part)})"
                     f"{', CLUSTERING (' + ', '.join(clust) + ')' if clust else ''} → {why}")

    for t, info in tables.items():
        pk = info["pk"] or [info["columns"][0]["name"]]
        if t not in bridges:
            add(f"{t}_por_{pk[0]}", t, [], [pk[0]], pk[1:], data[t],
                f"consulta de '{t}' por su identificador")
        for fk in info["fks"]:
            if t in bridges:
                continue
            parent = schema["tables"][fk["ref_table"]]
            pcols = [c["name"] for c in parent["columns"] if c["name"] not in parent["pk"]][:3]
            extra = [(f"{fk['ref_table']}_{p}", ctypes[fk["ref_table"]][p]) for p in pcols]
            lookup = {r[fk["ref_col"]]: r for r in data[fk["ref_table"]]}
            rows = []
            for r in data[t]:
                pr = lookup.get(r[fk["col"]], {})
                rows.append({**r, **{f"{fk['ref_table']}_{p}": pr.get(p) for p in pcols}})
            clust = [c for c in pk if c != fk["col"]]
            add(f"{t}_por_{fk['col']}", t, extra, [fk["col"]], clust, rows,
                f"listar '{t}' de un '{fk['ref_table']}' (sin JOIN: se desnormalizan atributos del padre)")
        if t in bridges:
            a, b = info["fks"][0], info["fks"][1]
            for this, other in ((a, b), (b, a)):
                clust = [other["col"]] + [c for c in pk if c not in (this["col"], other["col"])]
                add(f"{t}_por_{this['col']}", t, [], [this["col"]], clust, data[t],
                    f"navegar la relación N:M '{t}' partiendo de '{this['ref_table']}'")
    return plans, notes


def run(dialect, schema, log, run_id):
    data = {t: relational.fetch_all(dialect, t) for t in schema["tables"]}
    plans, notes = build_plans(schema, data)
    cluster, session = cassandra_session()
    ks = common.target_name(C.CASSANDRA_KEYSPACE, run_id)
    try:
        session.execute(
            f"CREATE KEYSPACE {ks} WITH replication = "
            "{'class':'SimpleStrategy','replication_factor':1}"
        )
        from cassandra.concurrent import execute_concurrent_with_args
        cql_log = [
            f"CREATE KEYSPACE {ks} WITH replication = "
            "{'class':'SimpleStrategy','replication_factor':1};"
        ]
        counts = {}
        for p in plans:
            names = [_n(c) for c, _ in p["cols"]]
            part, clust = [_n(c) for c in p["part"]], [_n(c) for c in p["clust"]]
            pk_sql = f"(({', '.join(chr(34) + c + chr(34) for c in part)})" + \
                     "".join(f', "{c}"' for c in clust) + ")"
            ddl = (f'CREATE TABLE "{ks}"."{p["name"]}" (' +
                   ", ".join(f'"{n}" {t}' for n, (_, t) in zip(names, p["cols"])) + f", PRIMARY KEY {pk_sql})")
            session.execute(ddl)
            cql_log.append(ddl + ";")
            ps = session.prepare(f'INSERT INTO "{ks}"."{p["name"]}" ({", ".join(chr(34) + n + chr(34) for n in names)}) '
                                 f'VALUES ({", ".join("?" * len(names))})')
            key_idx = [names.index(c) for c in part + clust]
            params = []
            for r in p["rows"]:
                vals = [conv(r.get(orig), t) for orig, t in p["cols"]]
                if all(vals[i] is not None for i in key_idx):
                    params.append(vals)
            if params:
                execute_concurrent_with_args(session, ps, params, concurrency=50, raise_on_first_error=True)
            counts[p["name"]] = session.execute(
                f'SELECT COUNT(*) FROM "{ks}"."{p["name"]}"'
            ).one()[0]
            expected = len(params)
            if counts[p["name"]] != expected:
                raise RuntimeError(
                    f"Cassandra verificó {counts[p['name']]} filas en {p['name']}; "
                    f"se esperaban {expected}."
                )
            log(f"[Agente 5] Tabla CQL '{p['name']}': {counts[p['name']]} filas")
    finally:
        cluster.shutdown()
    log("[Agente 5] ✓ Migración a Cassandra completada.")
    return {"keyspace": ks, "tables": counts, "cql": cql_log, "justification": notes}
