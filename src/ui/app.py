"""Vista (Tkinter). El flujo corre en un hilo; la UI se actualiza vía cola."""
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from src.controller.orchestrator import Orchestrator, PHASES

MIN_N, MAX_N = 1, 50


def _text(parent, **kw):
    frame = ttk.Frame(parent)
    t = tk.Text(frame, wrap="none", font=("Consolas", 10), **kw)
    sy, sx = ttk.Scrollbar(frame, command=t.yview), ttk.Scrollbar(frame, orient="horizontal", command=t.xview)
    t.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
    sy.pack(side="right", fill="y"); sx.pack(side="bottom", fill="x"); t.pack(fill="both", expand=True)
    return frame, t


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Persistencia Políglota con Agentes de IA — BD II")
        self.geometry("1250x820")
        self.q, self.script, self.results = queue.Queue(), "", None
        self._build()
        self.after(100, self._poll)

    # ---------- construcción ----------
    def _build(self):
        top = ttk.Frame(self, padding=8); top.pack(fill="x")
        ttk.Button(top, text="📂 Cargar script .sql", command=self.load_file).pack(side="left")
        self.path_var = tk.StringVar(value="(ningún archivo)")
        ttk.Label(top, textvariable=self.path_var, width=40).pack(side="left", padx=8)
        ttk.Label(top, text="Registros por tabla:").pack(side="left", padx=(12, 4))
        self.n_var = tk.StringVar(value="10")
        ttk.Spinbox(top, from_=MIN_N, to=MAX_N, width=5, textvariable=self.n_var).pack(side="left")
        ttk.Label(top, text=f"({MIN_N}–{MAX_N})").pack(side="left", padx=4)
        self.run_btn = ttk.Button(top, text="▶ Ejecutar flujo completo", command=self.start)
        self.run_btn.pack(side="left", padx=16)
        self.save_btn = ttk.Button(top, text="💾 Guardar SQL corregido", command=self.save_sql, state="disabled")
        self.save_btn.pack(side="left")

        pb = ttk.Frame(self, padding=(8, 0)); pb.pack(fill="x")
        self.progress = ttk.Progressbar(pb, maximum=len(PHASES)); self.progress.pack(side="left", fill="x", expand=True)
        self.status = tk.StringVar(value="Listo.")
        ttk.Label(pb, textvariable=self.status, width=38).pack(side="left", padx=8)

        paned = ttk.PanedWindow(self, orient="vertical"); paned.pack(fill="both", expand=True, padx=8, pady=8)
        self.nb = ttk.Notebook(paned); paned.add(self.nb, weight=4)

        f, self.t_orig = _text(self.nb); self.nb.add(f, text="1. Script original")
        f, self.t_det = _text(self.nb); self.nb.add(f, text="2. Dialecto detectado")
        pw = ttk.PanedWindow(self.nb, orient="horizontal")
        fo, self.t_before = _text(pw); fc, self.t_after = _text(pw)
        pw.add(fo, weight=1); pw.add(fc, weight=1); self.nb.add(pw, text="3. Original vs corregido")
        f, self.t_schema = _text(self.nb); self.nb.add(f, text="4. Esquema (PK/FK)")
        f, self.t_mongo = _text(self.nb); self.nb.add(f, text="5. MongoDB")
        f, self.t_cass = _text(self.nb); self.nb.add(f, text="6. Cassandra")
        f, self.t_neo = _text(self.nb); self.nb.add(f, text="7. Neo4j")

        f, self.console = _text(paned, height=9, bg="#111", fg="#9f9", state="disabled")
        paned.add(f, weight=1)

    # ---------- acciones ----------
    def load_file(self):
        path = filedialog.askopenfilename(filetypes=[("SQL", "*.sql"), ("Todos", "*.*")])
        if not path:
            return
        with open(path, encoding="utf-8", errors="replace") as fh:
            self.script = fh.read()
        self.path_var.set(path.split("/")[-1].split("\\")[-1])
        self._set(self.t_orig, self.script); self.nb.select(0)

    def start(self):
        if not self.script.strip():
            return messagebox.showwarning("Falta el script", "Primero carga un archivo .sql.")
        try:
            n = int(self.n_var.get())
            assert MIN_N <= n <= MAX_N
        except (ValueError, AssertionError):
            return messagebox.showerror("Cantidad inválida", f"Ingresa un entero entre {MIN_N} y {MAX_N}.")
        self.run_btn.config(state="disabled"); self.progress["value"] = 0
        self._clear_console()
        threading.Thread(target=self._worker, args=(self.script, n), daemon=True).start()

    def _worker(self, script, n):
        orch = Orchestrator(log=lambda m: self.q.put(("log", m)),
                            phase=lambda i, name: self.q.put(("phase", i, name)))
        try:
            self.q.put(("done", orch.run(script, n)))
        except Exception as e:  # noqa: BLE001
            self.q.put(("error", str(e)))

    def save_sql(self):
        if not self.results:
            return
        path = filedialog.asksaveasfilename(defaultextension=".sql", initialfile="script_corregido.sql")
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.results["corrected_sql"])

    # ---------- cola de eventos ----------
    def _poll(self):
        try:
            while True:
                msg = self.q.get_nowait()
                if msg[0] == "log":
                    self._log(msg[1])
                elif msg[0] == "phase":
                    self.progress["value"] = msg[1]; self.status.set(f"Fase {msg[1] + 1}/6: {msg[2]}")
                elif msg[0] == "done":
                    self.results = msg[1]; self._show(msg[1])
                    self.progress["value"] = len(PHASES); self.status.set("✓ Flujo finalizado")
                    self.run_btn.config(state="normal"); self.save_btn.config(state="normal")
                elif msg[0] == "error":
                    self._log(f"✗ ERROR: {msg[1]}"); self.status.set("✗ Falló el flujo")
                    self.run_btn.config(state="normal"); messagebox.showerror("Error", msg[1])
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def _show(self, r):
        det = r["detection"]
        lines = [f"DIALECTO DETECTADO: {det['dialect'].upper()}" + ("  (ambiguo)" if det["ambiguous"] else ""),
                 f"Puntajes: MySQL={det['scores']['mysql']}  PostgreSQL={det['scores']['postgres']}", "",
                 "Patrones MySQL:"] + [f"  - {h}" for h in det["hits"]["mysql"]] + \
                ["", "Patrones PostgreSQL:"] + [f"  - {h}" for h in det["hits"]["postgres"]] + \
                ["", "Errores corregidos por el agente:"] + [f"  {i + 1}. {e}" for i, e in enumerate(r["fix_history"])]
        self._set(self.t_det, "\n".join(lines))
        self._set(self.t_before, self.script); self._set(self.t_after, r["corrected_sql"])
        pop = r["populate"]
        database = f"BASE RELACIONAL: {r['relational_database']}\n\n" if "relational_database" in r else ""
        self._set(self.t_schema, database + r["schema_text"] + "\nFILAS POR TABLA: " + str(pop["counts"]) +
                  ("\nAVISOS:\n" + "\n".join(pop["warnings"]) if pop["warnings"] else ""))
        for key, widget in (("mongo", self.t_mongo), ("cassandra", self.t_cass), ("neo4j", self.t_neo)):
            if key in r["errors"]:
                self._set(widget, "ERROR: " + r["errors"][key]); continue
            d = r[key]
            body = "JUSTIFICACIÓN DE MODELADO\n" + "\n".join(f"• {j}" for j in d["justification"])
            for target in ("database", "keyspace", "migration_id"):
                if target in d:
                    body += f"\n\nDESTINO: {d[target]}"
            for k in ("collections", "tables", "nodes", "relationships"):
                if k in d:
                    body += f"\n\n{k.upper()}:\n" + "\n".join(f"  {a}: {b}" for a, b in d[k].items())
            if "cql" in d:
                body += "\n\nCQL EJECUTADO:\n" + "\n".join(d["cql"])
            self._set(widget, body)
        self.nb.select(1)

    # ---------- helpers ----------
    def _set(self, widget, text):
        widget.config(state="normal"); widget.delete("1.0", "end"); widget.insert("1.0", text)

    def _log(self, msg):
        self.console.config(state="normal"); self.console.insert("end", msg + "\n")
        self.console.see("end"); self.console.config(state="disabled")

    def _clear_console(self):
        self.console.config(state="normal"); self.console.delete("1.0", "end"); self.console.config(state="disabled")
