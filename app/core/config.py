"""全局配置模块。

使用 pydantic-settings 从环境配置文件中读取。
通过环境变量 APP_ENV 选择环境：local（默认）、test、prod。
对应的配置文件：.env.local.yaml / .env.test.yaml / .env.prod.yaml
"""

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# 项目根目录
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# 根据 APP_ENV 环境变量选择配置文件
APP_ENV = os.getenv("APP_ENV", "local")
ENV_FILE = BASE_DIR / f".env.{APP_ENV}.yaml"


class Settings(BaseSettings):
    """
    全局配置类。
    """

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # 当前环境
    app_env: str = APP_ENV

    # 应用基本信息（Eureka 注册名）
    app_name: str = "cv-orange"
    app_version: str = "0.1.0"
    debug: bool = False

    # Apollo（读取 Eureka 地址等）
    apollo_url: str = ""
    # Eureka 直连地址（Apollo 取不到时兜底，例如 http://eureka-host:8761/eureka/）
    eureka_server_url: str = ""

    # API 路由前缀
    api_v1_prefix: str = "/api/v1"

    # CORS 配置
    cors_origins: list[str] = Field(default_factory=lambda: ["*"])

    # 服务器配置
    host: str
    port: int

    # 模型路径（树冠）
    yolo_model_path: str = ""
    sam_checkpoint_path: str = ""

    # 模型路径（沙皮：分割 + OBB）
    orange_seg_model_path: str = ""
    orange_obb_model_path: str = ""
    # 检测结果图保存在项目本地；原始输入图仅使用系统临时文件
    orange_upload_path: str = str(BASE_DIR / "orange_img" / "upload")

    # M-FILE 上传参数（对齐原 jasmine upload_img_to_file_center）
    file_config_code: str = "cv-jasmine-inference"
    file_path: str = "cv-jasmine-inference"

    # 检测参数（树冠）
    default_conf: float
    default_iou: float
    max_image_side: int | None = None
    request_timeout: int = 120

    # 检测参数（沙皮，对齐原 jasmine orange 分支）
    peel_seg_conf: float = 0.1
    peel_obb_conf: float = 0.45
    peel_obb_iou: float = 0.3
    peel_target_class_id: int = 49


@lru_cache
def get_settings() -> Settings:
    """
    获取配置实例（单例模式）。
    使用 lru_cache 缓存，避免重复创建。
    """
    return Settings()


settings = get_settings()
