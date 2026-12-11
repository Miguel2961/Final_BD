"""Agente 1: detección estricta de dialecto + validación + autocorrección con Gemini."""
import re
import sqlglot

from src.db import relational
from src.llm import gemini_client

MYSQL_PATTERNS = [
    (r"\bAUTO_INCREMENT\b", 3, "AUTO_INCREMENT"), (r"\bENGINE\s*=", 3, "ENGINE="),
    (r"`", 2, "backticks `ident`"), (r"\bUNSIGNED\b", 2, "UNSIGNED"),
    (r"\b(?:TINY|MEDIUM|LONG)INT\b", 1, "TINYINT/MEDIUMINT"), (r"\bENUM\s*\(", 1, "ENUM(...)"),
    (r"\bINT\(\d+\)", 2, "INT(n)"), (r"\b(?:DEFAULT\s+)?CHARSET\b|\bCOLLATE\s+utf8", 2, "CHARSET/COLLATE"),
    (r"\bUNIQUE\s+KEY\b", 2, "UNIQUE KEY"), (r"\bLOCK\s+TABLES\b|\bDELIMITER\b", 2, "LOCK TABLES/DELIMITER"),
    (r"\bON\s+UPDATE\s+CURRENT_TIMESTAMP\b", 2, "ON UPDATE CURRENT_TIMESTAMP"),
]
PG_PATTERNS = [
    (r"\bSERIAL\b|\bBIGSERIAL\b|\bSMALLSERIAL\b", 3, "SERIAL/BIGSERIAL"), (r"::\s*\w+", 3, "cast ::tipo"),
    (r"\bRETURNING\b", 2, "RETURNING"), (r"\bTIMESTAMPTZ\b|\bWITH\s+TIME\s+ZONE\b", 2, "TIMESTAMPTZ"),
    (r"\bJSONB\b", 3, "JSONB"), (r"\bUUID\b", 1, "UUID"), (r"\bBYTEA\b", 2, "BYTEA"),
    (r"\bGENERATED\s+(?:ALWAYS|BY\s+DEFAULT)\s+AS\s+IDENTITY\b", 3, "GENERATED AS IDENTITY"),
    (r"\bCREATE\s+EXTENSION\b", 3, "CREATE EXTENSION"), (r"\$\$", 3, "bloques $$"),
    (r"\bILIKE\b", 2, "ILIKE"), (r"\b\w+\[\]", 2, "arreglos tipo[]"), (r"\bBOOLEAN\b", 1, "BOOLEAN"),
    (r"\bCREATE\s+SCHEMA\b|\bpublic\.", 1, "schema public"),
]


def clean_sql(sql):
    """Quita comentarios y literales de texto antes de evaluar patrones."""
    pat = r"'(?:[^'\\]|\\.|'')*'|--[^\n]*|/\*.*?\*/|(?m:^[ \t]*#[^\n]*)"
    return re.sub(pat, lambda m: "''" if m.group(0).startswith("'") else " ", sql, flags=re.S)


def detect_dialect(script):
    text = clean_sql(script)
    scores, hits = {"mysql": 0, "postgres": 0}, {"mysql": [], "postgres": []}
    for dialect, pats in (("mysql", MYSQL_PATTERNS), ("postgres", PG_PATTERNS)):
        for rx, weight, label in pats:
            n = len(re.findall(rx, text, re.I))
            if n:
                scores[dialect] += weight * min(n, 3)
                hits[dialect].append(f"{label} (x{n}, +{weight * min(n, 3)})")
    ambiguous = scores["mysql"] == scores["postgres"]
    winner = "postgres" if scores["postgres"] >= scores["mysql"] else "mysql"
    return {"dialect": winner, "scores": scores, "hits": hits, "ambiguous": ambiguous}


def static_check(script, dialect):
    try:
        sqlglot.parse(script, read=dialect)
        return None
    except Exception as e:  # noqa: BLE001
        return f"sqlglot: {str(e)[:300]}"


def validate_and_fix(script, dialect, log, max_retries=5):
    """Valida (estático + ejecución real con ROLLBACK) y corrige con Gemini en ciclo."""
    current, history = script, []
    for attempt in range(max_retries + 1):
        log(f"[Agente 1] Validación intento {attempt + 1}: análisis estático (sqlglot)…")
        static_err = static_check(current, dialect)
        log("[Agente 1] Ejecución real en Docker dentro de transacción con ROLLBACK…")
        real_err = relational.validate_with_rollback(current, dialect)
        if real_err is None:
            if static_err:
                log(f"[Agente 1] Aviso estático ignorado (el motor real acepta el script): {static_err}")
            log("[Agente 1] ✓ Script válido.")
            return current, history
        history.append(real_err)
        log(f"[Agente 1] ✗ Error: {real_err}")
        if attempt == max_retries:
            break
        log(f"[Agente 1] Pidiendo corrección a Gemini ({attempt + 1}/{max_retries})…")
        current = gemini_client.fix_sql(current, dialect, real_err)
    raise RuntimeError(f"No se pudo corregir el script tras {max_retries} reintentos. Último error: {history[-1]}")
