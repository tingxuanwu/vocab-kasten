"""FastAPI application: CORS, database setup, the /api router and, if configured, the built frontend."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import models  # noqa: F401  (registers the tables before init_db runs create_all)
from app.api import api_router
from app.config import Settings
from app.database import init_db, make_engine, make_session_factory
from app.frontend import FrontendFiles


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    engine = make_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        init_db(engine)
        yield
        engine.dispose()

    app = FastAPI(title="VocabKasten API", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type"],
    )
    app.include_router(api_router, prefix="/api")
    if settings.frontend_dir is not None:
        # The router's fallback: it runs only when no API or docs route matched the path at all.
        # A mount at "/" would also catch a wrong method on an API route (PATCH /api/entries),
        # turning the API's 405 into a 404.
        app.router.default = FrontendFiles(directory=settings.frontend_dir)
    return app


app = create_app()
