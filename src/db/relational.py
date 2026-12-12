"""Operaciones sobre el motor relacional (MySQL / PostgreSQL)."""
import re
import uuid
import sqlparse

from src import config as C
from src.db.connections import relational_conn


def split_statements(script):
    out = []
    for s in sqlparse.split(script):
        clean = sqlparse.format(s, strip_comments=True).strip().rstrip(";").strip()
        if clean:
            out.append(clean)
    return out


def is_insert(stmt):
    return re.match(r"\s*insert\b", stmt, re.I) is not None


def _check_supported_statements(script):
    allowed = {"CREATE", "ALTER", "INSERT"}
    statements = split_statements(script)
    if not statements:
        raise ValueError("El archivo no contiene sentencias SQL.")
    for statement in statements:
        kind = sqlparse.parse(statement)[0].get_type().upper()
        if kind not in allowed:
            raise ValueError(
                f"Sentencia SQL no permitida: {kind or 'desconocida'}. "
                "Solo se aceptan CREATE, ALTER e INSERT (INSERT se omite)."
            )
        if kind == "CREATE" and not re.match(
            r"\s*CREATE\s+(?:TABLE|(?:UNIQUE\s+)?INDEX)\b",
            statement, re.I,
        ):
            raise ValueError("Solo se permiten CREATE TABLE e INDEX en el script.")
        if kind == "ALTER" and not re.match(r"\s*ALTER\s+TABLE\b", statement, re.I):
            raise ValueError("Solo se permite ALTER TABLE en el script.")
        if re.search(
            r'(?<![\w])(?:[A-Za-z_]\w*|"[^"]+"|`[^`]+`)\s*\.\s*'
            r'(?:[A-Za-z_]\w*|"[^"]+"|`[^`]+`)',
            statement,
        ):
            raise ValueError("No se permiten nombres SQL cualificados con esquema.")


def schema_name(dialect):
    return "public" if dialect == "postgres" else C.MYSQL["database"]


def quote(dialect, ident):
    return f'"{ident}"' if dialect == "postgres" else f"`{ident}`"


def validate_with_rollback(script, dialect):
    """Valida en un área desechable y no modifica la base sandbox configurada."""
    st = ""
    conn = None
    scratch_db = None
    scratch_created = False
    try:
        _check_supported_statements(script)
        if dialect == "postgres":
            conn = relational_conn(dialect)
            scratch_schema = f"poli_validation_{uuid.uuid4().hex}"
            cur = conn.cursor()
            cur.execute(f'CREATE SCHEMA "{scratch_schema}"')
            cur.execute(f'SET search_path TO "{scratch_schema}"')
        else:
            scratch_db = f"poli_validation_{uuid.uuid4().hex}"
            conn = relational_conn(dialect, with_db=False)
            conn.autocommit(True)
            cur = conn.cursor()
            cur.execute(f"CREATE DATABASE `{scratch_db}`")
            scratch_created = True
            conn.close()
            conn = relational_conn(dialect, database=scratch_db)
        cur = conn.cursor()
        for st in split_statements(script):
            if not is_insert(st):
                cur.execute(st)
        if dialect == "postgres":
            conn.rollback()
        return None
    except Exception as e:  # noqa: BLE001
        if conn:
            conn.rollback()
        return f"{type(e).__name__}: {e} | Sentencia: {st[:300]}"
    finally:
        if conn:
            conn.close()
        if scratch_created:
            cleanup = relational_conn(dialect, with_db=False)
            try:
                cleanup.autocommit(True)
                cleanup.cursor().execute(f"DROP DATABASE `{scratch_db}`")
            finally:
                cleanup.close()


def apply_script(script, dialect):
    """Crea el esquema solo en una base vacía; nunca borra datos previos."""
    _check_supported_statements(script)
    existing = introspect(dialect)["tables"]
    if existing:
        raise RuntimeError(
            f"La base configurada contiene tablas ({', '.join(existing)}). "
            "Para proteger los datos existentes, configura una base sandbox vacía."
        )
    conn = relational_conn(dialect)
    ignored = 0
    try:
        cur = conn.cursor()
        for st in split_statements(script):
            if is_insert(st):
                ignored += 1
                continue
            cur.execute(st)
        conn.commit()
    finally:
        conn.close()
    return ignored


