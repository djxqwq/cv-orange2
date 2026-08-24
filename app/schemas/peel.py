"""脐橙沙皮检测接口的请求/响应数据模型（对齐原 jasmine orange 返回）。"""

from pydantic import BaseModel, Field


class PeelDetectRequest(BaseModel):
    """兼容 POST：单张图片 URL（与原 image_url 含义相同）。"""

    image_url: str = Field(..., description="图片链接")


class OrangePredictData(BaseModel):
    boxImageUrl: str
    fillImageUrl: str
    ratio: float


class YstResult(BaseModel):
    success: bool
    code: int
    message: str
    data: OrangePredictData | None = None
