"""脐橙沙皮检测算法层。

从 cv-jasmine-inference orange 分支的 orange_predict_service 迁移：
- YOLO 分割提取橙子区域（默认 class=49，取最大面积）
- 对目标区域做 OBB 病斑检测
- 计算病斑覆盖占比，输出框选/填充标注图
"""

from __future__ import annotations

import logging
import os
from typing import Any

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# OBB 模型类别颜色 (BGR)，对齐原 jasmine core/const.py
OBB_CLASS_COLORS: dict[int, tuple[int, int, int]] = {
    0: (0, 255, 0),  # 绿色 - 糙皮
    1: (0, 0, 255),  # 红色 - 溃疡
    2: (255, 0, 0),  # 蓝色 - 沙皮
}


def _is_pic(file: str) -> bool:
    return file.lower().endswith((".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"))


def extract_segmented_regions(seg_results: Any, original_image: np.ndarray, seg_model: Any):
    """从分割结果中提取所有分割区域。"""
    segmented_regions = []
    image_shape = original_image.shape

    for result in seg_results:
        if result.masks is None:
            continue

        masks = result.masks.data.cpu().numpy()
        boxes = result.boxes.xyxy.cpu().numpy()
        classes = result.boxes.cls.cpu().numpy()
        confs = result.boxes.conf.cpu().numpy()

        for obj_idx in range(len(masks)):
            class_id = int(classes[obj_idx])
            class_name = (
                seg_model.names[class_id]
                if hasattr(seg_model, "names")
                else f"class_{class_id}"
            )
            conf = float(confs[obj_idx])

            pred_box = boxes[obj_idx]
            pred_bbox_area = int((pred_box[2] - pred_box[0]) * (pred_box[3] - pred_box[1]))

            mask = masks[obj_idx]
            if mask.shape != image_shape[:2]:
                mask = cv2.resize(
                    mask,
                    (image_shape[1], image_shape[0]),
                    interpolation=cv2.INTER_NEAREST,
                )

            if mask.max() <= 1.0:
                mask_binary = (mask > 0.5).astype(np.uint8) * 255
            else:
                mask_binary = (mask > 127).astype(np.uint8) * 255

            mask_area = int(np.sum(mask_binary > 0))

            ys_nonzero, xs_nonzero = np.where(mask_binary > 0)
            if len(xs_nonzero) == 0 or len(ys_nonzero) == 0:
                continue

            x1 = max(0, int(xs_nonzero.min()))
            y1 = max(0, int(ys_nonzero.min()))
            x2 = min(image_shape[1], int(xs_nonzero.max()) + 1)
            y2 = min(image_shape[0], int(ys_nonzero.max()) + 1)

            cropped_mask = mask_binary[y1:y2, x1:x2]
            cropped_image = original_image[y1:y2, x1:x2].copy()
            cropped_image[np.where(cropped_mask == 0)] = 0

            if cropped_image.size > 0 and cropped_mask.size > 0:
                segmented_regions.append(
                    (
                        cropped_mask,
                        cropped_image,
                        (x1, y1, x2, y2),
                        class_id,
                        class_name,
                        mask_area,
                        pred_bbox_area,
                        conf,
                    )
                )

    return segmented_regions


def filter_by_class(regions, class_id: int):
    return [r for r in regions if r[3] == class_id]


def get_largest_region(regions):
    return max(regions, key=lambda r: r[5]) if regions else None


def calculate_obb_area_by_class(det_results: Any, image_shape: tuple[int, int]) -> dict[int, int]:
    """按类别计算 OBB 检测框的实际覆盖面积（重叠去重）。"""
    class_masks: dict[int, np.ndarray] = {}

    for r in det_results:
        if r.obb is not None and len(r.obb) > 0:
            obb_coords = r.obb.xyxyxyxy.cpu().numpy()
            classes = r.obb.cls.cpu().numpy()

            for obj_idx, obb in enumerate(obb_coords):
                class_id = int(classes[obj_idx])
                if class_id not in class_masks:
                    class_masks[class_id] = np.zeros(
                        (image_shape[0], image_shape[1]), dtype=np.uint8
                    )

                pts = obb.astype(np.int32)
                pts[:, 0] = np.clip(pts[:, 0], 0, image_shape[1] - 1)
                pts[:, 1] = np.clip(pts[:, 1], 0, image_shape[0] - 1)
                cv2.fillPoly(class_masks[class_id], [pts], 255)

    return {cid: int(np.sum(mask > 0)) for cid, mask in class_masks.items()}


