"""FastAPI application for the local offline Coursera platform."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .api import health, routes_library
from .database import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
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

    app.include_router(health.router)
    app.include_router(routes_library.router)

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
            return FileResponse(index_file)
        return JSONResponse(
            {
                'detail': 'Frontend build not found. Run npm install && npm run build '
                'in offline_platform/frontend.'
            },
            status_code=503,
        )

    return app


app = create_app()
