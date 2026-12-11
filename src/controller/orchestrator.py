"""Controlador: ejecuta las 6 fases en secuencia y reporta progreso a la interfaz."""
import uuid

from src.agents import (detector_corrector, inspector, populator,
                        mongo_agent, cassandra_agent, neo4j_agent)
from src.db.connections import check_connections, isolated_relational_database

PHASES = ["Detección y corrección SQL", "Materialización e inspección", "Poblado sintético",
          "Migración a MongoDB", "Migración a Cassandra", "Migración a Neo4j"]


class Orchestrator:
    def __init__(self, log=print, phase=lambda i, name: None):
        self.log, self.phase = log, phase

    def run(self, script, n_records):
        res = {"errors": {}}
        self.log("[Preflight] Verificando conectividad de los cinco motores…")
        check_connections(self.log)
        run_id = uuid.uuid4().hex[:12]
        res["run_id"] = run_id
        self.phase(0, PHASES[0])
        det = detector_corrector.detect_dialect(script)
        d = det["dialect"]
        self.log(f"[Agente 1] Dialecto detectado: {d.upper()} (puntajes {det['scores']})"
                 + (" — ambiguo, se asume PostgreSQL" if det["ambiguous"] else ""))
        res["detection"] = det
        with isolated_relational_database(d, run_id) as database:
            res["relational_database"] = database
            self.log(f"[Base relacional] Destino nuevo: {database}")
            fixed, history = detector_corrector.validate_and_fix(script, d, self.log)
            res.update(corrected_sql=fixed, fix_history=history)

            self.phase(1, PHASES[1])
            schema = inspector.run(fixed, d, self.log)
            res.update(schema=schema, schema_text=inspector.format_schema(schema))

            self.phase(2, PHASES[2])
            res["populate"] = populator.populate(d, schema, n_records, self.log)

            for i, (key, agent) in enumerate((("mongo", mongo_agent), ("cassandra", cassandra_agent),
                                              ("neo4j", neo4j_agent)), start=3):
                self.phase(i, PHASES[i])
                try:
                    res[key] = agent.run(d, schema, self.log, run_id)
                except Exception as e:  # noqa: BLE001
                    res["errors"][key] = str(e)
                    self.log(f"[{key}] ✗ ERROR: {e}")
        self.phase(6, "Completado")
        return res
