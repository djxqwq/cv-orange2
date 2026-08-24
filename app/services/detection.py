"""树冠检测服务层 – 同步处理，返回多边形轮廓数据。

负责：
- 模型懒加载与缓存（YOLO + SAM）
- 图片下载（从 URL 到临时文件）
- 调度算法层执行检测
"""

import logging
import re
import tempfile
from pathlib import Path
from typing import Any

import requests

logger = logging.getLogger(__name__)

from app.core.config import settings

# ── 模型缓存 ───────────────────────────────────────────────────────
# 首次请求时加载模型，后续复用，避免重复加载耗时

_yolo_model = None
_sam_predictor = None


def _load_models():
    """
    懒加载 YOLO + SAM 模型（进程生命周期内只加载一次）。

    Returns:
        tuple: (yolo_model, sam_predictor)
    """
    from app.services.segment_sam_obb import load_sam_predictor
    from ultralytics import YOLO

    yolo = YOLO(settings.yolo_model_path)
    sam = load_sam_predictor(settings.sam_checkpoint_path)
    return yolo, sam


def _get_models():
    """
    获取模型实例（单例模式）。
    首次调用时加载模型，后续直接返回缓存。
    """
    global _yolo_model, _sam_predictor
    if _yolo_model is None:
        _yolo_model, _sam_predictor = _load_models()
    return _yolo_model, _sam_predictor


# ── 单图处理流程 ───────────────────────────────────────────────────

def _process_single_image(image_path: str) -> dict[str, Any]:
    """
    对单张图片执行检测。

    流程:
      1. 获取 YOLO + SAM 模型实例
      2. 包装 YOLO 的 predict 方法，强制 max_det=10000（默认 300 太小）
      3. 调用算法层的结构化检测函数
      4. 返回包含 image_id, width, height, objects, error 的字典

    Args:
        image_path: 本地图片路径

    Returns:
        dict: 结构化检测结果
    """
    from app.services.segment_sam_obb import segment_with_obb_detection_structured

    yolo, sam = _get_models()

    # 包装 predict：YOLO 默认 max_det=300 太小，航拍图可能有更多树冠
    _orig_predict = yolo.predict

    def _predict_with_max_det(*args, **kwargs):
        kwargs.setdefault("max_det", 10000)
        return _orig_predict(*args, **kwargs)

    yolo.predict = _predict_with_max_det

    try:
        result = segment_with_obb_detection_structured(
            yolo_model=yolo,
            sam_predictor=sam,
            image_path=image_path,
            conf=settings.default_conf,
            iou=settings.default_iou,
            max_side=settings.max_image_side,
        )
        result["error"] = None
    except Exception as e:
        result = {
            "image_id": Path(image_path).name,
            "width": 0,
            "height": 0,
            "objects": [],
            "error": f"分割失败: {e}",
        }

    return result


# ── 公开 API ───────────────────────────────────────────────────────

def process_urls(urls: list[str]) -> list[dict[str, Any]]:
    """
    下载图片并执行同步检测。

    流程:
      1. 遍历 URL 列表，下载图片到临时文件
      2. 对每个成功下载的图片执行检测
      3. 下载失败或检测失败的图片记录 error 字段，不影响其他图片

    Args:
        urls: 图片 URL 列表

    Returns:
        list[dict]: 每张图片的检测结果列表
    """
    local_paths: list[str] = []
    results: list[dict[str, Any]] = []

    ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}

    # 第一步：下载所有图片到临时文件
    for url in urls:
        try:
            resp = requests.get(url, timeout=30, stream=True)
            resp.raise_for_status()

            # 根据 Content-Type 推断扩展名
            ct = resp.headers.get("content-type", "")
            ext = ".jpg"
            for e in ALLOWED_EXTENSIONS:
                if e[1:] in ct:
                    ext = e
                    break

            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=ext)
            for chunk in resp.iter_content(8192):
                tmp.write(chunk)
            tmp.close()
            local_paths.append(tmp.name)
        except Exception as e:
            logger.exception("图片下载或落盘失败: %s", url)
            results.append({
                "image_id": url.split("/")[-1] or url,
                "width": 0,
                "height": 0,
                "objects": [],
                "error": f"处理失败: {url} ({type(e).__name__}: {e})",
            })

    # 第二步：对成功下载的图片执行检测
    for p in local_paths:
        try:
            r = _process_single_image(p)
            results.append(r)
        except Exception as e:
            logger.exception("图片检测失败: %s", p)
            results.append({
                "image_id": Path(p).name,
                "width": 0,
                "height": 0,
                "objects": [],
                "error": f"{type(e).__name__}: {e}",
            })

    return results
