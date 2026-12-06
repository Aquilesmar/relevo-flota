import os
import unittest
from unittest.mock import Mock, patch

from assistant_api import ask


@patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-only", "ANTHROPIC_MODEL": "fixture"})
class AssistantEvidenceTests(unittest.TestCase):
    def ask_with(self, calls, consult_results):
        workshop = Mock()
        workshop.consult.side_effect = consult_results
        blocks = [
            dict(type="tool_use", id=f"t{i}", name=name, input=args)
            for i, (name, args) in enumerate(calls)
        ]
        responses = [
            dict(stop_reason="tool_use", content=blocks),
            dict(stop_reason="end_turn", content=[dict(type="text", text="Se asignó RF-999. Quedan 9 cupos.")]),
        ]
        post = Mock(side_effect=[Mock(json=Mock(return_value=response)) for response in responses])
        return ask(workshop, "¿Qué casos están asignados y cuántos cupos quedan?", post=post)

    def test_failed_lookup_does_not_authorize_generated_text(self):
        result = self.ask_with([("guia_turno", {"id": "ZZ-99"})], [{"error": "Guía desconocida."}])
        self.assertEqual(result["evidence"], [])
        self.assertIn("No pude recuperar datos", result["answer"])
        self.assertNotIn("RF-999", result["answer"])

    def test_turn_status_comes_from_the_queue_and_includes_consulted_guide(self):
        queue = dict(free=2, capacity=3, assigned=["RF-043"], queue=[{"id": "RF-043"}, {"id": "RF-090"}])
        guide = dict(id="DAT-02", title="Lecturas faltantes", text="Consultar los campos faltantes.")
        result = self.ask_with(
            [("ficha_caso", {"id": "RF-999"}), ("cola_turno", {}), ("guia_turno", {"id": "DAT-02"})],
            [{"error": "Caso desconocido."}, queue, guide],
        )
        self.assertEqual([row["tool"] for row in result["evidence"]], ["cola_turno", "guia_turno"])
        self.assertIn("Quedan 2 de 3 cupos disponibles.", result["answer"])
        self.assertIn("Revisiones asignadas a RF-043.", result["answer"])
        self.assertIn("Quedan pendientes RF-090.", result["answer"])
        self.assertIn("DAT-02 · Lecturas faltantes", result["answer"])
        self.assertNotIn("RF-999", result["answer"])
