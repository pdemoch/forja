import unittest
from unittest.mock import patch

from discovery import HTTPException, next_question, suggestion


class DiscoveryTests(unittest.TestCase):
    def test_business_rules(self):
        from benchmark import CASES

        for (_, answer), marker in zip(
            CASES, ["duplicidade", "limitação", "limite", "denominador"], strict=True
        ):
            result = next_question({"ux": None}, [{"answer": answer, "kind": "fact"}])
            self.assertIn(marker, result)

    def test_followups(self):
        project = {"goal": "Planejar", "ux": None}
        self.assertIn("Planejar", next_question(project, []))
        for kind, marker in [
            ("gap", "esclarecer"),
            ("hypothesis", "hipótese"),
            ("requirement", "validar"),
            ("fact", "regra"),
        ]:
            with self.subTest(kind=kind):
                self.assertIn(
                    marker, next_question(project, [{"kind": kind, "answer": "abc"}])
                )

    @patch("discovery.snapshot", return_value=({}, {"entries": []}))
    @patch("discovery.suggest", side_effect=TimeoutError)
    def test_unavailable(self, model, snapshot):
        with self.assertRaises(HTTPException) as error:
            suggestion(None, (None, {"role": "owner"}, None))
        self.assertEqual(error.exception.status_code, 503)