def introspect(dialect):
    """Lee information_schema y devuelve el esquema real."""
    sch = schema_name(dialect)
    conn = relational_conn(dialect)
    cur = conn.cursor()
    cur.execute("SELECT table_name FROM information_schema.tables "
                "WHERE table_schema=%s AND table_type='BASE TABLE' ORDER BY table_name", (sch,))
    tables = {r[0]: {"columns": [], "pk": [], "fks": [], "unique": [], "checks": []}
              for r in cur.fetchall()}

    if dialect == "postgres":
        cur.execute("SELECT table_name, column_name, data_type, is_nullable, character_maximum_length,"
                    " column_default, is_identity, udt_name, numeric_precision, numeric_scale"
                    " FROM information_schema.columns WHERE table_schema=%s"
                    " ORDER BY table_name, ordinal_position", (sch,))
    else:
        cur.execute("SELECT table_name, column_name, data_type, is_nullable, character_maximum_length,"
                    " column_default, extra, column_type, numeric_precision, numeric_scale"
                    " FROM information_schema.columns WHERE table_schema=%s"
                    " ORDER BY table_name, ordinal_position", (sch,))
    for r in cur.fetchall():
        if r[0] not in tables:
            continue
        col = {"name": r[1], "type": str(r[2]).lower(), "nullable": r[3] == "YES",
               "maxlen": r[4], "enum": None, "precision": r[8], "scale": r[9]}
        if dialect == "postgres":
            col["auto"] = (r[5] is not None and "nextval" in str(r[5])) or r[6] == "YES"
            if col["type"] == "user-defined":
                c2 = conn.cursor()
                c2.execute("SELECT e.enumlabel FROM pg_enum e JOIN pg_type t ON t.oid=e.enumtypid "
                           "WHERE t.typname=%s ORDER BY e.enumsortorder", (r[7],))
                labels = [x[0] for x in c2.fetchall()]
                if labels:
                    col["type"], col["enum"] = "enum", labels
        else:
            col["auto"] = "auto_increment" in str(r[6]).lower()
            ctype = str(r[7]).lower()
            if col["type"] == "enum":
                col["enum"] = re.findall(r"'((?:[^']|'')*)'", str(r[7]))
            if ctype.startswith("tinyint(1)"):
                col["type"] = "boolean"
        tables[r[0]]["columns"].append(col)

    cur.execute("SELECT tc.table_name, tc.constraint_name, tc.constraint_type, kcu.column_name "
                "FROM information_schema.table_constraints tc "
                "JOIN information_schema.key_column_usage kcu ON tc.constraint_name=kcu.constraint_name "
                "AND tc.table_schema=kcu.table_schema AND tc.table_name=kcu.table_name "
                "WHERE tc.table_schema=%s AND tc.constraint_type IN ('PRIMARY KEY','UNIQUE') "
                "ORDER BY tc.table_name, tc.constraint_name, kcu.ordinal_position", (sch,))
    uniq = {}
    for t, cname, ctype, colname in cur.fetchall():
        if t not in tables:
            continue
        if ctype == "PRIMARY KEY":
            tables[t]["pk"].append(colname)
        else:
            uniq.setdefault((t, cname), []).append(colname)
    for (t, _), cols in uniq.items():
        tables[t]["unique"].append(cols)

    if dialect == "postgres":
        cur.execute("SELECT kcu.table_name, kcu.column_name, ccu.table_name, ccu.column_name, tc.constraint_name "
                    "FROM information_schema.table_constraints tc "
                    "JOIN information_schema.key_column_usage kcu ON tc.constraint_name=kcu.constraint_name "
                    "AND tc.table_schema=kcu.table_schema AND tc.table_name=kcu.table_name "
                    "JOIN information_schema.constraint_column_usage ccu ON ccu.constraint_name=tc.constraint_name "
                    "AND ccu.constraint_schema=tc.table_schema "
                    "WHERE tc.constraint_type='FOREIGN KEY' AND tc.table_schema=%s", (sch,))
    else:
        cur.execute("SELECT table_name, column_name, referenced_table_name, referenced_column_name, constraint_name "
                    "FROM information_schema.key_column_usage "
                    "WHERE table_schema=%s AND referenced_table_name IS NOT NULL", (sch,))
    for t, c, rt, rc, name in cur.fetchall():
        if t in tables:
            tables[t]["fks"].append({"col": c, "ref_table": rt, "ref_col": rc, "name": name})

    try:
        cur.execute("SELECT tc.table_name, cc.check_clause FROM information_schema.table_constraints tc "
                    "JOIN information_schema.check_constraints cc ON cc.constraint_name=tc.constraint_name "
                    "AND cc.constraint_schema=tc.table_schema "
                    "WHERE tc.table_schema=%s AND tc.constraint_type='CHECK'", (sch,))
        for t, clause in cur.fetchall():
            if t in tables and "IS NOT NULL" not in str(clause).upper():
                tables[t]["checks"].append(str(clause))
    except Exception:  # noqa: BLE001
        conn.rollback()
    conn.close()
    return {"dialect": dialect, "tables": tables}


def fetch_all(dialect, table):
    conn = relational_conn(dialect)
    try:
        cur = conn.cursor()
        cur.execute(f"SELECT * FROM {quote(dialect, table)}")
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]
    finally:
        conn.close()


def count_rows(dialect, table):
    conn = relational_conn(dialect)
    try:
        cur = conn.cursor()
        cur.execute(f"SELECT COUNT(*) FROM {quote(dialect, table)}")
        return cur.fetchone()[0]
    finally:
        conn.close()
