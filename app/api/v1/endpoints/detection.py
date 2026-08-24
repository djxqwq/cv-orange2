"""树冠检测端点 – 同步处理图片 URL。

接收图片链接列表，调用服务层执行检测，返回结构化结果。
"""

import asyncio

from fastapi import APIRouter, HTTPException

from app.core.config import settings
from app.schemas.detection import DetectRequest, DetectResponse, ImageResult, CrownObject
from app.services.detection import process_urls

router = APIRouter(tags=["detection"])


@router.post("/detect/tree", response_model=DetectResponse)
async def detect_urls(body: DetectRequest):
    """
    提交图片链接，同步返回树冠识别结果。

    流程:
      1. 校验请求参数（至少一个 URL）
      2. 调用 services/detection.py 下载图片并执行 YOLO OBB + SAM 分割
      3. 将原始 dict 结果转换为 Pydantic 响应模型

    注意: 该接口是同步阻塞的，首次请求会加载模型（较慢），后续复用。
    超时由 settings.request_timeout 控制（默认 120s），超时返回 504。
    """
    if not body.urls:
        raise HTTPException(400, "请提供至少一个图片链接")

    try:
        raw_results = await asyncio.wait_for(
            asyncio.to_thread(process_urls, body.urls),
            timeout=settings.request_timeout,
        )
    except asyncio.TimeoutError:
        raise HTTPException(
            504,
            f"检测超时（>{settings.request_timeout}s），请减少图片数量或联系管理员",
        )

    # 将 dict 结果映射为 Pydantic 模型
    results = []
    for r in raw_results:
        objects = [
            CrownObject(
                id=obj["id"],
                class_name=obj.get("class", "tree_crown"),
                confidence=obj.get("confidence", 0.0),
                obb=obj.get("obb", []),
                polygon=obj.get("polygon", []),
                mask_area=obj.get("mask_area", 0),
            )
            for obj in r.get("objects", [])
        ]
        results.append(
            ImageResult(
                image_id=r["image_id"],
                width=r.get("width", 0),
                height=r.get("height", 0),
                objects=objects,
                error=r.get("error"),
            )
        )

    return DetectResponse(results=results)
