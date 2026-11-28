from __future__ import annotations

from fastapi import APIRouter, Request, Response, status

from app.shared.infrastructure.database import ping

router = APIRouter(tags=["health"])


@router.get("/health/live")
async def live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready")
async def ready(request: Request, response: Response) -> dict[str, str]:
    if await ping(request.app.state.engine):
        return {"status": "ok", "database": "up"}
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "unavailable", "database": "down"}
