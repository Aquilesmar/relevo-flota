import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock, patch

from app import create_app
from assistant_api import ask
from workshop import Workshop, bundled


class ShiftTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "shift.db"
        self.store = Workshop(self.db)
        self.web = create_app(self.db).test_client()
        self.ids = [r["id"] for r in self.store.shift()["queue"]]

    def test_page_and_sources(self):
        self.assertEqual(self.web.get("/").status_code, 200)
        self.assertIn(self.ids[0], self.web.get("/api/turno").json["queue"][0].values())
        self.assertEqual(self.web.get("/api/casos/RF-inexistente").status_code, 404)
        self.assertEqual(self.web.get("/api/casos/" + self.ids[0]).json["id"], self.ids[0])
        self.assertEqual(self.store.consult("guia_turno", {"id": "DAT-02"})["id"], "DAT-02")

    def test_idempotent_assignment_and_report(self):
        identifier = self.ids[0]
        first = self.web.post("/api/ordenes", json={
            "id": identifier, "motivo": "  Verificar\n  datos faltantes. ", "guia": "DAT-02",
        })
        self.assertEqual(first.status_code, 201)
        self.assertTrue(first.json["created"])
        for retry in (
            {"id": identifier, "motivo": "Motivo nuevo", "guia": "TAL-01"},
            {"id": identifier},
        ):
            with self.subTest(retry=retry):
                duplicate = self.web.post("/api/ordenes", json=retry)
                self.assertEqual(duplicate.status_code, 200)
                self.assertFalse(duplicate.json["created"])

        reopened = Workshop(self.db)
        self.assertEqual(reopened.shift()["free"], 2)
        self.assertEqual(reopened.shift()["assigned"], [identifier])
        report = self.web.get("/api/parte").get_data(as_text=True)
        self.assertIn(f"{identifier} | Motivo: Verificar datos faltantes. | Guía: DAT-02 — Lecturas faltantes", report)
        self.assertNotIn("Motivo nuevo", report)
        self.assertNotIn("Verificar datos faltantes", str(self.store.consult("cola_turno", {})))

    def test_invalid_assignment_details_leave_slots_available(self):
        for details in (
            {},
            {"motivo": " \n\t ", "guia": "DAT-02"},
            {"motivo": "x" * 241, "guia": "DAT-02"},
            {"motivo": 123, "guia": "DAT-02"},
            {"motivo": "Verificar faltantes"},
            {"motivo": "Verificar faltantes", "guia": "No existe"},
            {"motivo": "Verificar faltantes", "guia": ["DAT-02"]},
        ):
            with self.subTest(details=details):
                response = self.web.post("/api/ordenes", json={"id": self.ids[0], **details})
                self.assertEqual(response.status_code, 400)
                self.assertEqual(self.store.shift()["free"], 3)
        self.assertEqual(self.store.shift()["assigned"], [])

    def test_existing_database_keeps_legacy_assignments(self):
        legacy_db = Path(self.tmp.name) / "legacy.db"
        identifier, new_identifier = self.ids[:2]
        with closing(sqlite3.connect(legacy_db)) as db, db:
            db.execute("""CREATE TABLE assignments (
                case_id TEXT PRIMARY KEY, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
            db.execute("INSERT INTO assignments(case_id) VALUES (?)", (identifier,))

        legacy_web = create_app(legacy_db).test_client()
        self.assertEqual(legacy_web.get("/api/turno").json["assigned"], [identifier])
        self.assertEqual(legacy_web.post("/api/ordenes", json={"id": identifier}).status_code, 200)
        creation = legacy_web.post("/api/ordenes", json={
            "id": new_identifier, "motivo": "x" * 240, "guia": "DAT-02",
        })
        self.assertEqual(creation.status_code, 201)
        report = Workshop(legacy_db).handover()
        self.assertIn(f"{identifier} | Motivo: Sin registrar | Guía: Sin registrar", report)
        self.assertIn(f"{new_identifier} | Motivo: {'x' * 240} | Guía: DAT-02 — Lecturas faltantes", report)

    def test_capacity_under_competing_requests(self):
        def attempt(identifier):
            try:
                return self.store.assign(identifier, reason="Verificar faltantes", guide_id="DAT-02")
            except ValueError:
                return False
        with ThreadPoolExecutor(max_workers=5) as pool:
            self.assertEqual(sum(pool.map(attempt, self.ids)), 3)
        turn = self.store.shift()
        self.assertEqual(turn["free"], 0)
        next_identifier = next(identifier for identifier in self.ids if identifier not in turn["assigned"])
        response = self.web.post("/api/ordenes", json={
            "id": next_identifier, "motivo": "Verificar faltantes", "guia": "DAT-02",
        })
        self.assertEqual(response.status_code, 409)

    def test_read_only_tools(self):
        self.assertIn("error", self.store.consult("asignar_cupo", {"id": self.ids[0]}))
        self.assertEqual(self.store.shift()["assigned"], [])
        self.assertEqual(self.web.post("/api/ordenes", json={
            "id": "XX", "motivo": "Verificar faltantes", "guia": "DAT-02",
        }).status_code, 409)
        self.assertEqual(self.web.post("/api/ordenes", json=[]).status_code, 400)

    @patch.dict(os.environ, {"ANTHROPIC_API_KEY": "", "ANTHROPIC_MODEL": ""})
    def test_no_key(self):
        self.assertEqual(self.web.post("/api/asistente", json={"pregunta":"¿Qué queda?"}).status_code, 503)
        self.assertEqual(self.web.get("/api/parte").status_code, 200)

    @patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-only", "ANTHROPIC_MODEL": "fixture"})
    def test_assistant_contract(self):
        call = dict(type="tool_use", id="t1", name="guia_turno", input={"id": "DAT-02"})
        responses = [dict(stop_reason="tool_use", content=[call]),
                     dict(stop_reason="end_turn", content=[dict(type="text", text="Consultar DAT-02.")])]
        post = Mock(side_effect=[Mock(json=Mock(return_value=r)) for r in responses])
        answer = ask(self.store, "¿Cómo trato faltantes?", post=post)
        self.assertEqual(answer["evidence"][0]["evidence"]["id"], "DAT-02")
        self.assertIn("DAT-02", post.call_args.kwargs["json"]["messages"][-1]["content"][0]["content"])
        self.assertEqual(self.store.shift()["assigned"], [])

    def test_benchmark_artifact(self):
        data = bundled("evaluation.json")
        model = data["model"]
        self.assertEqual(sum(model[k] for k in ("tn", "fp", "fn", "tp")), data["test"])
        self.assertEqual(10*model["fp"] + 500*model["fn"], model["cost"])
        self.assertEqual(model["tp"] + model["fn"], data["positives"])

