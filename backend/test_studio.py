import unittest

from design_engine import adjust, generate, refactor, targets
from engineering import engineer
from fastapi import HTTPException
from runtime import validate_fields


class StudioTests(unittest.TestCase):
    def setUp(self):
        self.layout = generate("Dashboard, pedidos, clientes e produtos", [], None)

    def test_pages(self):
        self.assertEqual(
            [p["id"] for p in self.layout["pages"]], ["pedidos", "clientes", "produtos"]
        )
        self.assertTrue(self.layout["dashboard"])
        self.assertEqual(targets("Criar tela de equipamentos"), ["Equipamentos"])

    def test_cleanup(self):
        updated, _ = adjust(self.layout, "Adicione a coluna Região em pedidos")
        again, removed = adjust(updated, "Adicione a coluna Região em pedidos")
        self.assertEqual(updated, again)
        self.assertEqual(removed, 1)
        self.assertEqual(refactor(again), 0)
        self.assertNotIn("regiao", engineer(self.layout, [])["schema"]["pedidos"])
        self.assertIn("regiao", engineer(again, [])["schema"]["pedidos"])

    def test_field_limits(self):
        form = self.layout["pages"][0]
        with self.assertRaises(HTTPException):
            validate_fields(form, {"unknown": "x"})
        values = {f["id"]: "" for f in form["fields"]}
        values.update(pedido="P1", quantidade="abc")
        with self.assertRaises(HTTPException):
            validate_fields(form, values)
        values["quantidade"] = "2"
        self.assertEqual(validate_fields(form, values), values)

    def test_stage_design(self):
        changed, _ = adjust(self.layout, "Remova a tela de clientes")
        self.assertEqual(len(changed["pages"]), 2)
        self.assertEqual(len(self.layout["pages"]), 3)
        self.assertFalse(adjust(changed, "Quero um tema escuro")[0]["light"])
        with self.assertRaises(ValueError):
            adjust(generate("Pedidos", [], None), "Remova pedidos")
