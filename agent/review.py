"""Local, scoped reviews. Each selected specialist inspects the configured files."""

import ast
import re
from dataclasses import dataclass

from core import fold, readfile


@dataclass
class Specialist:
    role: str
    pattern: str

    def inspect(self, files):
        if self.role == "Arquitetura":
            return {name: len(text.splitlines()) for name, text in files.items()}
        if self.role == "Dados":
            tables = set()
            for text in files.values():
                tables.update(
                    re.findall(r"(?i)CREATE TABLE (?:IF NOT EXISTS )?([a-z_]+)", text)
                )
            return sorted(tables)
        if self.role == "Qualidade":
            return [
                n.name
                for name, text in files.items()
                if name.endswith(".py")
                for n in ast.walk(ast.parse(text))
                if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")
            ]
        return {
            name: len(re.findall(r"<(?:button|input|select)\b", text))
            for name, text in files.items()
            if name.endswith((".html", ".js", ".tsx"))
        }


def review(root, paths, request):
    files = {p: readfile(root, p) for p in paths}
    roles = {
        "Arquitetura": ".",
        "Dados": "dados|banco|tabelas|schema",
        "Qualidade": "testes|qualidade",
        "Interface": "interface|tela|desktop",
    }
    team = [
        Specialist(role, pattern)
        for role, pattern in roles.items()
        if re.search(pattern, fold(request))
    ]
    return {agent.role: agent.inspect(files) for agent in team}
