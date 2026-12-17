"""One polling pass: retry an uncertain send, or post the best-ranked new story over the threshold."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable

from .formatting import format_post
from .store import Store
from .telegram import TelegramRejected, TelegramUncertain

log = logging.getLogger(__name__)

MAX_RATE_LIMIT_RETRIES = 2
MAX_RATE_LIMIT_WAIT = 60


def is_eligible(story: dict | None, threshold: int) -> bool:
    if not story or story.get("type") != "story" or story.get("dead") or story.get("deleted"):
        return False
    score = story.get("score")
    return isinstance(score, int) and score >= threshold and bool(story.get("title"))


class Bot:
    def __init__(
        self,
        hn,
        telegram,
        store: Store,
        chat_id: str,
        score_threshold: int,
        max_posts_per_run: int,
        disable_notification: bool,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.hn = hn
        self.telegram = telegram
        self.store = store
        self.chat_id = chat_id
        self.score_threshold = score_threshold
        self.max_posts_per_run = max_posts_per_run
        self.disable_notification = disable_notification
        self.clock = clock
        self.sleep = sleep

    def run_once(self) -> int:
        """Returns how many stories were posted in this pass."""
        if self._retry_uncertain():
            # A retry spends this pass, so at most one ambiguous story is in flight at a time.
            return 0

        top_ids = self.hn.top_story_ids()
        known = self.store.known_ids()
        candidates = [story_id for story_id in top_ids if story_id not in known]
        items = self.hn.items(candidates)
        log.info("checked %d top stories, %d new to inspect", len(top_ids), len(candidates))

        posted = 0
        for story_id in candidates:  # HN rank order
            if posted >= self.max_posts_per_run:
                break
            story = items.get(story_id)
            if not is_eligible(story, self.score_threshold):
                continue
            if not self._deliver(story, retry=False):
                break  # a failure is often channel-wide (bot not admin, rate limit): stop this pass
            posted += 1
        return posted

    def _retry_uncertain(self) -> bool:
        story_id = self.store.next_uncertain()
        if story_id is None:
            return False
        story = self.hn.item(story_id)
        if not is_eligible(story, 1):
            log.warning("uncertain story %s is gone from HN, abandoning it", story_id)
            self.store.mark_abandoned(story_id)
            return True
        log.info("retrying uncertain send of story %s", story_id)
        self._deliver(story, retry=True)
        return True

    def _deliver(self, story: dict, retry: bool) -> bool:
        post = format_post(story, now=self.clock())
        self.store.mark_sending(post.story_id, post.title, post.score)
        try:
            message_id = self._send(post)
        except TelegramRejected as error:
            if retry:
                log.error(
                    "retry of story %s rejected (%s); abandoning to avoid a duplicate", post.story_id, error
                )
                self.store.mark_abandoned(post.story_id)
            else:
                log.error("Telegram rejected story %s: %s", post.story_id, error)
                self.store.forget(post.story_id)
            return False
        except TelegramUncertain as error:
            if retry:
                log.error("retry of story %s still uncertain (%s); abandoning it", post.story_id, error)
                self.store.mark_abandoned(post.story_id)
            else:
                log.warning("send of story %s is uncertain (%s); will retry once", post.story_id, error)
                self.store.mark_uncertain(post.story_id)
            return False

        self.store.mark_sent(post.story_id, message_id)
        log.info("posted story %s (score %s): %s", post.story_id, post.score, post.title)
        return True

    def _send(self, post) -> int:
        for attempt in range(MAX_RATE_LIMIT_RETRIES + 1):
            try:
                return self.telegram.send_message(
                    self.chat_id, post.text, post.buttons, self.disable_notification
                )
            except TelegramRejected as error:
                if error.error_code != 429 or attempt == MAX_RATE_LIMIT_RETRIES:
                    raise
                wait = min(int(error.retry_after or 5), MAX_RATE_LIMIT_WAIT)
                log.warning("rate limited by Telegram, waiting %ss", wait)
                self.sleep(wait)
        raise AssertionError("unreachable")
