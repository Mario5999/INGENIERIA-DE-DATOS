import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from neo4j import AsyncGraphDatabase
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from pymongo import AsyncMongoClient

from app.core.config import get_settings
from app.routers import academic, auth, insights, resources, submissions
from app.services.outbox import run_outbox_worker

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    postgres = AsyncConnectionPool(
        conninfo=settings.postgres_dsn.get_secret_value(),
        min_size=1,
        max_size=10,
        open=False,
        kwargs={"row_factory": dict_row},
    )
    await postgres.open()
    mongo = AsyncMongoClient(
        settings.mongo_uri.get_secret_value(),
        serverSelectionTimeoutMS=2_000,
    )
    neo4j = AsyncGraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_username, settings.neo4j_password.get_secret_value()),
        connection_timeout=3.0,
        max_transaction_retry_time=2.0,
    )

    app.state.settings = settings
    app.state.postgres = postgres
    app.state.mongo = mongo
    app.state.mongo_db = mongo[settings.mongo_database]
    app.state.neo4j = neo4j
    worker = asyncio.create_task(run_outbox_worker(app), name="outbox-worker")
    try:
        yield
    finally:
        worker.cancel()
        try:
            await worker
        except asyncio.CancelledError:
            pass
        await neo4j.close()
        await mongo.close()
        await postgres.close()


app = FastAPI(
    title="MiraiAcademy API",
    description="API REST para la plataforma académica MiraiAcademy.",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(academic.router)
app.include_router(resources.router)
app.include_router(submissions.router)
app.include_router(insights.router)

_frontend = Path(__file__).resolve().parents[2] / "frontend"
if _frontend.is_dir():
    app.mount("/ui", StaticFiles(directory=_frontend), name="ui")


@app.get("/", include_in_schema=False)
async def frontend_home():
    return FileResponse(_frontend / "index.html")


@app.get("/health/live", tags=["health"])
async def liveness():
    return {"status": "alive"}


@app.get("/health/ready", tags=["health"])
@app.get("/health", tags=["health"], include_in_schema=False)
async def readiness(request: Request):
    checks: dict[str, str] = {}

    try:
        async with request.app.state.postgres.connection() as connection:
            await connection.execute("SELECT 1")
        checks["postgresql"] = "ok"
    except Exception:
        checks["postgresql"] = "unavailable"

    try:
        await request.app.state.mongo.admin.command("ping")
        checks["mongodb"] = "ok"
    except Exception:
        checks["mongodb"] = "unavailable"

    try:
        await request.app.state.neo4j.verify_connectivity()
        checks["neo4j"] = "ok"
    except Exception:
        checks["neo4j"] = "unavailable"

    ready = all(status == "ok" for status in checks.values())
    return JSONResponse(
        status_code=200 if ready else 503,
        content={"status": "ready" if ready else "degraded", "dependencies": checks},
    )
