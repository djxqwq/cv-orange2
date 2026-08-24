"""健康检查端点。

用于监控系统检查服务是否正常运行。
"""

from fastapi import APIRouter

from app.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """
    健康检查接口。

    Returns:
        HealthResponse: 服务状态，正常返回 {"status": "ok"}
    """
    return HealthResponse(status="ok")
