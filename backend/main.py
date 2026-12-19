import logging

import psycopg
import redis
from blueprint import router as blueprint_router
from control import router
from discovery import router as discovery_router
from exporter import router as export_router
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from journey import router as journey_router
from runtime import router as runtime_router
from starlette.middleware.trustedhost import TrustedHostMiddleware
from studio import router as studio_router

app = FastAPI(title="FORJA", version="0.10.0")
app.include_router(journey_router)
app.include_router(export_router)
app.include_router(blueprint_router)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
app.include_router(router)
app.include_router(studio_router)
app.include_router(runtime_router)
app.include_router(discovery_router)


@app.middleware("http")
async def policy(request: Request, call_next):
    if (
        request.method not in ("GET", "HEAD")
        and request.headers.get("x-forja") != "studio"
    ):
        return JSONResponse({"detail": "Origem inválida."}, 403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse(
        {"detail": "Confira os campos obrigatórios e os limites de caracteres."}, 422
    )


logger = logging.getLogger("uvicorn.error")


def database_ready() -> bool:
    with psycopg.connect(
        host="db", user="forja", connect_timeout=3, options="-c statement_timeout=3000"
    ) as db:
        return db.execute("SELECT 1").fetchone() == (1,)


def cache_ready() -> bool:
    with redis.Redis(
        host="cache",
        socket_timeout=2,
        socket_connect_timeout=2,
        retry=redis.retry.Retry(redis.backoff.NoBackoff(), 0),
    ) as client:
        return bool(client.ping())


@app.get("/api/v1/health")
def health(response: Response) -> dict:
    services = {}
    for name, check in (("PostgreSQL", database_ready), ("Redis", cache_ready)):
        try:
            services[name] = check()
        except (psycopg.Error, redis.RedisError) as error:
            logger.warning("service=%s error=%s", name, type(error).__name__)
            services[name] = False
    ready = all(services.values())
    response.status_code = 200 if ready else 503
    response.headers["Cache-Control"] = "no-store"
    return {"ready": ready, "services": services}


app.mount("/", StaticFiles(directory="dist", html=True, check_dir=False))
