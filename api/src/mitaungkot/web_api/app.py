"""FastAPI application factory."""

from __future__ import annotations

import asyncio
import logging
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .. import __version__, backup, baseline
from ..config import get_settings
from ..connectors.service import scheduler, seed_packs
from ..db import init_engine
from ..engine.pack import PackError
from ..mcp_server import http_app as mcp_http_app
from .discovery import router as discovery
from .routes_account import auth, missions, trips
from .routes_admin import admin
from .routes_admin import public as ui_public
from .routes_archive import admin as archive_admin
from .routes_archive import history
from .routes_connectors import reload_pack
from .routes_connectors import router as connectors
from .routes_marine import router as marine
from .routes_ops import admin as ops_admin
from .routes_ops import router as baseline_router
from .routes_public import router as public

log = logging.getLogger("mitaungkot")


def _warm_up() -> None:
    """Load the default pack and build its derived fields so the first request is not the slow one."""
    try:
        from ..engine.habitat import habitat_fields
        from ..engine.route import RouteGrid
        from .deps import _registry

        settings = get_settings()
        pack = _registry(str(settings.packs_dir), settings.default_pack).get()
        habitat_fields(pack)
        RouteGrid.from_pack(pack, 1.0)
        from ..engines import astronomy

        log.info("ephemeris for the sky cross-check: %s", "ready" if astronomy.available() else "unavailable")
        log.info("pack %s warmed up", pack.id)
    except Exception:
        log.exception("warm-up failed")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    settings.packages_dir.mkdir(parents=True, exist_ok=True)
    seeded = seed_packs(settings)
    if seeded:
        log.info("seeded packs: %s", seeded)
    init_engine()
    threading.Thread(target=_warm_up, name="warm-up", daemon=True).start()
    if settings.secret_key.startswith("dev-only"):
        log.warning("MITA_SECRET_KEY is the development default: set a random value before exposing this service")
    refresher = asyncio.create_task(scheduler(reload_pack))
    backups = asyncio.create_task(backup.scheduler())
    baselines = asyncio.create_task(baseline.scheduler())
    try:
        async with app.state.mcp_app.router.lifespan_context(app.state.mcp_app):
            yield
    finally:
        refresher.cancel()
        backups.cancel()
        baselines.cancel()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Mita Ungkot API",
        version=__version__,
        summary="Verified, offline-capable fishing-trip advice for small-scale fishers.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"],
        expose_headers=["X-Content-SHA256"],
    )

    @app.exception_handler(PackError)
    async def _pack_error(_: Request, exc: PackError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    for router in (public, auth, missions, trips, marine, connectors, admin, ui_public, history, archive_admin, ops_admin, baseline_router):
        app.include_router(router, prefix="/api/v1")

    app.include_router(discovery)  # /.well-known/* and /llms.txt, before the web page catch-all

    # remote MCP: the same tools as `mita-mcp`, served over streamable HTTP at /mcp
    app.state.mcp_app = mcp_http_app()
    app.router.routes.extend(app.state.mcp_app.routes)

    dist = settings.web_dist
    if (dist / "index.html").is_file():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        async def spa(path: str) -> FileResponse:
            if path.startswith(("api/", "mcp")):  # an unknown API route is a 404, never the web page
                raise HTTPException(404, "not found")
            target = (dist / path).resolve()
            if path and target.is_file() and dist.resolve() in target.parents:
                return FileResponse(target)
            return FileResponse(dist / "index.html")

    return app


app = create_app()
