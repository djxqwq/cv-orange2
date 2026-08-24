"""脐橙沙皮检测服务层。

流程：下载 -> 检测 -> 本地落盘 -> 优先上传 M-FILE；
上传失败时保留本地文件，返回 /orange_img/ 相对路径。
"""

from __future__ import annotations

import logging
import tempfile
import uuid
from pathlib import Path
from typing import Any

import cv2
import requests

from app.core.apollo import util
from app.core.config import BASE_DIR, settings
from app.services.file_center import upload_img_to_file_center

logger = logging.getLogger(__name__)

def _load_models():
    """每次请求重新加载两个模型，不做进程内缓存。"""
    from ultralytics import YOLO

    if not settings.orange_seg_model_path:
        raise ValueError("未配置沙皮分割模型路径: orange_seg_model_path")
    if not settings.orange_obb_model_path:
        raise ValueError("未配置沙皮 OBB 模型路径: orange_obb_model_path")

    logger.info(
        "加载沙皮模型 seg=%s obb=%s",
        settings.orange_seg_model_path,
        settings.orange_obb_model_path,
    )
    return YOLO(settings.orange_seg_model_path), YOLO(settings.orange_obb_model_path)


def _project_path(path_value: str) -> Path:
    """相对路径始终以项目根目录为基准。"""
    path = Path(path_value)
    return path if path.is_absolute() else BASE_DIR / path


def marking_box_and_upload(img_name: str, img_file) -> str:
    """
    先落盘，再尝试上传文件中心。
    成功返回 fileUrl；失败返回本地相对路径 /orange_img/{name}。
    """
    upload_dir = _project_path(settings.orange_upload_path)
    upload_dir.mkdir(parents=True, exist_ok=True)
    output_path = upload_dir / img_name
    if not cv2.imwrite(str(output_path), img_file):
        raise ValueError(f"标注图保存失败: {output_path}")

    try:
        image_bytes = util.read_file_byte_array(str(output_path))
        img_url = upload_img_to_file_center(img_name, image_bytes)
        if img_url:
            return img_url
        logger.warning("文件中心返回空 URL，改用本地: %s", img_name)
    except Exception:
        logger.exception("上传文件中心失败，改用本地访问: %s", img_name)

    return f"/orange_img/{img_name}"


def predict_one(image_url: str) -> dict[str, Any]:
    """
    返回 {boxImageUrl, fillImageUrl, ratio}。
    URL 可能是 M-FILE 地址，或本地 /orange_img/... 路径。
    """
    from app.services.peel_detect import detect

    temp_path: str | None = None
    seg_model = None
    obb_model = None
    try:
        response = requests.get(image_url, timeout=30)
        response.raise_for_status()
        url_suffix = Path(image_url.split("?")[0]).suffix.lower()
        suffix = url_suffix if url_suffix in {".png", ".jpg", ".jpeg"} else ".jpg"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp:
            temp.write(response.content)
            temp_path = temp.name

        # 明确要求：每次请求重新加载模型，不复用上一次模型实例。
        seg_model, obb_model = _load_models()
        box_img, fill_img, ratio, extension = detect(
            temp_path,
            seg_model,
            obb_model,
            seg_conf=settings.peel_seg_conf,
            obb_conf=settings.peel_obb_conf,
            obb_iou=settings.peel_obb_iou,
            target_class_id=settings.peel_target_class_id,
        )

        base_name = uuid.uuid4().hex
        if not extension:
            extension = ".jpg"
        box_img_url = marking_box_and_upload(
            base_name + "_box" + extension, box_img
        )
        fill_img_url = marking_box_and_upload(
            base_name + "_orange_fill" + extension, fill_img
        )
        return {
            "boxImageUrl": box_img_url,
            "fillImageUrl": fill_img_url,
            "ratio": ratio,
        }
    finally:
        # 原图仅作为临时输入，用完即删；只保留检测结果图。
        if temp_path:
            Path(temp_path).unlink(missing_ok=True)
        del seg_model, obb_model
        try:
            import gc
            import torch

            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            logger.debug("模型资源清理失败", exc_info=True)
