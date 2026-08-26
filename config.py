"""全局配置：从环境变量 / .env 读取。密钥只放 .env（不入库）。"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # 1) 文件名用 app.env 而非 .env
    # 2) 全部变量加 VCI_ 前缀
    # 两道防线都是为了同一个问题：CLI shell 宿主会预加载 .env 并注入为
    # 环境变量（且不随文件更新刷新），而 pydantic-settings 中 OS 环境变量
    # 优先级高于 env_file —— 旧值会永久遮蔽新值。加前缀后注入变量无法
    # 匹配字段，彻底免疫。
    model_config = SettingsConfigDict(
        env_file="app.env",
        env_file_encoding="utf-8",
        env_prefix="VCI_",
        extra="ignore",
    )

    # 数据源：自部署 Douyin_TikTok_Download_API
    douyin_api_base: str = "http://localhost:8080/api"

    # 智谱 GLM
    zhipu_api_key: str = ""
    zhipu_base_url: str = "https://open.bigmodel.cn/api/paas/v4"
    glm_vision_model: str = "glm-4.6v-flash"
    glm_text_model: str = "glm-4.5-flash"

    # 岚风网关（OpenAI 兼容聚合，可选；填 key 即启用，
    # 视觉/文本模型将优先走此通道）
    lanfeng_api_key: str = ""
    lanfeng_base_url: str = "https://lanfengai.cn/v1"
    lanfeng_vision_model: str = "ox-alpha"
    lanfeng_text_model: str = ""

    # 腾讯 CloudBase hy3（可选；填 key 即启用，文本任务优先走此通道。
    # 实测该网关 hy3 仅纯文本——视觉输入 400/无视觉模型，勿用于 vision）
    tencent_api_key: str = ""
    tencent_base_url: str = (
        "https://csgo2chat-d7ge5534z30e53a79.api.tcloudbasegateway.com/v1/ai/cloudbase"
    )
    tencent_text_model: str = "hy3"

    # 抽帧（glm-4.6v-flash 无 5 张图限制，16 帧覆盖更细）
    frame_interval: float = 2.0
    max_frames: int = 16

    # ASR（funasr 默认 / whisper 备选）与密集 OCR（RapidOCR）
    asr_engine: str = "funasr"
    asr_model: str = "iic/SenseVoiceSmall"
    ocr_fps: float = 2.0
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
