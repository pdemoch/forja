import io
import json
import unittest
from unittest.mock import patch

import discovery
from insights import extract


class InsightTests(unittest.TestCase):
    def test_candidates(self):
        rows = [
            {
                "seq": 1,
                "kind": "fact",
                "answer": "O sistema deve listar pedidos. Falta definir o prazo.",
            },
            {
                "seq": 2,
                "kind": "fact",
                "answer": "O sistema não deve listar pedidos. Se atrasar, avisar.",
            },
        ]
        items = extract(rows)
        self.assertEqual(
            {i["category"] for i in items},
            {"gap", "rule", "entities", "conflict", "requirement"},
        )
        self.assertEqual(
            next(i["refs"] for i in items if i["category"] == "conflict"), [1, 2]
        )
        self.assertEqual(rows[0]["kind"], "fact")

    def test_routing(self):
        self.assertEqual(discovery.route([]), discovery.MODEL)
        self.assertEqual(
            discovery.route([{"kind": "hypothesis", "answer": "Teste"}]), "qwen2.5:1.5b"
        )

    @patch.object(discovery, "EXTERNAL_URL", "")
    def test_disabled(self):
        with self.assertRaises(discovery.HTTPException) as result:
            discovery.suggest({"goal": "Teste", "ux": None}, [], external=True)
        self.assertEqual(result.exception.status_code, 403)

    @patch.object(discovery, "EXTERNAL_URL", "https://example.invalid/chat/completions")
    @patch.object(discovery, "EXTERNAL_KEY", "fixture")
    @patch.object(discovery, "EXTERNAL_MODEL", "demo")
    @patch("urllib.request.build_opener")
    def test_external_fixture(self, opener):
        question = "Como definir o prazo?"
        content = json.dumps({"pergunta": question})
        body = {"choices": [{"message": {"content": content}}]}
        opener.return_value.open.return_value = io.BytesIO(json.dumps(body).encode())
        self.assertEqual(
            discovery.suggest({"goal": "Teste", "ux": None}, [], external=True),
            question,
        )
