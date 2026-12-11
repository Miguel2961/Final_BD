"""Agente 3: poblado sintético con integridad referencial."""
import json
import math
import os
import random
import re
import uuid
from graphlib import TopologicalSorter, CycleError
from faker import Faker

from src.db import relational
from src.db.connections import relational_conn

fake = Faker("es_ES")
INTS = {"integer", "int", "smallint", "bigint", "tinyint", "mediumint", "serial", "bigserial", "year"}
DECS = {"numeric", "decimal", "float", "double", "double precision", "real", "money"}
TIMES = {"timestamp", "datetime", "timestamp without time zone", "timestamp with time zone"}
PERSON_TABLES = re.compile(r"client|usuari|estudiant|emplead|person|profes|pacient|autor|docent|alumn|user|custom|student", re.I)


def parse_checks(clauses):
    """Extrae reglas simples (rangos / listas) de las cláusulas CHECK."""
    rules = {}
    for raw in clauses:
        c = raw.replace("`", "").replace('"', "")
        choices = re.findall(r"'((?:[^']|'')*)'", c)
        m = re.match(r"^[\s(]*(\w+)", c)
        if choices and m and re.search(r"\bANY\b|\bIN\b", c, re.I):
            rules.setdefault(m.group(1), {})["choices"] = choices
            continue
        c2 = re.sub(r"::[a-z ]+", "", c, flags=re.I).replace("(", "").replace(")", "")
        for col, a, b in re.findall(r"(\w+)\s+BETWEEN\s+(-?[\d.]+)\s+AND\s+(-?[\d.]+)", c2, re.I):
            rules.setdefault(col, {}).update(min=float(a), max=float(b))
        for col, op, val in re.findall(r"(\w+)\s*(>=|<=|>|<)\s*(-?\d+(?:\.\d+)?)", c2):
            r, v = rules.setdefault(col, {}), float(val)
            step = 1 if "." not in val else 0.01
            if op == ">=": r["min"] = v
            elif op == ">": r["min"] = v + step
            elif op == "<=": r["max"] = v
            else: r["max"] = v - step
    return rules


def _text_by_name(name, table):
    n = name.lower()
    if "email" in n or "correo" in n: return fake.email()
    if re.search(r"apellido|last_?name", n): return fake.last_name()
    if re.search(r"nombre|name", n):
        return fake.name() if PERSON_TABLES.search(table) else (fake.word().capitalize() + " " + fake.word())
    if re.search(r"tel|phone|celular|movil", n): return fake.phone_number()
    if re.search(r"direcc|address|calle", n): return fake.street_address()
    if re.search(r"ciudad|city|municip|departamento|estado_geo", n): return fake.city()
    if re.search(r"pais|country", n): return fake.country()
    if re.search(r"descrip|comentar|observ|detalle|texto|nota_|resumen", n): return fake.sentence()
    if re.search(r"url|sitio|web", n): return fake.url()
    if re.search(r"cedula|dni|document|identific|nit", n): return str(random.randint(10**7, 10**10))
    if re.search(r"codigo|code|sku|isbn", n): return fake.bothify("??-####").upper()
    if re.search(r"titulo|title", n): return fake.sentence(nb_words=4).rstrip(".")
    if re.search(r"estado|status", n): return random.choice(["activo", "inactivo", "pendiente"])
    if re.search(r"genero|sexo", n): return random.choice(["M", "F"])
    if re.search(r"semestre|periodo", n): return f"{random.randint(2020, 2026)}-{random.randint(1, 2)}"
    return fake.word()


def gen_value(col, rule, table):
    t, n = col["type"], col["name"].lower()
    rule = rule or {}
    if col["enum"]: return random.choice(col["enum"])
    if rule.get("choices"): return random.choice(rule["choices"])
    if t in INTS:
        lo, hi = 1, {"tinyint": 100, "smallint": 1000}.get(t, 1000)
        if re.search(r"edad|age", n): lo, hi = 18, 80
        elif re.search(r"anio|year|ano$", n): lo, hi = 1990, 2025
        elif re.search(r"cantidad|stock|qty|unidades", n): lo, hi = 1, 50
        if "min" in rule: lo = math.ceil(rule["min"]); hi = max(hi, lo + 1)
        if "max" in rule: hi = int(rule["max"]); lo = min(lo, hi)
        return random.randint(lo, hi)
    if t in DECS:
        lo, hi = 1.0, 1000.0
        if "min" in rule: lo = rule["min"]; hi = max(hi, lo + 1)
        if "max" in rule: hi = rule["max"]; lo = min(lo, hi)
        if col.get("precision") and col.get("scale") is not None:
            hi = min(hi, 10 ** (col["precision"] - col["scale"]) - 1)
            lo = min(lo, hi)
        return round(random.uniform(lo, hi), col.get("scale") if col.get("scale") is not None else 2)
    if t in ("boolean", "bool"): return random.choice([True, False])
    if t == "bit": return random.choice([0, 1])
    if t == "date":
        return fake.date_of_birth(minimum_age=18, maximum_age=60) if re.search(r"nacim|birth", n) \
            else fake.date_between("-5y", "today")
    if t.startswith("time") and t not in TIMES: return fake.time_object()
    if t in TIMES: return fake.date_time_between("-3y", "now")
    if t in ("json", "jsonb"): return json.dumps({"k": fake.word()})
    if t == "uuid": return str(uuid.uuid4())
    if "blob" in t or t in ("bytea", "binary", "varbinary"): return os.urandom(8)
    val = _text_by_name(col["name"], table)
    if col["maxlen"] and len(val) > col["maxlen"]:
        val = val[: col["maxlen"]]
    return val


