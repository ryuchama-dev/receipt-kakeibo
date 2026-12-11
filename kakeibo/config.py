"""設定の読み込み。.env（なければ環境変数）から読む。"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    discord_bot_token: str
    discord_channel_id: int
    discord_owner_id: int
    reader_model: str
    classifier_model: str
    db_path: Path
    image_dir: Path
    log_dir: Path
    log_level: str


def _int(name: str) -> int:
    value = os.environ.get(name, "").strip()
    if not value.isdigit():
        raise RuntimeError(f"{name} が .env に入ってへん（数字の ID を入れてな）")
    return int(value)


def load_settings() -> Settings:
    load_dotenv()
    token = os.environ.get("DISCORD_BOT_TOKEN", "").strip()
    if not token or token == "your-discord-bot-token":
        raise RuntimeError("DISCORD_BOT_TOKEN が .env に入ってへん")
    return Settings(
        discord_bot_token=token,
        discord_channel_id=_int("DISCORD_CHANNEL_ID"),
        discord_owner_id=_int("DISCORD_OWNER_ID"),
        reader_model=os.environ.get("READER_MODEL", "claude-sonnet-5-5"),
        classifier_model=os.environ.get("CLASSIFIER_MODEL", "claude-haiku-5-5"),
        db_path=Path(os.environ.get("DB_PATH", "data/kakeibo.db")),
        image_dir=Path(os.environ.get("IMAGE_DIR", "data/images")),
        log_dir=Path(os.environ.get("LOG_DIR", "logs")),
        log_level=os.environ.get("LOG_LEVEL", "INFO"),
    )
