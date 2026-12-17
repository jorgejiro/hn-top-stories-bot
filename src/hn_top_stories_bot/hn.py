"""Hacker News Firebase API client."""

from __future__ import annotations

import json
import logging
import urllib.request
from concurrent.futures import ThreadPoolExecutor

log = logging.getLogger(__name__)

BASE_URL = "https://hacker-news.firebaseio.com/v0/{path}.json"
USER_AGENT = "hn-top-stories-bot/0.1 (+https://github.com/jorgejiro/hn-top-stories-bot)"


class HnClient:
    def __init__(self, timeout: float = 10.0, workers: int = 16) -> None:
        self._timeout = timeout
        self._workers = workers

    def _get(self, path: str):
        request = urllib.request.Request(BASE_URL.format(path=path), headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=self._timeout) as response:
            return json.load(response)

    def top_story_ids(self) -> list[int]:
        ids = self._get("topstories")
        if not isinstance(ids, list):
            raise ValueError("topstories did not return a list")
        return [int(i) for i in ids]

    def item(self, story_id: int) -> dict | None:
        """Returns None when HN has no such item; raises on network errors."""
        value = self._get(f"item/{story_id}")
        return value if isinstance(value, dict) else None

    def items(self, ids: list[int]) -> dict[int, dict]:
        """Fetch many items concurrently. Items that fail to load are logged and left out."""

        def fetch(story_id: int):
            try:
                return story_id, self.item(story_id)
            except Exception as error:  # noqa: BLE001 - one bad item must not sink the run
                log.warning("could not fetch item %s: %s", story_id, error)
                return story_id, None

        with ThreadPoolExecutor(max_workers=self._workers) as pool:
            return {sid: value for sid, value in pool.map(fetch, ids) if value is not None}
