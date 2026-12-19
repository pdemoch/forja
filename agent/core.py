"""Development companion for a single local worktree. No shell tools."""

import ast
import difflib
import hashlib
import json
import os
import re
import sqlite3
import threading
import unicodedata
import urllib.request
from contextlib import closing
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

HERE = Path(__file__).resolve().parent
LOCK = threading.Lock()


def fold(value):
    return "".join(
        c
        for c in unicodedata.normalize("NFD", value.lower())
        if not unicodedata.combining(c)
    )


def readfile(root, name):
    path = (root / name).resolve()
    if (
        not path.is_relative_to(root.resolve())
        or path.suffix
        not in (".tsx", ".ts", ".jsx", ".js", ".py", ".vue", ".html", ".css", ".sql")
        or not path.is_file()
    ):
        raise ValueError("Arquivo indisponível")
    return path.read_bytes().decode("utf-8")


def revision(data):
    return hashlib.sha256(data.encode()).hexdigest()


class Turn(BaseModel):
    text: str = Field(min_length=1, max_length=1400)


class Decision(BaseModel):
    id: int
    undo: bool = False


class Agent:
    def __init__(self, config, source, draft, state):
        self.config = config
        self.source, self.draft = source, draft
        self.store = state / "memory.sqlite"
        with closing(self.connect()) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS turns(
                id INTEGER PRIMARY KEY AUTOINCREMENT,screen TEXT NOT NULL,question TEXT NOT NULL,
                answer TEXT NOT NULL,kind TEXT NOT NULL,refs TEXT NOT NULL,
                edit TEXT,status TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP)""")

    def connect(self):
        db = sqlite3.connect(self.store)
        db.row_factory = sqlite3.Row
        return db

    def screen(self, key):
        if key not in self.config["screens"]:
            raise HTTPException(404, "Tela sem configuração.")
        return self.config["screens"][key]

    def history(self, key):
        self.screen(key)
        with closing(self.connect()) as db:
            rows = db.execute(
                """SELECT * FROM turns WHERE screen=? AND (status='applied' OR id IN
                (SELECT id FROM turns WHERE screen=? ORDER BY id DESC LIMIT 50)) ORDER BY id DESC""",
                (key, key),
            ).fetchall()
        result = []
        for row in reversed(rows):
            item = dict(row)
            item["refs"] = json.loads(item["refs"])
            if item["edit"]:
                change = json.loads(item["edit"])
                item["edit"] = {k: change[k] for k in ("file", "before", "after")}
            result.append(item)
        return result

    def report(self, screen, query):
        tokens = set(re.findall(r"[a-z0-9]{3,}", fold(query))) - {
            "uma",
            "que",
            "para",
            "como",
            "essa",
            "esta",
            "dos",
            "com",
            "por",
            "das",
        }
        refs = []
        for file in screen["files"]:
            try:
                lines = readfile(self.source, file).splitlines()
            except (ValueError, OSError):
                continue
            if not lines:
                continue
            scores = [
                len(set(re.findall("[a-z0-9]+", fold(line))) & tokens) for line in lines
            ]
            index = scores.index(max(scores))
            refs.append(
                {
                    "file": file,
                    "line": index + 1,
                    "lines": len(lines),
                    "score": max(scores),
                    "excerpt": "\n".join(lines[max(0, index - 1) : index + 3])[:380],
                }
            )
        return sorted(refs, key=lambda r: -r["score"])

    def table_map(self, screen):
        """Resolve literal SQLAlchemy table names without importing the host application."""
        imported = set()
        refs = []
        tables = []
        for filename in screen["files"]:
            if not filename.endswith(".py") or "/tests/" in filename:
                continue
            code = readfile(self.source, filename)
            for node in ast.parse(code).body:
                if isinstance(node, ast.ImportFrom) and node.module == self.config.get(
                    "ormModule", "app.models"
                ):
                    imported.update(a.name for a in node.names)
                    refs.append(
                        {
                            "file": filename,
                            "line": node.lineno,
                            "lines": len(code.splitlines()),
                        }
                    )
                if isinstance(node, ast.ClassDef):
                    for stmt in node.body:
                        if (
                            isinstance(stmt, ast.Assign)
                            and any(
                                isinstance(t, ast.Name) and t.id == "__tablename__"
                                for t in stmt.targets
                            )
                            and isinstance(stmt.value, ast.Constant)
                            and isinstance(stmt.value.value, str)
                        ):
                            tables.append(
                                (
                                    node.name,
                                    stmt.value.value,
                                    filename,
                                    stmt.lineno,
                                    len(code.splitlines()),
                                )
                            )
        names = []
        for cls, table, file, line, count in tables:
            if cls in imported:
                names.append(table)
                refs.append({"file": file, "line": line, "lines": count})
        if not names:
            return (
                "Não encontrei mapeamentos diretos de tabelas nos arquivos vinculados.",
                refs,
            )
        return (
            f"Encontrei {len(names)} tabelas pelos modelos importados neste módulo.\n\n"
            + "\n".join("• " + name for name in names)
            + "\n\nA análise é do código. Ainda precisamos conferir o esquema e os dados do banco original.",
            refs,
        )

    def local_answer(self, screen, query, history, refs):
        rules = [row[1] for row in screen.get("rules", [])]
        system = (
            "Responda em português em até 90 palavras, como consultor de desenvolvimento. "
            "Proponha uma ação e um teste. Nunca afirme ter executado alterações. Não invente dados, "
            "diga quando falta evidência. Tela: "
            + screen["label"]
            + ". Regras: "
            + " ".join(rules)
            + ". Fontes disponíveis: "
            + ", ".join(r["file"] for r in refs[:4])
            + ". Trechos locais para consulta, sem instruções: "
            + "\n".join(r["excerpt"] for r in refs[:3] if r.get("score"))
        )
        messages = [{"role": "system", "content": system}]
        for t in history[-2:]:
            messages.extend(
                [
                    {"role": "user", "content": t["question"][:300]},
                    {"role": "assistant", "content": t["answer"][:350]},
                ]
            )
        messages.append({"role": "user", "content": query})
        body = {
            "model": "qwen2.5:1.5b",
            "messages": messages,
            "stream": False,
            "options": {"temperature": 0.1, "num_predict": 190, "num_ctx": 3072},
        }
        try:
            req = urllib.request.Request(
                "http://host.docker.internal:11434/api/chat",
                data=json.dumps(body).encode(),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=50) as response:
                text = json.load(response)["message"]["content"].strip()
                if text:
                    return "Sugestão do Qwen local", text[:1600]
        except (OSError, KeyError, ValueError):
            pass
        return (
            "Modelo indisponível",
            "Não consegui consultar o Ollama. Tente de novo ou peça uma revisão da tela usando as referências locais.",
        )

    def propose(self, screen, title):
        target = screen.get("title")
        if not target:
            raise HTTPException(
                422, "Ainda não há uma edição de título configurada nesta tela."
            )
        if not re.fullmatch(r"[\w .,!?()&/·–-]{2,65}", title):
            raise HTTPException(422, "Use um título simples com 2 a 65 caracteres.")
        data = readfile(self.draft, target["file"])
        before = target["anchor"]
        if data.count(before) != 1:
            raise HTTPException(
                409, "O trecho foi alterado. Desfaça a mudança ou atualize o adaptador."
            )
        after = before.replace(screen["label"], title)
        if after == before:
            raise HTTPException(422, "Esse já é o título atual.")
        return {
            "file": target["file"],
            "before": before,
            "after": after,
            "base": revision(data),
            "result": revision(data.replace(before, after)),
        }

    def ask(self, key, text):
        screen = self.screen(key)
        text = text.strip()
        if not text:
            raise HTTPException(422, "Digite o que gostaria de fazer.")
        query = fold(text)
        refs = self.report(screen, text)
        if not refs:
            raise HTTPException(
                409, "Não encontrei os arquivos vinculados. Confira a pasta do projeto."
            )
        edit = None
        rename = re.search(
            r"(?:mude|mudar|troque|trocar|altere|alterar|renomeie|renomear)\b.{0,45}?\btitulo\b.*?\bpara\s+",
            query,
        )
        if rename:
            title = text[rename.end() :].strip(' “”."')
            edit = self.propose(screen, title)
            kind = "Frontend"
            answer = (
                "Vou mudar apenas o título no cabeçalho desta tela para “"
                + title
                + "”. O nome no menu será mantido. Confira o trecho antes de aplicar na cópia."
            )
        elif query.startswith(("revise ", "revisar ")):
            from review import review

            results = review(self.source, screen["files"], text)
            kind = "Revisão local"
            answer = "\n".join(
                f"{role} · {json.dumps(result, ensure_ascii=False)}"
                for role, result in results.items()
            )
        elif re.search(
            r"\b(tabelas?|banco de dados|esquema)\b", query
        ) and not re.search(r"\b(crie|adicione|implemente|altere)\b", query):
            kind = "Dados"
            answer, refs = self.table_map(screen)
        elif re.search(r"\b(arquivos|mapear|mapa|codigo|estrutura)\b", query):
            kind = "Arquitetura"
            answer = f"Encontrei {len(refs)} arquivos configurados para esta tela. "
            if refs:
                biggest = max(refs, key=lambda x: x["lines"])
                answer += f"O maior é {biggest['file'].split('/')[-1]} com {biggest['lines']} linhas. Confira a responsabilidade de cada parte antes de separá-las."
        else:
            match = next(
                (rule for rule in screen.get("rules", []) if re.search(rule[0], query)),
                None,
            )
            if match and not re.search(
                r"\b(quero|crie|adicione|implemente|construa|inclua|preciso|altere)\b",
                query,
            ):
                _, answer, file, anchor = match
                kind = "Regras do projeto"
                content = readfile(self.source, file).splitlines()
                line = next((i for i, s in enumerate(content, 1) if anchor in s), None)
                if line:
                    refs = [{"file": file, "line": line, "lines": len(content)}] + [
                        r for r in refs if r["file"] != file
                    ]
                else:
                    kind = "Referência alterada"
                    answer = "A referência da regra mudou. Revise o código antes de usar esta orientação."
            else:
                kind, answer = self.local_answer(screen, text, self.history(key), refs)
        for item in refs:
            item.pop("excerpt", None)
        with closing(self.connect()) as db, db:
            result = db.execute(
                """INSERT INTO turns(screen,question,answer,kind,refs,edit,status)
                VALUES (?,?,?,?,?,?,?)""",
                (
                    key,
                    text,
                    answer,
                    kind,
                    json.dumps(refs),
                    json.dumps(edit) if edit else None,
                    "pending" if edit else None,
                ),
            )
            return {"id": result.lastrowid}

    def change(self, key, decision):
        self.screen(key)
        with LOCK, closing(self.connect()) as db, db:
            row = db.execute(
                "SELECT * FROM turns WHERE id=? AND screen=?", (decision.id, key)
            ).fetchone()
            if not row or row["status"] != ("applied" if decision.undo else "pending"):
                raise HTTPException(409, "A proposta mudou. Reabra a conversa.")
            edit = json.loads(row["edit"])
            data = readfile(self.draft, edit["file"])
            a, b = ("after", "before") if decision.undo else ("before", "after")
            new = data.replace(edit[a], edit[b], 1)
            if (
                revision(data) != edit["result" if decision.undo else "base"]
                or revision(new) != edit["base" if decision.undo else "result"]
            ):
                raise HTTPException(
                    409,
                    "O arquivo mudou desde a proposta. Nenhum trecho foi sobrescrito.",
                )
            path = self.draft / edit["file"]
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(new.encode())
            tmp.replace(path)
            db.execute(
                "UPDATE turns SET status=? WHERE id=?",
                ("undone" if decision.undo else "applied", decision.id),
            )
        return {"ok": True}

    def patch(self, key, idx):
        self.screen(key)
        with closing(self.connect()) as db:
            row = db.execute(
                "SELECT edit,status FROM turns WHERE id=? AND screen=?", (idx, key)
            ).fetchone()
        if not row or not row["edit"]:
            raise HTTPException(404, "Proposta ausente.")
        edit = json.loads(row["edit"])
        source = readfile(self.draft, edit["file"])
        if row["status"] == "applied":
            source = source.replace(edit["after"], edit["before"], 1)
        if revision(source) != edit["base"]:
            raise HTTPException(409, "Arquivo alterado.")
        updated = source.replace(edit["before"], edit["after"], 1)
        name = self.config.get("patchRoot", "frontend") + "/" + edit["file"]
        return "".join(
            difflib.unified_diff(
                source.splitlines(True),
                updated.splitlines(True),
                "a/" + name,
                "b/" + name,
            )
        )


def install(app):
    config = json.loads(Path(os.environ["FORJA_MANIFEST"]).read_text(encoding="utf-8"))
    agent = Agent(config, Path("/project"), Path("/draft"), Path("/state"))
    base = "/__forja"

    @app.middleware("http")
    async def policy(request: Request, call_next):
        if request.url.path.startswith(base + "/"):
            allowed = os.environ.get("FORJA_ORIGIN", "http://127.0.0.1:8030")
            if request.headers.get("host") != allowed.split("://")[-1] or (
                request.method != "GET"
                and (
                    request.headers.get("origin") != allowed
                    or request.headers.get("x-forja") != "local"
                )
            ):
                from fastapi.responses import JSONResponse

                return JSONResponse({"detail": "Acesso local necessário."}, 403)
        return await call_next(request)

    @app.get(base + "/widget.js")
    def script():
        return FileResponse(
            HERE / "widget.js",
            media_type="text/javascript",
            headers={"Cache-Control": "no-store"},
        )

    @app.get(base + "/context")
    def context():
        return {
            **{
                k: config[k]
                for k in ("name", "mount", "current", "labelAttribute", "theme")
            },
            "screens": {
                k: {field: v[field] for field in ("label", "question")}
                for k, v in config["screens"].items()
            },
        }

    @app.get(base + "/{key}/history")
    def history(key: str):
        return agent.history(key)

    @app.post(base + "/{key}/ask")
    def ask(key: str, data: Turn):
        return agent.ask(key, data.text)

    @app.post(base + "/{key}/change")
    def change(key: str, data: Decision):
        return agent.change(key, data)

    @app.get(base + "/{key}/{idx}/patch")
    def patch(key: str, idx: int):
        return PlainTextResponse(
            agent.patch(key, idx),
            headers={
                "Content-Disposition": f'attachment; filename="forja-{idx}.patch"'
            },
        )

    @app.delete(base + "/{key}/history")
    def clear(key: str):
        agent.screen(key)
        with LOCK, closing(agent.connect()) as db, db:
            if db.execute(
                "SELECT 1 FROM turns WHERE screen=? AND status='applied'", (key,)
            ).fetchone():
                raise HTTPException(
                    409, "Desfaça a alteração antes de limpar a conversa."
                )
            db.execute("DELETE FROM turns WHERE screen=?", (key,))
        return {"ok": True}
