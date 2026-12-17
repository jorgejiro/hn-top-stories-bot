import pytest

from hn_top_stories_bot.config import ConfigError, load_config


def test_defaults():
    config = load_config({"TELEGRAM_BOT_TOKEN": "123:abc", "TELEGRAM_CHAT_ID": "@chan"})

    assert config.score_threshold == 500
    assert config.poll_interval_seconds == 600
    assert config.max_posts_per_run == 1
    assert config.database_path == "/data/bot.db"
    assert config.disable_notification is False
    assert config.dry_run is False


@pytest.mark.parametrize("missing", ["TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"])
def test_required_values(missing):
    env = {"TELEGRAM_BOT_TOKEN": "123:abc", "TELEGRAM_CHAT_ID": "@chan"}
    del env[missing]
    with pytest.raises(ConfigError, match=missing):
        load_config(env)


def test_dry_run_needs_no_telegram_credentials():
    config = load_config({"DRY_RUN": "true", "SCORE_THRESHOLD": "300"})
    assert config.dry_run is True
    assert config.score_threshold == 300


def test_invalid_number_is_reported():
    with pytest.raises(ConfigError, match="SCORE_THRESHOLD"):
        load_config({"DRY_RUN": "1", "SCORE_THRESHOLD": "lots"})