def _make_unique(col, val, seen, i):
    for _ in range(30):
        if val not in seen:
            return val
        val = gen_value(col, None, "")
    if isinstance(val, (int, float)):
        return (max(seen) if seen else 0) + 1
    s = f"{val}{i}"
    return s[-col["maxlen"]:] if col["maxlen"] else s


def _order(schema):
    deps = {t: {fk["ref_table"] for fk in info["fks"] if fk["ref_table"] != t}
            for t, info in schema["tables"].items()}
    try:
        return list(TopologicalSorter(deps).static_order())
    except CycleError:
        return list(schema["tables"])


def populate(dialect, schema, n, log):
    order = _order(schema)
    log(f"[Agente 3] Orden topológico: {' → '.join(order)}")
    rows_by_table, warnings = {}, []
    conn = relational_conn(dialect)
    pg = dialect == "postgres"
    for table in order:
        info = schema["tables"][table]
        rules = parse_checks(info["checks"])
        fkmap = {fk["col"]: fk for fk in info["fks"]}
        auto = next((c["name"] for c in info["columns"] if c["auto"]), None)
        uniq_single = {u[0] for u in info["unique"] if len(u) == 1}
        if len(info["pk"]) == 1:
            uniq_single.add(info["pk"][0])
        seen = {c: set() for c in uniq_single}
        rows_by_table[table] = []
        q = lambda x: relational.quote(dialect, x)  # noqa: E731
        failures = 0
        for i in range(n):
            last_err, done = None, False
            for attempt in range(25):
                row = {}
                try:
                    for col in info["columns"]:
                        name = col["name"]
                        if col["auto"]:
                            continue
                        if name in fkmap:
                            fk = fkmap[name]
                            pool = rows_by_table.get(fk["ref_table"], [])
                            if pool:
                                row[name] = random.choice(pool)[fk["ref_col"]]
                            elif col["nullable"]:
                                row[name] = None
                            else:
                                raise RuntimeError(f"Sin filas padre en {fk['ref_table']} para {table}.{name}")
                            continue
                        if name in uniq_single and col["type"] in INTS and not col["maxlen"] and name in info["pk"]:
                            val = i + 1
                        else:
                            val = gen_value(col, rules.get(name), table)
                            if name in uniq_single:
                                val = _make_unique(col, val, seen[name], i)
                        row[name] = val
                    cols = list(row)
                    cur = conn.cursor()
                    if cols:
                        sql = (f"INSERT INTO {q(table)} ({', '.join(q(c) for c in cols)}) "
                               f"VALUES ({', '.join(['%s'] * len(cols))})")
                    else:
                        sql = f"INSERT INTO {q(table)} DEFAULT VALUES" if pg else f"INSERT INTO {q(table)} () VALUES ()"
                    if pg and auto:
                        sql += f" RETURNING {q(auto)}"
                    cur.execute(sql, [row[c] for c in cols])
                    new_id = (cur.fetchone()[0] if pg else cur.lastrowid) if auto else None
                    conn.commit()
                    if auto:
                        row[auto] = new_id
                    for c in seen:
                        if c in row:
                            seen[c].add(row[c])
                    rows_by_table[table].append(row)
                    done = True
                    break
                except Exception as e:  # noqa: BLE001
                    conn.rollback()
                    last_err = e
            if not done:
                failures += 1
                warnings.append(f"{table}: no se pudo insertar fila {i + 1}: {last_err}")
                log(f"[Agente 3] ✗ {table} fila {i + 1}: {last_err}")
        log(f"[Agente 3] {table}: {len(rows_by_table[table])}/{n} filas insertadas.")
    conn.close()
    counts = {t: relational.count_rows(dialect, t) for t in order}
    for t, c in counts.items():
        if c != n:
            warnings.append(f"{t}: se pidieron {n} filas pero hay {c}")
    log("[Agente 3] ✓ Conteo verificado con SELECT COUNT(*): " + ", ".join(f"{t}={c}" for t, c in counts.items()))
    return {"order": order, "counts": counts, "warnings": warnings}
