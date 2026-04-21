from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import get_settings
from app.core.database import Database
from app.core.logging import setup_logging
from app.core.middleware import SessionMiddleware, StructuredLoggingMiddleware


setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    db = Database(settings.database_path)
    await db.connect()
    app.state.db = db
    yield
    await db.close()


settings = get_settings()

app = FastAPI(
    title="Scholar Graph API",
    version="0.1.0",
    description="Paper search, ranking, and graph construction API powered by OpenAlex.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=settings.cors_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(StructuredLoggingMiddleware)
app.add_middleware(SessionMiddleware)

app.include_router(router, prefix="/api")


@app.get("/")
async def root() -> dict[str, str]:
    return {
        "service": "Scholar Graph API",
        "status": "ok",
        "health": "/health",
        "docs": "/docs",
        "search": "/api/papers/search?q=attention%20is%20all%20you%20need",
    }


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
