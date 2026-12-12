import unittest
from unittest.mock import patch

from src.agents.common import target_name
from src.db.connections import _retry, _run_database_name
from src.db import relational
from src.db.relational import _check_supported_statements


class SqlSafetyTests(unittest.TestCase):
    def test_schema_statements_are_allowed(self):
        _check_supported_statements(
            "CREATE TABLE clientes (id INT PRIMARY KEY); "
            "ALTER TABLE clientes ADD COLUMN nombre VARCHAR(40); "
            "INSERT INTO clientes (id) VALUES (1)"
        )

    def test_destructive_statements_are_rejected(self):
        for statement in (
            "DROP TABLE clientes",
            "DELETE FROM clientes",
            "TRUNCATE TABLE clientes",
            "CREATE DATABASE externa",
        ):
            with self.subTest(statement=statement):
                with self.assertRaises(ValueError):
                    _check_supported_statements(statement)

    def test_empty_script_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "no contiene sentencias"):
            _check_supported_statements(" -- only a comment")

    def test_qualified_objects_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "cualificados"):
            _check_supported_statements("CREATE TABLE public.clientes (id INT)")

    def test_unsupported_procedure_is_reported_as_validation_error(self):
        script = (
            "CREATE OR REPLACE PROCEDURE finalizar_cita() "
            "LANGUAGE plpgsql AS $$ BEGIN UPDATE citas SET estado = 'ATENDIDA'; END; $$;"
        )
        with patch("src.db.relational.relational_conn") as connect:
            error = relational.validate_with_rollback(script, "postgres")

        self.assertIn("Sentencia SQL no permitida", error)
        self.assertIn("CREATE OR REPLACE", error)
        connect.assert_not_called()


class DestinationNameTests(unittest.TestCase):
    def test_target_name_is_safe_and_bounded(self):
        name = target_name("Migración.Políglota", "abc123")
        self.assertEqual(name, "migraci_n_pol_glota_abc123")
        self.assertLessEqual(len(target_name("x" * 100, "a" * 100)), 48)

    def test_relational_database_name_is_safe_and_bounded(self):
        name = _run_database_name("Sandbox Prueba", "a1b2c3")
        self.assertEqual(name, "sandbox_prueba_a1b2c3")
        self.assertLessEqual(len(_run_database_name("x" * 100, "a" * 100)), 63)


class ConnectionRetryTests(unittest.TestCase):
    def test_retries_transient_connection_errors(self):
        attempts = 0

        def connect():
            nonlocal attempts
            attempts += 1
            if attempts < 3:
                raise OSError("not ready")
            return "connected"

        with patch("src.db.connections.time.sleep"):
            self.assertEqual(_retry("servicio de prueba", connect, attempts=3), "connected")
        self.assertEqual(attempts, 3)

    def test_reports_final_connection_error(self):
        def fail():
            raise OSError("down")

        with patch("src.db.connections.time.sleep"):
            with self.assertRaisesRegex(ConnectionError, "2 intentos"):
                _retry("servicio de prueba", fail, attempts=2)


if __name__ == "__main__":
    unittest.main()
