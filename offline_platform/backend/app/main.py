"""FastAPI application for the local offline Coursera platform."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .api import health, routes_auth, routes_coursera, routes_device, routes_downloads, routes_library, routes_media, routes_progress, routes_settings
from .api.routes_device import device_auth_guard
from .database import SessionLocal, init_db
from .models import Course


def _auto_import() -> None:
    if os.environ.get('OFFLINE_PLATFORM_NO_AUTO_IMPORT') == '1':
        return
    from .services import importer
    from .services.settings import get_settings, path_setting

    try:
        with SessionLocal() as session:
            if session.query(Course).count() > 0:
                return
            settings = get_settings(session)
            library_root = Path(path_setting(settings, 'library_root'))
            if not library_root.is_dir():
                return
            importer.import_library(
                session,
                library_root,
                media_root=Path(path_setting(settings, 'media_root')),
            )
    except Exception:  # a broken archive must not prevent startup
        import logging

        logging.getLogger('uvicorn.error').exception('automatic library import failed')


@asynccontextmanager
async def lifespan(_app: FastAPI):
    import logging

    init_db()
    _auto_import()
    try:
        from .services.downloads import resume_interrupted_jobs

        resumed = resume_interrupted_jobs()
        if resumed:
            logging.getLogger('uvicorn.error').info(
                'resumed %d interrupted download job(s)', resumed
            )
    except Exception:
        logging.getLogger('uvicorn.error').exception('download job resume failed')
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title='Offline Coursera Platform',
        version=config.APP_VERSION,
        description='Local-first learning interface over dl_coursera archives.',
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.DEV_ORIGINS,
        allow_credentials=False,
        allow_methods=['*'],
        allow_headers=['*'],
    )

    # Device-key auth guard: no-op unless OFFLINE_PLATFORM_DEVICE_AUTH=1; LAN clients
    # bypass it while LAN trust is enabled (see routes_device.device_auth_guard).
    guard = [Depends(device_auth_guard)]

    app.include_router(health.router)
    app.include_router(routes_library.router, dependencies=guard)
    app.include_router(routes_media.router, dependencies=guard)
    app.include_router(routes_progress.router, dependencies=guard)
    app.include_router(routes_settings.router, dependencies=guard)
    app.include_router(routes_downloads.router, dependencies=guard)
    app.include_router(routes_coursera.router, dependencies=guard)
    app.include_router(routes_auth.router, dependencies=guard)
    app.include_router(routes_device.router)

    assets_dir = config.FRONTEND_DIST / 'assets'
    if assets_dir.is_dir():
        app.mount('/assets', StaticFiles(directory=str(assets_dir)), name='assets')

    index_file = config.FRONTEND_DIST / 'index.html'

    @app.get('/{full_path:path}', include_in_schema=False)
    def spa(full_path: str):
        if full_path.startswith('api/'):
            return JSONResponse({'detail': 'Not Found'}, status_code=404)
        candidate = (config.FRONTEND_DIST / full_path).resolve()
        if (
            full_path
            and candidate.is_file()
            and config.FRONTEND_DIST.resolve() in candidate.parents
        ):
            return FileResponse(candidate)
        if index_file.is_file():
            # no-cache: the shell must always be revalidated (ETag -> 304), otherwise
            # browsers keep an old bundle reference and miss every new deployment.
            return FileResponse(
                index_file, headers={'Cache-Control': 'no-cache'}
            )
        return JSONResponse(
            {
                'detail': 'Frontend build not found. Run npm install && npm run build '
                'in offline_platform/frontend.'
            },
            status_code=503,
        )

    return app


app = create_app()