def draw_detections(output_image: np.ndarray, det_results: Any, filled: bool) -> None:
    for r in det_results:
        if r.obb is not None and len(r.obb) > 0:
            obb_coords = r.obb.xyxyxyxy.cpu().numpy()
            classes = r.obb.cls.cpu().numpy()
            for obj_idx, obb in enumerate(obb_coords):
                class_id = int(classes[obj_idx])
                color = OBB_CLASS_COLORS.get(class_id, (0, 0, 255))
                pts = obb.astype(np.int32)
                if filled:
                    cv2.fillPoly(output_image, [pts], color)
                else:
                    cv2.polylines(
                        output_image, [pts], isClosed=True, color=color, thickness=2
                    )
        elif r.boxes is not None and len(r.boxes) > 0:
            boxes = r.boxes.xyxy.cpu().numpy()
            classes = r.boxes.cls.cpu().numpy()
            for obj_idx, xyxy in enumerate(boxes):
                class_id = int(classes[obj_idx])
                color = OBB_CLASS_COLORS.get(class_id, (0, 0, 255))
                x1, y1, x2, y2 = xyxy.astype(int)
                if filled:
                    cv2.rectangle(output_image, (x1, y1), (x2, y2), color, -1)
                else:
                    cv2.rectangle(output_image, (x1, y1), (x2, y2), color, 2)


def detect(
    image_path: str,
    seg_model: Any,
    obb_model: Any,
    *,
    seg_conf: float = 0.1,
    obb_conf: float = 0.45,
    obb_iou: float = 0.3,
    target_class_id: int = 49,
) -> tuple[np.ndarray, np.ndarray, float, str]:
    """
    对单张图片执行沙皮检测。

    Returns:
        (box_image, fill_image, ratio, extension)

    Raises:
        ValueError: 图片无效或未检测到目标橙子
    """
    if not _is_pic(image_path):
        raise ValueError(f"不支持的图片格式: {image_path}")

    original_image = cv2.imread(image_path)
    if original_image is None:
        raise ValueError(f"图片无法加载: {image_path}")

    seg_results = seg_model(image_path, conf=seg_conf, verbose=False)
    regions = extract_segmented_regions(seg_results, original_image, seg_model)
    regions = filter_by_class(regions, target_class_id)
    if not regions:
        raise ValueError("未检测到橙子")

    chosen = get_largest_region(regions)
    if not chosen:
        raise ValueError("无法获取目标橙子区域")

    (
        _target_mask,
        target_cropped,
        _target_bbox,
        _target_class_id,
        _target_class_name,
        total_seg_area,
        _pred_bbox_area,
        _conf,
    ) = chosen

    if target_cropped.size == 0:
        raise ValueError("目标橙子裁剪图像为空")

    det_results = obb_model(
        target_cropped,
        verbose=False,
        conf=obb_conf,
        max_det=1000,
        agnostic_nms=True,
        iou=obb_iou,
    )

    cropped_shape = target_cropped.shape[:2]
    class_areas = calculate_obb_area_by_class(det_results, cropped_shape)
    total_box_area = sum(class_areas.values())

    box_image = target_cropped.copy()
    fill_image = target_cropped.copy()
    draw_detections(box_image, det_results, filled=False)
    draw_detections(fill_image, det_results, filled=True)

    ratio = (total_box_area / total_seg_area * 100) if total_seg_area > 0 else 0.0

    _, extension = os.path.splitext(os.path.basename(image_path))
    if not extension:
        extension = ".jpg"
    return box_image, fill_image, float(ratio), extension
