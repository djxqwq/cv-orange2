import asyncio
import logging

import py_eureka_client.eureka_client as eureka_client

from app.core.apollo import apollo
from app.core.config import settings
from app.core.utils.ip_util import get_ip

logger = logging.getLogger(__name__)


def _resolve_eureka_server() -> str:
    """优先 Apollo，其次环境变量 EUREKA_SERVER_URL。"""
    server = None
    if settings.apollo_url:
        try:
            server = apollo.get_value_by_app(
                "rainbow-fish.public",
                "rainbow-fish.public",
                "default",
                "eureka.client.serviceUrl.defaultZone",
            )
            logger.info("Apollo 读取 eureka.client.serviceUrl.defaultZone=%s", server)
        except Exception:
            logger.exception("从 Apollo 读取 Eureka 地址失败")

    if not server:
        server = settings.eureka_server_url or None
        if server:
            logger.info("使用配置 EUREKA_SERVER_URL=%s", server)

    if not server:
        raise RuntimeError(
            "无法获取 Eureka 地址：Apollo 返回空，且未配置 EUREKA_SERVER_URL。"
            "请检查 APOLLO_URL 网络，或在 .env 中设置 EUREKA_SERVER_URL"
        )
    return server


async def init_eureka():
    """
    这里必须要这样写，否则用uvicorn命令启动会失败
    将eureka循环事件加入到uvicorn中
    :return:
    """
    eureka_server = _resolve_eureka_server()
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(
        None,
        eureka_client.init,
        eureka_server,
        "",
        "",
        "",
        {},
        "http",
        "",
        "",
        "/eureka",
        True,
        True,
        True,
        None,
        settings.app_name,
        "",
        get_ip(),
        get_ip(),
        "",
        settings.port,
        True,
        eureka_client._DEFAULT_INSTNACE_SECURE_PORT,
        False,
        eureka_client._DEFAULT_DATA_CENTER_INFO,
        5,
        10,
        "",
        "",
        "",
        "",
        "",
        "",
        False,
        {},
        [],
        eureka_client.HA_STRATEGY_RANDOM,
        True,
    )
