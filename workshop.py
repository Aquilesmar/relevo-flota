"""Read-only assistant tools and transactional shift assignments."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CAPACITY = 3
MAX_REASON_LENGTH = 240


def bundled(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


class InvalidAssignmentDetails(ValueError):
    """The supervisor's reason or guide could not be recorded."""


class Workshop:
    def __init__(self, database):
        self.database = database
        self.cases = {row["id"]: row for row in bundled("shift.json")}
        self.guides = {row["id"]: row for row in bundled("procedures.json")}
        Path(database).parent.mkdir(exist_ok=True, parents=True)
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS assignments (
                case_id TEXT PRIMARY KEY, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                reason TEXT, guide_id TEXT)""")
            columns = {row[1] for row in db.execute("PRAGMA table_info(assignments)")}
            for column in ("reason", "guide_id"):
                if column not in columns:
                    db.execute(f"ALTER TABLE assignments ADD COLUMN {column} TEXT")

    def connect(self):
        return sqlite3.connect(self.database, timeout=8)

    def _assignment_rows(self):
        with closing(self.connect()) as db:
            return db.execute(
                "SELECT case_id, reason, guide_id FROM assignments ORDER BY created_at, case_id"
            ).fetchall()

    def _shift(self, assignments):
        assigned = [case_id for case_id, _, _ in assignments]
        flagged = sorted((r for r in self.cases.values() if r["flagged"]), key=lambda r: -r["score"])
        return dict(total=len(self.cases), capacity=CAPACITY, assigned=assigned,
                    free=CAPACITY-len(assigned), queue=flagged)

    def shift(self):
        return self._shift(self._assignment_rows())

    def assign(self, case_id, *, reason=None, guide_id=None):
        if case_id not in self.cases or not self.cases[case_id]["flagged"]:
            raise ValueError("Elegí un caso de la cola de revisión.")
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM assignments WHERE case_id=?", (case_id,)).fetchone():
                return False
            reason = " ".join(reason.split()) if isinstance(reason, str) else ""
            if not 1 <= len(reason) <= MAX_REASON_LENGTH:
                raise InvalidAssignmentDetails(
                    f"Escribí un motivo de hasta {MAX_REASON_LENGTH} caracteres."
                )
            if not isinstance(guide_id, str) or guide_id not in self.guides:
                raise InvalidAssignmentDetails("Elegí la guía que aplicaste a este caso.")
            if db.execute("SELECT COUNT(*) FROM assignments").fetchone()[0] >= CAPACITY:
                raise ValueError("Se asignaron todos los cupos del turno.")
            db.execute(
                "INSERT INTO assignments(case_id, reason, guide_id) VALUES (?, ?, ?)",
                (case_id, reason, guide_id),
            )
            return True

    def consult(self, name, args):
        if name == "cola_turno" and args == {}:
            return self.shift()
        if name == "ficha_caso" and set(args) == {"id"} and isinstance(args["id"], str):
            if args["id"] in self.cases:
                return self.cases[args["id"]]
        if name == "guia_turno" and set(args) == {"id"} and isinstance(args["id"], str):
            if args["id"] in self.guides:
                return self.guides[args["id"]]
        return {"error": "Consulta o identificador desconocido."}

    def handover(self):
        assignments = self._assignment_rows()
        shift = self._shift(assignments)
        pending = [c["id"] for c in shift["queue"] if c["id"] not in shift["assigned"]]
        lines = [
            "Parte de taller · turno simulado",
            f"Casos evaluados: {shift['total']}. Señalados para revisión: {len(shift['queue'])}.",
            f"Revisiones asignadas: {', '.join(shift['assigned']) or 'ninguna'}.",
            f"Pendientes por puntaje: {', '.join(pending) or 'ninguno'}.",
            f"Cupos disponibles: {shift['free']}.",
        ]
        if assignments:
            lines.extend(("", "Detalle de revisiones"))
            for case_id, reason, guide_id in assignments:
                guide = self.guides.get(guide_id)
                guide_label = f"{guide_id} — {guide['title']}" if guide else guide_id or "Sin registrar"
                lines.append(f"- {case_id} | Motivo: {reason or 'Sin registrar'} | Guía: {guide_label}")
        return "\n".join(lines)

