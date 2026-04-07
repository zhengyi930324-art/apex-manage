"""backend/config.py — 应用配置（pydantic-settings）"""
import secrets
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # 数据库连接地址
    database_url: str = "sqlite:///./apex.db"

    # 飞书应用凭证（DEV_MODE=true 时可以留空）
    feishu_app_id: str = ""
    feishu_app_secret: str = ""

    # Session 签名密钥
    session_secret: str = secrets.token_hex(32)

    # 应用对外基础 URL（用于 OAuth 回调地址）
    app_base_url: str = "http://localhost:8000"

    # 前端应用地址（登录成功后跳转到这里）
    frontend_base_url: str = "http://localhost:5173"

    # parquet 数据文件目录（相对 backend/ 或绝对路径）
    data_dir: str = "../"

    # parquet 批次归档目录（相对 backend/ 或绝对路径）
    sync_archive_dir: str = "./data_archive"

    # 开发模式：true 时跳过飞书鉴权，自动使用 DEV 账号登录
    dev_mode: bool = False

    # 自动同步：检测 DATA_DIR 下 parquet 变化并自动入库
    auto_sync_enabled: bool = True
    auto_sync_startup: bool = False
    auto_sync_hour: int = 5
    auto_sync_minute: int = 0
    auto_sync_retry_count: int = 2
    auto_sync_retry_delay_seconds: int = 60
    auto_sync_stale_seconds: int = 120

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    @property
    def feishu_redirect_uri(self) -> str:
        return f"{self.app_base_url.rstrip('/')}/auth/feishu/callback"


settings = Settings()
