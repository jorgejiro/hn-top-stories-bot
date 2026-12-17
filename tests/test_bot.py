import pytest

from hn_top_stories_bot.bot import Bot
from hn_top_stories_bot.store import Store
from hn_top_stories_bot.telegram import TelegramRejected, TelegramUncertain

NOW = 1_800_000_000.0


def item(story_id, score=600, **overrides):
    base = {
        "id": story_id,
        "type": "story",
        "title": f"Story {story_id}",
        "url": f"https://example.com/{story_id}",
        "score": score,
        "descendants": 1,
        "time": int(NOW - 3600),
    }
    base.update(overrides)
    return base


class FakeHn:
    def __init__(self, items, top=None):
        self.items_by_id = {i["id"]: i for i in items if i}
        self.top = top if top is not None else [i["id"] for i in items if i]
        self.fail_top = False

    def top_story_ids(self):
        if self.fail_top:
            raise OSError("HN down")
        return list(self.top)

    def item(self, story_id):
        return self.items_by_id.get(story_id)

    def items(self, ids):
        return {i: self.items_by_id[i] for i in ids if i in self.items_by_id}


class FakeTelegram:
    def __init__(self):
        self.sent = []
        self.outcomes = []  # exceptions to raise, consumed one per call

    def send_message(self, chat_id, text, buttons, disable_notification):
        if self.outcomes:
            outcome = self.outcomes.pop(0)
            if outcome is not None:
                raise outcome
        self.sent.append((chat_id, text, buttons, disable_notification))
        return 1000 + len(self.sent)


@pytest.fixture
def store(tmp_path):
    s = Store(str(tmp_path / "bot.db"))
    yield s
    s.close()


def make_bot(hn, telegram, store, **kw):
    sleeps = []
    bot = Bot(
        hn=hn,
        telegram=telegram,
        store=store,
        chat_id="@test_channel",
        score_threshold=kw.get("score_threshold", 500),
        max_posts_per_run=kw.get("max_posts_per_run", 1),
        disable_notification=False,
        clock=lambda: NOW,
        sleep=sleeps.append,
    )
    bot.sleeps = sleeps
    return bot


def sent_ids(telegram):
    return [text.split("Story ")[1].split("<")[0] for _, text, _, _ in telegram.sent]


def test_posts_the_highest_ranked_eligible_story_once(store):
    hn = FakeHn(
        [
            item(1, score=499),
            item(2, type="comment"),
            item(3, dead=True),
            item(4, deleted=True),
            item(5, score=None),
            item(6),
            item(7),
        ],
        top=[1, 2, 3, 4, 5, 6, 99, 7],
    )
    tg = FakeTelegram()
    bot = make_bot(hn, tg, store)

    bot.run_once()
    assert sent_ids(tg) == ["6"]
    assert tg.sent[0][0] == "@test_channel"
    assert store.status(6) == "sent"

    bot.run_once()
    bot.run_once()
    assert sent_ids(tg) == ["6", "7"]


def test_max_posts_per_run(store):
    tg = FakeTelegram()
    make_bot(FakeHn([item(1), item(2), item(3)]), tg, store, max_posts_per_run=2).run_once()
    assert sent_ids(tg) == ["1", "2"]


def test_rejected_send_is_forgotten_and_retried_later(store):
    tg = FakeTelegram()
    tg.outcomes = [TelegramRejected(400, "Bad Request")]
    bot = make_bot(FakeHn([item(1)]), tg, store)

    bot.run_once()
    assert tg.sent == [] and store.status(1) is None

    bot.run_once()
    assert sent_ids(tg) == ["1"]


def test_rate_limit_waits_and_retries(store):
    tg = FakeTelegram()
    tg.outcomes = [TelegramRejected(429, "Too Many Requests", retry_after=7)]
    bot = make_bot(FakeHn([item(1)]), tg, store)

    bot.run_once()
    assert bot.sleeps == [7]
    assert sent_ids(tg) == ["1"]


def test_uncertain_send_is_retried_once_on_next_run(store):
    tg = FakeTelegram()
    tg.outcomes = [TelegramUncertain("timeout")]
    bot = make_bot(FakeHn([item(1), item(2)]), tg, store)

    bot.run_once()
    assert store.status(1) == "uncertain"

    bot.run_once()  # spends the run on the retry, not on story 2
    assert sent_ids(tg) == ["1"]
    assert store.status(1) == "sent"


def test_failed_retry_of_uncertain_send_is_abandoned(store):
    tg = FakeTelegram()
    tg.outcomes = [TelegramUncertain("timeout"), TelegramRejected(500, "Internal")]
    bot = make_bot(FakeHn([item(1)]), tg, store)

    bot.run_once()
    bot.run_once()
    assert store.status(1) == "abandoned"

    bot.run_once()
    bot.run_once()
    assert tg.sent == []


def test_interrupted_send_is_treated_as_uncertain(tmp_path):
    path = str(tmp_path / "bot.db")
    first = Store(path)
    first.mark_sending(1, "Story 1", 600)
    first.close()

    store = Store(path)
    store.recover_interrupted()
    assert store.status(1) == "uncertain"
    store.close()


def test_hn_failure_raises_and_records_nothing(store):
    hn = FakeHn([item(1)])
    hn.fail_top = True
    tg = FakeTelegram()

    with pytest.raises(OSError):
        make_bot(hn, tg, store).run_once()
    assert tg.sent == [] and store.status(1) is None
