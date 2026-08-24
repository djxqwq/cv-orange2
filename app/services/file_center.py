"""文件中心上传（对齐 cv-jasmine-inference upload_img_to_file_center）。"""

from __future__ import annotations

import json
import logging

import py_eureka_client.eureka_client as eureka_client

from app.core import const
from app.core.config import settings

logger = logging.getLogger(__name__)


def upload_img_to_file_center(
    image_name: str,
    image_bytes: str,
    expire_time: str = "FOREVER",
):
    """
    上传图片到文件中心 M-FILE
    :param expire_time:
    :param image_name:
    :param image_bytes: base64 字符串（与原 util.read_file_byte_array 一致）
    :return: fileUrl
    """
    uri = "/file/uploadFile"
    upload_img_request = {
        "originName": image_name,
        "fileContent": image_bytes,
        "configCode": settings.file_config_code,
        "operId": 1,
        "operType": "YST",
        "expireTime": expire_time,
        "filePath": settings.file_path,
    }
    try:
        result_data = eureka_client.do_service(
            app_name=const.FILE_APP_NAME,
            method="POST",
            headers={"Content-Type": "application/json"},
            data=json.dumps(upload_img_request),
            service=uri,
        )
        result = json.loads(result_data)
        return result["data"]["fileUrl"]
    except Exception as e:
        logger.error("上传图片到文件中心异常,异常内容%s", e)
        raise
