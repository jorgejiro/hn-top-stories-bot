"""Configuration read from environment variables."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

TRUE_VALUES = {"1", "true", "yes", "on"}


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Config:
    telegram_bot_token: str
    telegram_chat_id: str
    score_threshold: int = 500
    poll_interval_seconds: int = 600
    max_posts_per_run: int = 1
    database_path: str = "/data/bot.db"
    heartbeat_path: str = "/data/heartbeat"
    disable_notification: bool = False
    dry_run: bool = False
    run_once: bool = False
    log_level: str = "INFO"


def _flag(env: Mapping[str, str], name: str) -> bool:
    return env.get(name, "").strip().lower() in TRUE_VALUES


def _int(env: Mapping[str, str], name: str, default: int, minimum: int) -> int:
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ConfigError(f"{name} must be an integer, got {raw!r}") from None
    if value < minimum:
        raise ConfigError(f"{name} must be >= {minimum}, got {value}")
    return value


def load_config(env: Mapping[str, str] | None = None) -> Config:
    env = os.environ if env is None else env
    dry_run = _flag(env, "DRY_RUN")
    token = env.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = env.get("TELEGRAM_CHAT_ID", "").strip()
    if not dry_run:
        for name, value in (("TELEGRAM_BOT_TOKEN", token), ("TELEGRAM_CHAT_ID", chat_id)):
            if not value:
                raise ConfigError(f"{name} is required (or set DRY_RUN=true)")

    return Config(
        telegram_bot_token=token,
        telegram_chat_id=chat_id or "@dry_run",
        score_threshold=_int(env, "SCORE_THRESHOLD", 500, 1),
        poll_interval_seconds=_int(env, "POLL_INTERVAL_SECONDS", 600, 30),
        max_posts_per_run=_int(env, "MAX_POSTS_PER_RUN", 1, 1),
        database_path=env.get("DATABASE_PATH", "").strip() or "/data/bot.db",
        heartbeat_path=env.get("HEARTBEAT_PATH", "").strip() or "/data/heartbeat",
        disable_notification=_flag(env, "DISABLE_NOTIFICATION"),
        dry_run=dry_run,
        run_once=_flag(env, "RUN_ONCE"),
        log_level=env.get("LOG_LEVEL", "").strip().upper() or "INFO",
    )
