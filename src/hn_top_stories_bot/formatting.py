"""Turn a Hacker News item into a Telegram HTML message.

The layout mirrors the original @best_hacker_news posts: bold title, a hot/cold
marker, the score, how long the story took to get there, and Read/Comments buttons.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser

HN_ITEM_URL = "https://news.ycombinator.com/item?id={}"
MAX_MESSAGE_LENGTH = 4096
HOT_SECONDS = 4 * 3600
COLD_SECONDS = 2 * 24 * 3600

# A "/" that starts a word would turn "/start" into a tappable bot command.
# Slashes inside URLs and paths (preceded by a word char, "/", ":" or ".") are left alone.
_COMMAND_SLASH = re.compile(r"(?<![\w/:.])/(?=\w)")

_UNITS = (("second", 60), ("minute", 60), ("hour", 24), ("day", 7), ("week", 365 / 7 / 12), ("month", 12))


@dataclass(frozen=True)
class Post:
    story_id: int
    title: str
    score: int
    text: str
    buttons: list[dict[str, str]] = field(default_factory=list)


def age_phrase(seconds: float) -> str:
    """How long the story took to reach its score, worded like the original channel ("in 3 hours")."""
    count = abs(int(seconds))
    name = "year"
    for unit, divisor in _UNITS:
        if count < divisor:
            name = unit
            break
        count /= divisor
    count = int(count)
    if name == "second" and count < 10:
        return "a while"
    return f"in {count} {name}{'' if count == 1 else 's'}"


def _title(raw: str) -> str:
    text = html.unescape(raw)
    text = _COMMAND_SLASH.sub("/​", text)
    return html.escape(text, quote=False)


class _TelegramHtml(HTMLParser):
    """Rebuild HN's HTML using only the tags Telegram accepts; everything else becomes text."""

    KEEP = {"b", "strong", "i", "em", "u", "s", "code", "pre"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rich: list[str] = []
        self.plain: list[str] = []
        self._open_links = 0

    def handle_starttag(self, tag, attrs):
        if tag == "p":
            self.rich.append("\n")
            self.plain.append("\n")
        elif tag in self.KEEP:
            self.rich.append(f"<{tag}>")
        elif tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.rich.append(f'<a href="{html.escape(href, quote=True)}">')
                self._open_links += 1

    def handle_endtag(self, tag):
        if tag in self.KEEP:
            self.rich.append(f"</{tag}>")
        elif tag == "a" and self._open_links:
            self.rich.append("</a>")
            self._open_links -= 1

    def handle_data(self, data):
        self.rich.append(html.escape(data, quote=False))
        self.plain.append(data)


def _body(raw: str) -> tuple[str, str]:
    parser = _TelegramHtml()
    parser.feed(raw)
    parser.close()
    return "".join(parser.rich), "".join(parser.plain)


def format_post(story: dict, now: float) -> Post:
    story_id = int(story["id"])
    hn_url = HN_ITEM_URL.format(story_id)
    url = story.get("url")
    score = int(story["score"])
    elapsed = now - float(story.get("time") or now)

    status = "🔥 " if elapsed <= HOT_SECONDS else "❄️ " if elapsed >= COLD_SECONDS else ""
    header = f"<b>{_title(story.get('title') or '')}</b> ({status}Score: {score}+ {age_phrase(elapsed)})\n\n"
    header += f"<b>Link:</b> {html.escape(url or hn_url, quote=False)}\n"
    if url:
        header += f"<b>Comments:</b> {hn_url}\n"

    text = header
    if story.get("text"):
        rich, plain = _body(story["text"])
        text = f"{header}\n{rich}\n"
        if len(text) > MAX_MESSAGE_LENGTH:
            # Cutting HTML could leave a tag open, so a long body falls back to escaped plain text.
            room = MAX_MESSAGE_LENGTH - len(header) - 2
            text = f"{header}\n{html.escape(plain, quote=False)}"
            text = text[: len(header) + 1 + max(room, 0)].rstrip() + "…"
            # Never end inside an HTML entity such as "&amp;".
            text = re.sub(r"&[a-z]*…$", "…", text)

    buttons = []
    if url:
        buttons.append({"text": "Read", "url": url})
    buttons.append({"text": f"{story.get('descendants') or 0}+ Comments", "url": hn_url})

    return Post(story_id=story_id, title=story.get("title") or "", score=score, text=text, buttons=buttons)
