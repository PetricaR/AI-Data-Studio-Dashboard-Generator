"""FastAPI entrypoint (working-plan.md sections 5, 20)."""
from __future__ import annotations

from fastapi import FastAPI

from app.api.dashboard import router as dashboard_router

app = FastAPI(title="AI Data Studio Dashboard Generator")
app.include_router(dashboard_router)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}
