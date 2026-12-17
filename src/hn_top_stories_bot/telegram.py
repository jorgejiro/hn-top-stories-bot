"""Minimal Telegram Bot API client (sendMessage only)."""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

log = logging.getLogger(__name__)

API_URL = "https://api.telegram.org/bot{token}/{method}"


class TelegramRejected(Exception):
    """Telegram answered and said no: the message was definitely not posted."""

    def __init__(self, error_code: int, description: str, retry_after: int | None = None) -> None:
        super().__init__(f"{error_code}: {description}")
        self.error_code = error_code
        self.description = description
        self.retry_after = retry_after


class TelegramUncertain(Exception):
    """No usable answer (timeout, dropped connection...): the message may or may not be posted."""


class TelegramClient:
    def __init__(self, token: str, timeout: float = 20.0) -> None:
        self._token = token
        self._timeout = timeout

    def send_message(self, chat_id: str, text: str, buttons: list[dict], disable_notification: bool) -> int:
        payload = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_notification": disable_notification,
            "reply_markup": {"inline_keyboard": [buttons]},
        }
        body = self._call("sendMessage", payload)
        return int(body["result"]["message_id"])

    def _call(self, method: str, payload: dict) -> dict:
        request = urllib.request.Request(
            API_URL.format(token=self._token, method=method),
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as error:
            raw = error.read()
        except (OSError, ValueError) as error:
            # Never include the request URL in messages: it contains the bot token.
            raise TelegramUncertain(type(error).__name__) from None

        try:
            body = json.loads(raw)
        except ValueError:
            raise TelegramUncertain("response is not JSON") from None
        if not isinstance(body, dict) or "ok" not in body:
            raise TelegramUncertain("unexpected response shape")
        if not body["ok"]:
            raise TelegramRejected(
                int(body.get("error_code") or 0),
                str(body.get("description") or ""),
                (body.get("parameters") or {}).get("retry_after"),
            )
        return body


class DryRunTelegram:
    """Logs what would be posted instead of calling Telegram."""

    def __init__(self) -> None:
        self._next_id = 0

    def send_message(self, chat_id: str, text: str, buttons: list[dict], disable_notification: bool) -> int:
        self._next_id += 1
        log.info("DRY RUN to %s:\n%s\nbuttons=%s", chat_id, text, buttons)
        return self._next_id
