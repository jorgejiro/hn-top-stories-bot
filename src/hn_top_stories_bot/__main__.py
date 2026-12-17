"""Entry point: poll Hacker News forever (or once with RUN_ONCE=true)."""

from __future__ import annotations

import logging
import signal
import sys
import threading
from pathlib import Path

from .bot import Bot
from .config import ConfigError, load_config
from .hn import HnClient
from .store import Store
from .telegram import DryRunTelegram, TelegramClient

log = logging.getLogger("hn_top_stories_bot")


def main() -> int:
    try:
        config = load_config()
    except ConfigError as error:
        print(f"configuration error: {error}", file=sys.stderr)
        return 2

    logging.basicConfig(
        level=config.log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    # A dry run never touches the real database, so it cannot mark stories as posted.
    store = Store(":memory:" if config.dry_run else config.database_path)
    recovered = store.recover_interrupted()
    if recovered:
        log.warning("%d send(s) were interrupted by a restart; each will be retried once", recovered)

    telegram = DryRunTelegram() if config.dry_run else TelegramClient(config.telegram_bot_token)
    bot = Bot(
        hn=HnClient(),
        telegram=telegram,
        store=store,
        chat_id=config.telegram_chat_id,
        score_threshold=config.score_threshold,
        max_posts_per_run=config.max_posts_per_run,
        disable_notification=config.disable_notification,
    )

    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())

    log.info(
        "starting: threshold=%s interval=%ss chat=%s dry_run=%s",
        config.score_threshold,
        config.poll_interval_seconds,
        config.telegram_chat_id,
        config.dry_run,
    )
    exit_code = 0
    while not stop.is_set():
        try:
            bot.run_once()
            if not config.dry_run:
                Path(config.heartbeat_path).touch()
        except Exception:  # noqa: BLE001 - keep polling; the next pass may succeed
            log.exception("polling pass failed")
            exit_code = 1
        if config.run_once:
            break
        stop.wait(config.poll_interval_seconds)

    store.close()
    log.info("stopped")
    return exit_code if config.run_once else 0


if __name__ == "__main__":
    sys.exit(main())
