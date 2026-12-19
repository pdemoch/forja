"""Disposable data for the Nexus workbench. Never import a Nexus .env or volume."""

import gzip
import json
import os
from datetime import date, datetime, timezone

if os.environ.get("DATABASE_URL") != "sqlite:////tmp/forja-lab.sqlite":
    raise RuntimeError("A prévia exige seu próprio SQLite temporário.")

from app.bootstrap.api import app
from app.core.database import SessionLocal, engine
from app.core.settings import settings
from app.models import (
    Base,
    Dataset,
    DatasetPartition,
    ExtractionRun,
    SalesOrderLine,
    SilverProduct,
)
from app.modules.bronze.application.catalog import DATASETS
from core import install
from fastapi.responses import JSONResponse


def seed():
    Base.metadata.create_all(engine)
    now = datetime.now(timezone.utc)
    settings.data_dir.mkdir(exist_ok=True, parents=True)
    with SessionLocal() as db:
        if db.get(Dataset, 150):
            return
        for d in DATASETS:
            db.add(
                Dataset(
                    report_id=d.report_id,
                    name=d.name,
                    extraction_mode=d.extraction_mode,
                    retention_policy=d.retention_policy,
                    description=d.description,
                )
            )
        for report in (150, 152, 188):
            db.add(
                ExtractionRun(
                    run_id=f"lab-{report}",
                    report_id=report,
                    status="completed",
                    created_at=now,
                )
            )
        products = [
            ("Arroz integral", "Cereais"),
            ("Café moído", "Bebidas"),
            ("Farinha de aveia", "Cereais"),
        ]
        rows = []
        for i, (name, cat) in enumerate(products, 1):
            code = f"LAB-{i:02d}"
            rows.append({"cod": code, "descricao": name, "categoria": cat})
            db.add(
                SilverProduct(
                    product_code=code,
                    source_run_id="lab-152",
                    source_row_number=i,
                    source_started_at=now,
                    source_completed_at=now,
                    description=name,
                    group_code="Laboratório",
                    category=cat,
                )
            )
            for m in range(36):
                year, month = divmod((now.year - 2) * 12 + m, 12)
                dt = date(year, month + 1, 1)
                if dt >= now.date().replace(day=1):
                    continue
                qty = 20 * i + month * 2
                db.add(
                    SalesOrderLine(
                        order_date=dt,
                        source_run_id="lab-150",
                        source_row_number=i * 100 + m,
                        source_started_at=now,
                        source_completed_at=now,
                        customer_code="1",
                        store_code="01",
                        customer_store_key="1_01",
                        product_code=code,
                        quantity_ordered=qty,
                        amount_ordered=qty * 10,
                    )
                )
        customer = {
            "cod": "1",
            "loja": "01",
            "cgc": "12.345.678/0001-99",
            "razao social": "Cliente de demonstração",
        }
        for report, entries in [(188, [customer]), (152, rows)]:
            filename = f"demo-{report}.jsonl.gz"
            path = settings.data_dir / filename
            payload = "".join(json.dumps(r) + "\n" for r in entries).encode()
            with gzip.open(path, "wb") as stream:
                stream.write(payload)
            db.add(
                DatasetPartition(
                    report_id=report,
                    partition_key="current",
                    artifact_path=filename,
                    source_run_id=f"lab-{report}",
                    row_count=len(entries),
                    source_bytes=len(payload),
                    artifact_bytes=path.stat().st_size,
                    updated_at=now,
                )
            )
        db.commit()


@app.middleware("http")
async def restrict_lab(request, call_next):
    path = request.url.path
    if path.startswith("/api/") and (
        path.endswith("/extraction-metrics")
        or (request.method != "GET" and not path.startswith("/api/v1/planning/annual/"))
    ):
        return JSONResponse(
            {
                "detail": "A prévia usa dados fictícios. Extrações e importações estão desligadas."
            },
            403,
        )
    return await call_next(request)


seed()
install(app)
