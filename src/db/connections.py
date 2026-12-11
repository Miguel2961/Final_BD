"""Capa de conexión a los cinco motores."""
import re
import time
from contextlib import contextmanager

import psycopg2
import pymysql
from pymongo import MongoClient
from neo4j import GraphDatabase

from src import config as C


def _retry(label, connect, attempts=5, delay=1.0):
    last_error = None
    for attempt in range(attempts):
        try:
            return connect()
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            if attempt + 1 < attempts:
                time.sleep(delay)
                delay = min(delay * 1.5, 5.0)
    raise ConnectionError(
        f"No se pudo conectar a {label} tras {attempts} intentos: "
        f"{type(last_error).__name__}: {last_error}"
    ) from last_error


def relational_conn(dialect, with_db=True, database=None):
    if dialect == "postgres":
        cfg = dict(C.PG, connect_timeout=5)
        if database:
            cfg["dbname"] = database

        def connect_postgres():
            try:
                return psycopg2.connect(**cfg)
            except UnicodeDecodeError:
                try:
                    import psycopg
                    return psycopg.connect(
                        host=cfg["host"], port=cfg["port"], user=cfg["user"],
                        password=cfg["password"], dbname=cfg["dbname"],
                        sslmode="disable", connect_timeout=5,
                    )
                except Exception:
                    import pg8000.dbapi
                    return pg8000.dbapi.connect(
                        host=cfg["host"], port=cfg["port"], user=cfg["user"],
                        password=cfg["password"], database=cfg["dbname"],
                        timeout=5,
                    )
        return _retry("PostgreSQL", connect_postgres)
    cfg = dict(C.MYSQL)
    if not with_db:
        cfg.pop("database")
    if database:
        cfg["database"] = database
    cfg["connect_timeout"] = 5
    return _retry("MySQL", lambda: pymysql.connect(**cfg, autocommit=False))


def _run_database_name(base, run_id, max_length=63):
    base = re.sub(r"[^a-zA-Z0-9_]", "_", base).strip("_").lower() or "sandbox"
    suffix = re.sub(r"[^a-zA-Z0-9_]", "", run_id).lower()
    if not suffix:
        raise ValueError("El identificador de ejecución no es válido para crear una base.")
    suffix = suffix[:max_length - 2]
    return f"{base[:max_length - len(suffix) - 1]}_{suffix}"


@contextmanager
def isolated_relational_database(dialect, run_id):
    """Crea una base por ejecución y conserva intactos los destinos anteriores."""
    if dialect == "postgres":
        from psycopg import connect

        config, key = C.PG, "dbname"
        target = _run_database_name(config[key], run_id)
        admin = connect(
            host=config["host"], port=config["port"], user=config["user"],
            password=config["password"], dbname="postgres", sslmode="disable",
            connect_timeout=5, autocommit=True,
        )
        try:
            with admin.cursor() as cur:
                cur.execute(f'CREATE DATABASE "{target}"')
        finally:
            admin.close()
    elif dialect == "mysql":
        config, key = C.MYSQL, "database"
        target = _run_database_name(config[key], run_id, max_length=64)
        admin = relational_conn("mysql", with_db=False)
        try:
            admin.autocommit(True)
            admin.cursor().execute(f"CREATE DATABASE `{target}`")
        finally:
            admin.close()
    else:
        raise ValueError(f"Dialecto relacional no soportado: {dialect}")

    original = config[key]
    config[key] = target
    try:
        yield target
    finally:
        config[key] = original


def mongo_client():
    def connect():
        client = MongoClient(C.MONGO_URI, serverSelectionTimeoutMS=5000)
        try:
            client.admin.command("ping")
            return client
        except Exception:
            client.close()
            raise

    return _retry("MongoDB", connect)


def cassandra_session():
    from cassandra.cluster import Cluster
    from cassandra.auth import PlainTextAuthProvider
    from cassandra.io.asyncioreactor import AsyncioConnection

    def connect():
        auth = PlainTextAuthProvider(username=C.CASSANDRA_USER, password=C.CASSANDRA_PASSWORD)
        cluster = Cluster([C.CASSANDRA_HOST], port=C.CASSANDRA_PORT,
                          auth_provider=auth, connect_timeout=5,
                          connection_class=AsyncioConnection)
        try:
            return cluster, cluster.connect()
        except Exception:
            cluster.shutdown()
            raise

    return _retry("Cassandra", connect)


def neo4j_driver():
    def connect():
        driver = GraphDatabase.driver(
            C.NEO4J_URI, auth=(C.NEO4J_USER, C.NEO4J_PASSWORD), connection_timeout=5.0
        )
        try:
            driver.verify_connectivity()
            return driver
        except Exception:
            driver.close()
            raise

    return _retry("Neo4j", connect)


def check_connections(log):
    """Abre y cierra conexiones reales a todos los motores antes del flujo."""
    for name, connect, close in (
        ("PostgreSQL", lambda: relational_conn("postgres"), lambda conn: conn.close()),
        ("MySQL", lambda: relational_conn("mysql"), lambda conn: conn.close()),
        ("MongoDB", mongo_client, lambda client: client.close()),
        ("Cassandra", cassandra_session, lambda pair: pair[0].shutdown()),
        ("Neo4j", neo4j_driver, lambda driver: driver.close()),
    ):
        log(f"[Conexiones] Comprobando {name}…")
        resource = connect()
        try:
            close(resource)
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"No se pudo cerrar la conexión de {name}: {exc}") from exc
        log(f"[Conexiones] [OK] {name} responde.")
