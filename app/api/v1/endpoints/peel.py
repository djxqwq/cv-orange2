"""脐橙沙皮检测端点 – 对齐原 jasmine orange 返回格式。"""

import asyncio
import logging
import uuid

from fastapi import APIRouter, HTTPException, Request

from app.core.config import settings
from app.schemas.peel import PeelDetectRequest, YstResult
from app.services.peel import predict_one

logger = logging.getLogger(__name__)

router = APIRouter(tags=["peel"])


def _yst_success(data: dict) -> dict:
    return {
        "success": True,
        "code": 200,
        "message": "成功",
        "data": data,
    }


def _yst_fail(msg: str) -> dict:
    return {
        "success": False,
        "code": 1000,
        "message": msg,
        "data": None,
    }


def _to_absolute_url(request: Request, url: str) -> str:
    """文件中心 URL 原样返回；本地相对路径补全为可访问地址。"""
    if url.startswith("http://") or url.startswith("https://"):
        return url
    base = str(request.base_url).rstrip("/")
    if not url.startswith("/"):
        url = "/" + url
    return f"{base}{url}"


async def _run_predict(image_url: str, request: Request) -> dict:
    request_id = uuid.uuid4()
    try:
        raw = await asyncio.wait_for(
            asyncio.to_thread(predict_one, image_url),
            timeout=settings.request_timeout,
        )
    except asyncio.TimeoutError:
        raise HTTPException(
            504,
            f"检测超时（>{settings.request_timeout}s）",
        )
    except Exception as e:
        logger.exception(
            "request_id=%s|image_url=%s|沙皮检测失败", request_id, image_url
        )
        return _yst_fail(f"{type(e).__name__}: {e}")

    box_url = _to_absolute_url(request, raw["boxImageUrl"])
    fill_url = _to_absolute_url(request, raw["fillImageUrl"])
    logger.info(
        "request_id=%s|image_url=%s|box_img_url=%s|fill_img_url=%s",
        request_id,
        image_url,
        box_url,
        fill_url,
    )
    return _yst_success({
        "boxImageUrl": box_url,
        "fillImageUrl": fill_url,
        "ratio": raw["ratio"],
    })


@router.post("/detect/orange", response_model=YstResult)
async def detect_orange(body: PeelDetectRequest, request: Request):
    """
    脐橙沙皮检测。

    请求体：{"image_url": "https://..."}
    返回：{success, code, message, data: {boxImageUrl, fillImageUrl, ratio}}
    优先返回 M-FILE URL；上传失败时返回本机 /orange_img/ 地址。
    """
    if not body.image_url:
        return _yst_fail("请提供 image_url")
    return await _run_predict(body.image_url, request)
