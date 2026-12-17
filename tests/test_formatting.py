from hn_top_stories_bot.formatting import MAX_MESSAGE_LENGTH, age_phrase, format_post

NOW = 1_800_000_000.0
HOUR = 3600


def story(**overrides):
    base = {
        "id": 42,
        "type": "story",
        "title": "Rust & <Go> in production",
        "url": "https://example.com/post?a=1&b=2",
        "score": 512,
        "descendants": 34,
        "time": int(NOW - 2 * HOUR),
    }
    base.update(overrides)
    return base


def test_external_story_message_and_buttons():
    post = format_post(story(), now=NOW)

    assert post.story_id == 42
    assert post.text == (
        "<b>Rust &amp; &lt;Go&gt; in production</b> (🔥 Score: 512+ in 2 hours)\n\n"
        "<b>Link:</b> https://example.com/post?a=1&amp;b=2\n"
        "<b>Comments:</b> https://news.ycombinator.com/item?id=42\n"
    )
    assert post.buttons == [
        {"text": "Read", "url": "https://example.com/post?a=1&b=2"},
        {"text": "34+ Comments", "url": "https://news.ycombinator.com/item?id=42"},
    ]


def test_self_post_links_to_discussion_and_keeps_safe_markup():
    post = format_post(
        story(
            title="Ask HN: Anyone else?",
            url=None,
            descendants=None,
            text='First<p>Second <i>it</i> <a href="https://a.com/?x=1&amp;y=2" rel="nofollow">a.com</a>'
            "<p><pre><code>x &lt; y</code></pre><script>bad()</script>",
        ),
        now=NOW,
    )

    hn = "https://news.ycombinator.com/item?id=42"
    assert post.text == (
        "<b>Ask HN: Anyone else?</b> (🔥 Score: 512+ in 2 hours)\n\n"
        f"<b>Link:</b> {hn}\n"
        "\nFirst\nSecond <i>it</i> <a href=\"https://a.com/?x=1&amp;y=2\">a.com</a>"
        "\n<pre><code>x &lt; y</code></pre>bad()\n"
    )
    assert post.buttons == [{"text": "0+ Comments", "url": hn}]


def test_status_emoji_boundaries():
    assert "(🔥 Score" in format_post(story(time=int(NOW - 4 * HOUR)), now=NOW).text
    assert "(Score" in format_post(story(time=int(NOW - 5 * HOUR)), now=NOW).text
    assert "(❄️ Score" in format_post(story(time=int(NOW - 48 * HOUR)), now=NOW).text


def test_slash_words_in_title_cannot_become_bot_commands():
    post = format_post(story(title="Show HN: /start and https://x.com/a/b"), now=NOW)

    assert "Show HN: /​start and https://x.com/a/b" in post.text


def test_age_phrase_keeps_the_legacy_wording():
    assert age_phrase(5) == "a while"
    assert age_phrase(60) == "in 1 minute"
    assert age_phrase(2 * HOUR + 59) == "in 2 hours"
    assert age_phrase(3 * 24 * HOUR) == "in 3 days"


def test_long_text_is_cut_to_the_telegram_limit():
    post = format_post(story(url=None, text="<p>" + "word " * 2000), now=NOW)

    assert len(post.text) <= MAX_MESSAGE_LENGTH
    assert post.text.endswith("…")
