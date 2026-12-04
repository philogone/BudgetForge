from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from .bootstrap import ensure_first_admin
from .config import settings
from .db import engine
from .routers import auth, budget, dashboard, exports, expenses, external


@asynccontextmanager
async def lifespan(app: FastAPI):
    await ensure_first_admin()
    if settings.seed_demo:
        from .seed import seed_demo
        await seed_demo()
    yield
    await engine.dispose()


app = FastAPI(
    title="BudgetForge — API",
    version="1.0.0",
    description="Gestion de budget IT. Interface interne (JWT) et API externe en lecture seule "
                "(`/api/v1/external`, en-tête `X-API-Key`).",
    docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json", lifespan=lifespan,
)
for r in (auth, budget, expenses, dashboard, exports, external):
    app.include_router(r.router)


@app.get("/api/health", tags=["Technique"])
async def health():
    async with engine.connect() as c:
        await c.execute(text("select 1"))
    return {"status": "ok"}
