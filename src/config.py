"""Configuración leída de variables de entorno / .env (sin claves en el código)."""
import os
from urllib.parse import quote_plus
from dotenv import load_dotenv

load_dotenv()


def _e(key, default=""):
    return os.getenv(key, default)


GEMINI_API_KEY = _e("GEMINI_API_KEY")
GEMINI_MODEL = _e("GEMINI_MODEL", "gemini-3.5-flash-lite")

PG = dict(host=_e("PG_HOST", "localhost"), port=int(_e("PG_PORT", "5432")),
          user=_e("PG_USER", "postgres"), password=_e("PG_PASSWORD"),
          dbname=_e("PG_DB", "sandbox"))

MYSQL = dict(host=_e("MYSQL_HOST", "127.0.0.1"), port=int(_e("MYSQL_PORT", "3306")),
             user=_e("MYSQL_USER", "root"), password=_e("MYSQL_PASSWORD"),
             database=_e("MYSQL_DB", "sandbox"))

MONGO_URI = (f"mongodb://{quote_plus(_e('MONGO_USER', 'admin'))}:{quote_plus(_e('MONGO_PASSWORD'))}"
             f"@{_e('MONGO_HOST', 'localhost')}:{_e('MONGO_PORT', '27017')}/?authSource=admin")
MONGO_DB = _e("MONGO_DB", "migracion")

CASSANDRA_HOST = _e("CASSANDRA_HOST", "127.0.0.1")
CASSANDRA_PORT = int(_e("CASSANDRA_PORT", "9042"))
CASSANDRA_USER = _e("CASSANDRA_USER", "cassandra")
CASSANDRA_PASSWORD = _e("CASSANDRA_PASSWORD")
CASSANDRA_KEYSPACE = _e("CASSANDRA_KEYSPACE", "migracion")

NEO4J_URI = f"bolt://{_e('NEO4J_HOST', 'localhost')}:{_e('NEO4J_PORT', '7687')}"
NEO4J_USER = _e("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = _e("NEO4J_PASSWORD")
