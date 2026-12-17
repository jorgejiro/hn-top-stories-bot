# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Non-root user. UID/GID 1000 match the owner of the bind-mounted data directory on the VPS.
RUN groupadd -g 1000 app \
    && useradd -u 1000 -g app -M -s /usr/sbin/nologin app \
    && mkdir -p /data \
    && chown app:app /data

WORKDIR /app
COPY pyproject.toml ./
COPY src/ ./src/
RUN pip install --no-cache-dir . && rm -rf /app/src

USER app
VOLUME ["/data"]

HEALTHCHECK --interval=5m --timeout=10s --start-period=15m --retries=1 \
    CMD ["python", "-m", "hn_top_stories_bot.healthcheck"]

CMD ["hn-top-stories-bot"]
