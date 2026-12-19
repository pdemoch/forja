import tempfile
import unittest
from pathlib import Path

from core import Agent, Decision
from fastapi import HTTPException


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.draft = self.root / "preview"
        self.draft.mkdir()
        self.file = self.draft / "index.html"
        self.initial = b"<h1>Clientes</h1>\r\n"
        self.file.write_bytes(self.initial)
        (self.source / "index.html").write_bytes(self.initial)
        (self.source / "models.py").write_text(
            'class Client:\n    __tablename__="customers"\n', encoding="utf8"
        )
        (self.source / "list.py").write_text(
            "from app.models import Client\n", encoding="utf8"
        )
        screen = {
            "label": "Clientes",
            "files": ["index.html", "models.py", "list.py"],
            "title": {"file": "index.html", "anchor": "<h1>Clientes</h1>"},
        }
        self.config = {"screens": {"clients": screen, "other": screen}}
        self.a = Agent(self.config, self.source, self.draft, self.root)

    def test_preview_patch_and_undo(self):
        idx = self.a.ask("clients", "Mude o título para Pessoas")["id"]
        self.assertEqual(self.file.read_bytes(), self.initial)
        patch = self.a.patch("clients", idx)
        self.assertIn("+<h1>Pessoas</h1>", patch)
        self.a.change("clients", Decision(id=idx))
        self.assertEqual(self.a.patch("clients", idx), patch)
        self.assertIn(b"Pessoas", self.file.read_bytes())
        self.assertEqual((self.source / "index.html").read_bytes(), self.initial)
        self.a.change("clients", Decision(id=idx, undo=True))
        self.assertEqual(self.file.read_bytes(), self.initial)

    def test_stale_changes_preserve_manual_edit(self):
        idx = self.a.ask("clients", "Mude o título para Pessoas")["id"]
        self.file.write_bytes(b"manual")
        with self.assertRaises(HTTPException) as exc:
            self.a.change("clients", Decision(id=idx))
        self.assertEqual(exc.exception.status_code, 409)
        self.assertEqual(self.file.read_bytes(), b"manual")

    def test_screen_separation_and_reload(self):
        idx = self.a.ask("clients", "Mude o título para Pessoas")["id"]
        self.assertFalse(self.a.history("other"))
        other = Agent(self.config, self.source, self.draft, self.root)
        self.assertEqual(other.history("clients")[0]["id"], idx)
        with self.assertRaises(HTTPException):
            self.a.change("other", Decision(id=idx))

    def test_schema(self):
        self.a.ask("clients", "Quais tabelas são usadas?")
        self.assertIn("customers", self.a.history("clients")[0]["answer"])

    def test_title_limit(self):
        with self.assertRaises(HTTPException):
            self.a.ask("clients", "Mude o título para {expressão}")
