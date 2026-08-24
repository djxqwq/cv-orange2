"""v1 路由聚合。

将所有 v1 版本的端点路由注册到统一的 APIRouter 中。
"""

from fastapi import APIRouter

from app.api.v1.endpoints import detection, health, peel

# v1 版本路由聚合器
api_router = APIRouter()

# 注册健康检查路由
api_router.include_router(health.router)

# 注册树冠检测路由
api_router.include_router(detection.router)

# 注册沙皮检测路由
api_router.include_router(peel.router)
