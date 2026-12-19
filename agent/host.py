"""Independent API for a dev server that proxies /__forja unchanged."""

from core import install
from fastapi import FastAPI

app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
install(app)
