"""全局配置：从环境变量 / .env 读取。密钥只放 .env（不入库）。"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # 数据源：自部署 Douyin_TikTok_Download_API
    douyin_api_base: str = "http://localhost:8080/api"

    # 智谱 GLM
    zhipu_api_key: str = ""
    zhipu_base_url: str = "https://open.bigmodel.cn/api/paas/v4"
    glm_vision_model: str = "glm-4.6v-flash"
    glm_text_model: str = "glm-4.6-flash"

    # 抽帧
    frame_interval: float = 2.0
    max_frames: int = 16
    # FFmpeg 可执行文件目录（Windows 本地开发用；服务器上 PATH 有则留空）
    ffmpeg_bin: str = ""

    # 存储
    data_dir: Path = Path("data")

    @property
    def jobs_dir(self) -> Path:
        return self.data_dir / "jobs"

    @property
    def videos_dir(self) -> Path:
        return self.data_dir / "videos"


@lru_cache
def get_settings() -> Settings:
    return Settings()
