# Hacker News Top Stories → Telegram

**📣 Telegram channel: [@hacker_news_top_stories](https://t.me/hacker_news_top_stories)**

Every [Hacker News](https://news.ycombinator.com) story that reaches **500 points**,
posted to a Telegram channel as it happens. You get only the stories the community
voted to the very top, roughly a handful a day, without having to check the front page.

Each post looks like this:

```
Goodbye Electron: Native desktop and web on Rune (🔥 Score: 667+ in 5 hours)

Link: https://opencode.ai/changelog/v2.6.0
Comments: https://news.ycombinator.com/item?id=50936753

[ Read ]  [ 359+ Comments ]
```

- 🔥 the story reached 500 points within 4 hours of being posted.
- ❄️ it took 2 days or more.
- "Ask HN" and other text posts include their text, and their link points to the discussion.

The channel continues the format of `@best_hacker_news`, which stopped posting on
8 December 2026. This repository is the bot behind the new channel. It is free to copy,
fork and run for yourself: see [Run your own](#run-your-own).

## How it works

Every 10 minutes the bot reads the
[top 500 stories](https://github.com/HackerNews/API#new-top-and-best-stories) from the
official Hacker News API. It then posts the highest-ranked story at or above the threshold
that it has not posted yet.

- **Python 3.12, standard library only.** No runtime dependencies to install or update.
- **One post per pass** by default, so a backlog drains gradually instead of flooding the
  channel.
- **No duplicates.** Each story is recorded in SQLite before it is sent and confirmed after.
  - If Telegram rejects the message, the story is tried again on a later pass.
  - If the outcome is unknown (timeout, dropped connection, restart mid-send), the bot
    retries **once**, then gives up rather than risk posting twice.
- **Rate limits.** It honours Telegram's `retry_after` on HTTP 429.
- **Safe titles.** It escapes titles for Telegram HTML and keeps a `/word` in a title from
  turning into a bot command.
- **Health check.** The Docker container is healthy while a pass has succeeded within the
  last three polling intervals.

## Run your own

Want a different threshold, or a channel of your own? You need Docker and two minutes in
Telegram.

1. **Create a bot.** Talk to [@BotFather](https://t.me/BotFather), send `/newbot`, and keep
   the token it gives you.
2. **Create a channel.** It can be public or private. Under *Administrators*, add your bot
   with the **Post messages** permission.
3. **Configure and start it:**

   ```bash
   git clone https://github.com/jorgejiro/hn-top-stories-bot.git
   cd hn-top-stories-bot
   cat > .env <<'EOF'
   TELEGRAM_BOT_TOKEN=123456:your-token
   TELEGRAM_CHAT_ID=@your_channel
   EOF
   docker compose up -d --build
   docker logs -f hn-top-stories-bot
   ```

   `.env` is git-ignored. For a private channel, use its numeric id (`-100…`) as
   `TELEGRAM_CHAT_ID`.

The database goes to `./data` (set `DATA_DIR` in `.env` to put it elsewhere). Keep it:
it is what prevents duplicates. On the first start the bot catches up with whatever is
already above the threshold, one story per pass.

To preview the messages before setting up Telegram, run a single pass in dry-run mode.
It logs what it would post and sends nothing (an empty `.env` is enough):

```bash
touch .env
docker compose run --rm -e DRY_RUN=1 -e RUN_ONCE=1 -e MAX_POSTS_PER_RUN=3 hn-top-stories-bot
```

### Configuration

| Variable | Default | Description |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | — | Required. Token from [@BotFather](https://t.me/BotFather). |
| `TELEGRAM_CHAT_ID` | — | Required. `@channel_username` or numeric id. The bot must be an admin allowed to post. |
| `SCORE_THRESHOLD` | `500` | Minimum score to post a story. |
| `POLL_INTERVAL_SECONDS` | `600` | Time between passes (minimum 30). |
| `MAX_POSTS_PER_RUN` | `1` | Maximum stories posted per pass. |
| `DISABLE_NOTIFICATION` | `false` | Post silently. |
| `DATABASE_PATH` | `/data/bot.db` | SQLite record of posted stories. |
| `HEARTBEAT_PATH` | `/data/heartbeat` | Touched after each successful pass. |
| `DRY_RUN` | `false` | Log messages instead of sending them; uses an in-memory database. |
| `RUN_ONCE` | `false` | Run a single pass and exit. |
| `LOG_LEVEL` | `INFO` | Python logging level. |

## Development

```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/pytest
.venv/bin/ruff check src tests scripts
DRY_RUN=1 RUN_ONCE=1 .venv/bin/hn-top-stories-bot   # real HN data, nothing sent
```

| Module | Responsibility |
|---|---|
| [`bot.py`](src/hn_top_stories_bot/bot.py) | One polling pass: eligibility, retries, delivery states |
| [`formatting.py`](src/hn_top_stories_bot/formatting.py) | Story → Telegram HTML message and buttons |
| [`store.py`](src/hn_top_stories_bot/store.py) | SQLite record of deliveries |
| [`hn.py`](src/hn_top_stories_bot/hn.py) / [`telegram.py`](src/hn_top_stories_bot/telegram.py) | HTTP clients |

Issues and pull requests are welcome.

## Deployment of the official channel

[`deploy.sh`](deploy.sh) is how the maintainer deploys @hacker_news_top_stories to a
VPS, so it is specific to that server.

- It reads the token from Bitwarden Secrets Manager.
- It checks that the bot can post to the channel.
- It syncs the code over SSH and runs `docker compose up -d --build` there.

To run your own copy, use [Run your own](#run-your-own) instead.

## Credits

The message format comes from [phil-r/hackernewsbot](https://github.com/phil-r/hackernewsbot),
which powers [@hacker_news_feed](https://t.me/hacker_news_feed) at a 150-point threshold.
So does the idea of retrying an uncertain send only once. Its 500-point fork
[ylogx/best-hackernews-bot](https://github.com/ylogx/best-hackernews-bot) ran the original
`@best_hacker_news`. This project is an independent rewrite.

Not affiliated with Hacker News or Y Combinator.

## License

Public domain, under [The Unlicense](LICENSE). Copy, modify, sell or redistribute it, with
or without credit, for any purpose.
