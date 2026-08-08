"""POST /generate-dashboard (working-plan.md section 21)."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.dependencies import get_compiler
from app.models.api import GenerateDashboardRequest, GenerateDashboardResponse
from app.services.compiler import DashboardCompiler

router = APIRouter(tags=["dashboard"])


@router.post("/generate-dashboard", response_model=GenerateDashboardResponse)
def generate_dashboard(
    request: GenerateDashboardRequest,
    compiler: Annotated[DashboardCompiler, Depends(get_compiler)],
) -> GenerateDashboardResponse:
    return compiler.generate(request)
