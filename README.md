# hn-top-stories-bot

Telegram bot that posts every Hacker News story reaching **500 points** to a public
Telegram channel. It replaces the `@best_hacker_news` channel, which stopped posting on
8 December 2026.

Every 10 minutes it reads the [top 500 stories](https://github.com/HackerNews/API),
picks the highest-ranked one at or above the threshold that it has not posted yet, and
sends it to the channel:

```
Goodbye Electron: Native desktop and web on Rune (Score: 667+ in 5 hours)

Link: https://opencode.ai/changelog/v2.6.0
Comments: https://news.ycombinator.com/item?id=50936753

[ Read ]  [ 359+ Comments ]
```

🔥 marks stories that got there within 4 hours, ❄️ those that took 2 days or more.

## How it works

- **Python 3.12, standard library only.** No runtime dependencies.
- **One post per pass** by default, in HN rank order, so a backlog drains
  gradually instead of flooding the channel.
- **No duplicates.** A story is recorded in SQLite before it is sent and confirmed after.
  - If Telegram rejects the message, the record is dropped and the story is tried again
    on a later pass.
  - If the outcome is unknown (timeout, dropped connection, restart mid-send), the bot
    retries **once**, then gives up rather than risk posting twice.
- **Rate limits.** It honours Telegram's `retry_after` on HTTP 429.
- **Safe titles.** It escapes titles for Telegram HTML and keeps `/word` from turning
  into a bot command.
- **Health check.** The container is healthy while a pass has succeeded within the last
  three polling intervals.

## Configuration

| Variable | Default | |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | — | Required. From [@BotFather](https://t.me/BotFather). |
| `TELEGRAM_CHAT_ID` | — | Required. `@channel_username` or numeric id. The bot must be an admin allowed to post. |
| `SCORE_THRESHOLD` | `500` | Minimum score. |
| `POLL_INTERVAL_SECONDS` | `600` | Time between passes (minimum 30). |
| `MAX_POSTS_PER_RUN` | `1` | Stories posted per pass at most. |
| `DISABLE_NOTIFICATION` | `false` | Post silently. |
| `DATABASE_PATH` | `/data/bot.db` | SQLite record of posted stories. |
| `HEARTBEAT_PATH` | `/data/heartbeat` | Touched after each successful pass. |
| `DRY_RUN` | `false` | Log messages instead of sending them; uses an in-memory database. |
| `RUN_ONCE` | `false` | Run a single pass and exit. |
| `LOG_LEVEL` | `INFO` | |

## Deploy (VPS)

`./deploy.sh` deploys to the `vps` SSH alias, next to the other services described in
the `homelab` repository:

```bash
./deploy.sh   # posts to @hacker_news_top_stories; override with TELEGRAM_CHAT_ID=@other
```

It reads the token from Bitwarden Secrets Manager (`HN_BOT_TELEGRAM_TOKEN`, via
`con-claves`) and streams it straight to the server. Then it:

1. Checks that the bot can post to the channel.
2. Syncs the code to `/home/jorgejiro/apps/hn-top-stories-bot`.
3. Writes `.env` there.
4. Runs `docker compose up -d --build`.

The database lives in `/home/jorgejiro/data/hn-top-stories-bot`, outside every
`rsync --delete`. Re-running the script updates the bot.

```bash
ssh vps docker logs -f hn-top-stories-bot
```

### Anywhere else

Create a `.env` with `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` and optionally
`DATA_DIR`, then run:

```bash
docker compose up -d --build
```

## Development

```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/pytest
DRY_RUN=1 RUN_ONCE=1 .venv/bin/hn-top-stories-bot   # real HN data, nothing sent
```

## Credits

The message format and the delivery safeguards follow
[phil-r/hackernewsbot](https://github.com/phil-r/hackernewsbot) (MIT), which powers
[@hacker_news_feed](https://t.me/hacker_news_feed) at a 150-point threshold, and its
500-point fork [ylogx/best-hackernews-bot](https://github.com/ylogx/best-hackernews-bot).
