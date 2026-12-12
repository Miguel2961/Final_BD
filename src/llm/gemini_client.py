"""Cliente de Gemini (la clave sale de GEMINI_API_KEY, nunca del código)."""
import re
import time

from src import config as C


def _strip_fences(text):
    text = text.strip()
    m = re.search(r"```(?:sql)?\s*(.*?)```", text, re.S | re.I)
    return (m.group(1) if m else text).strip()


def ask(prompt, retries=3):
    if not C.GEMINI_API_KEY:
        raise RuntimeError("Falta GEMINI_API_KEY en el archivo .env (necesaria para corregir el SQL).")
    from google import genai
    client = genai.Client(api_key=C.GEMINI_API_KEY)
    last = None
    for i in range(retries):
        try:
            return client.models.generate_content(model=C.GEMINI_MODEL, contents=prompt).text or ""
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"Gemini no respondió: {last}")


def fix_sql(script, dialect, error):
    name = "MySQL 8" if dialect == "mysql" else "PostgreSQL 16"
    prompt = (
        f"Eres un experto en {name}. El siguiente script SQL falla al ejecutarse.\n"
        f"ERROR DEL MOTOR:\n{error}\n\n"
        "Corrígelo conservando los nombres de tablas/columnas y la intención original. "
        "Define las tablas en un orden válido (las tablas padre antes que las hijas). "
        "La aplicación solo admite CREATE TABLE, CREATE [UNIQUE] INDEX y ALTER TABLE; "
        "no incluyas procedimientos, funciones ni triggers. No agregues sentencias INSERT. "
        "Responde ÚNICAMENTE con el script SQL completo corregido, "
        "sin explicaciones ni markdown.\n\nSCRIPT:\n" + script
    )
    return _strip_fences(ask(prompt))
