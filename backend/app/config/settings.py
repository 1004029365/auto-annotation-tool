"""后端设置。相对配置路径以项目根目录为基准。"""

from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="AAT_", env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8"
    )

    environment: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    cors_origins: tuple[str, ...] = ("http://127.0.0.1:5173", "http://localhost:5173")
    algorithm_config: Path = Path("config/algorithm.yaml")

    @property
    def algorithm_path(self) -> Path:
        return PROJECT_ROOT / self.algorithm_config
