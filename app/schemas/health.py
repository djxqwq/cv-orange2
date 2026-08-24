"""健康检查响应数据模型。"""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """
    健康检查响应体。

    Attributes:
        status: 服务状态，正常时返回 "ok"
    """
    status: str
