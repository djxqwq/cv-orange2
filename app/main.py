"""FastAPI 应用入口。

创建 FastAPI 实例，配置 CORS、Eureka 生命周期、注册路由。
"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.core import eureka
from app.core.config import BASE_DIR, settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    生命周期：启动时注册 Eureka（用于发现 M-FILE），关闭时注销。
    对齐 cv-jasmine-inference/main.py
    """
    import logging

    log = logging.getLogger(__name__)
    eureka_client = None
    try:
        if settings.apollo_url or settings.eureka_server_url:
            try:
                eureka_client = await eureka.init_eureka()
                log.info("Eureka 初始化成功，可调用 M-FILE")
            except Exception:
                log.exception(
                    "Eureka 初始化失败，沙皮将使用本地 /orange_img/ 存图；"
                    "请检查 APOLLO_URL / EUREKA_SERVER_URL 与网络"
                )
        else:
            log.warning(
                "未配置 APOLLO_URL / EUREKA_SERVER_URL，跳过 Eureka；"
                "沙皮使用本地 /orange_img/ 存图"
            )
        yield
    finally:
        if eureka_client:
            try:
                await eureka_client.stop()
            except Exception:
                log.exception("Eureka 停止失败")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router, prefix=settings.api_v1_prefix)

    # 本地标注图访问（文件中心不可用时的兜底）
    upload_dir = Path(settings.orange_upload_path)
    if not upload_dir.is_absolute():
        upload_dir = BASE_DIR / upload_dir
    upload_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/orange_img", StaticFiles(directory=str(upload_dir)), name="orange_img")

    return app


app = create_app()
