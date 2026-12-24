"""Build an isolated SQLite fixture per profile. No ERP access and no overwrite."""
import argparse
import csv
import json
import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def build(company, output):
    config = load_json(ROOT / "config" / (company + ".json"))
    schema = load_json(ROOT / "schema.json")
    source = ROOT / config["source"]["directory"]
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    # Reserve exclusively; never replace an existing database.
    with output.open("xb"):
        pass
    try:
        with closing(sqlite3.connect(output)) as db, db:
            for table, columns in schema.items():
                defs = ", ".join('"' + field + '" ' + typ for field, typ in columns.items())
                db.execute('CREATE TABLE "' + table + '" (' + defs + ')')
                with (source / (table + ".csv")).open(encoding="utf-8", newline="") as f:
                    reader = csv.DictReader(f)
                    if reader.fieldnames != list(columns):
                        raise ValueError("Header mismatch: " + table)
                    vals = [[float(r[c]) if typ == "REAL" else int(r[c]) if typ == "INTEGER" else r[c]
                             for c, typ in columns.items()] for r in reader]
                db.executemany('INSERT INTO "' + table + '" VALUES (' + ",".join("?" for _ in columns) + ")", vals)
        print("Base sintética criada:", output)
    except Exception:
        output.unlink(missing_ok=True)
        raise

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("company", choices=["empresa_a", "empresa_b"])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    build(args.company, args.output or ROOT / (args.company + ".sqlite"))
