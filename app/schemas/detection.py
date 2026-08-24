"""检测接口的请求/响应数据模型。

定义树冠检测接口的输入输出结构，使用 Pydantic 进行参数校验和序列化。
"""

from pydantic import BaseModel, Field


class DetectRequest(BaseModel):
    """
    检测请求体。

    Attributes:
        urls: 图片链接列表，至少需要一个链接
    """
    urls: list[str] = Field(..., min_length=1, description="图片链接列表")


class CrownObject(BaseModel):
    """
    单个树冠对象的结构化数据。

    Attributes:
        id: 树冠编号，从1开始
        class_name: 类别名称，默认 "tree_crown"
        confidence: 检测置信度 (0-1)
        obb: 旋转包围盒 (OBB) 的4个顶点坐标 [[x1,y1], [x2,y2], [x3,y3], [x4,y4]]
        polygon: 树冠轮廓多边形坐标点 [[x1,y1], ...]，首尾闭合
        mask_area: 树冠相对像素面积（SAM 分割掩码的像素数）
    """
    id: int = Field(description="树冠编号，从1开始")
    class_name: str = Field(default="tree_crown", description="类别")
    confidence: float = Field(description="置信度")
    obb: list[list[int]] = Field(description="旋转包围盒4个顶点 [[x1,y1],...]")
    polygon: list[list[int]] = Field(description="树冠轮廓多边形坐标点 [[x1,y1],...]")
    mask_area: int = Field(description="树冠相对像素面积")


class ImageResult(BaseModel):
    """
    单张图片的检测结果。

    Attributes:
        image_id: 图片文件名（不含路径）
        width: 原图原始像素宽度
        height: 原图原始像素高度
        objects: 检测到的树冠对象列表
        error: 错误信息，成功时为 None
    """
    image_id: str = Field(description="图片文件名")
    width: int = Field(description="原图原始像素宽度")
    height: int = Field(description="原图原始像素高度")
    objects: list[CrownObject] = Field(default_factory=list)
    error: str | None = Field(default=None, description="错误信息")


class DetectResponse(BaseModel):
    """
    检测接口响应体。

    Attributes:
        results: 每张图片的检测结果列表
    """
    results: list[ImageResult] = Field(default_factory=list)
