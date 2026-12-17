#!/usr/bin/env bash
#
# Maintainer script: deploy @hacker_news_top_stories to its VPS (SSH alias 'vps').
# To run your own copy, follow "Run your own" in README.md instead.
#
# Installs into /home/jorgejiro/apps/hn-top-stories-bot, deliberately OUTSIDE
# /home/jorgejiro/vps-config: the homelab vps/deploy.sh runs 'rsync --delete' there.
# The SQLite database lives in /home/jorgejiro/data/hn-top-stories-bot, outside both.
#
# The bot token comes from Bitwarden Secrets Manager (HN_BOT_TELEGRAM_TOKEN) through
# con-claves and is streamed straight to the server: it is never written on this Mac.
#
# First install and updates are this same command:
#   ./deploy.sh
# Override the channel for one run with:
#   TELEGRAM_CHAT_ID=@other_channel ./deploy.sh   (default: @hacker_news_top_stories)

set -euo pipefail

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[0;33m'; BLUE='\033[0;34m'; RESET='\033[0m'
log_info()    { echo -e "${BLUE}[DEPLOY INFO]${RESET} $1"; }
log_success() { echo -e "${GREEN}[DEPLOY SUCCESS]${RESET} $1"; }
log_warn()    { echo -e "${YELLOW}[DEPLOY WARNING]${RESET} $1"; }
log_error()   { echo -e "${RED}[DEPLOY ERROR]${RESET} $1" >&2; }

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SSH_HOST="vps"
REMOTE_DIR="/home/jorgejiro/apps/hn-top-stories-bot"
DATA_DIR="/home/jorgejiro/data/hn-top-stories-bot"
SECRET_NAME="HN_BOT_TELEGRAM_TOKEN"
CHAT_ID="${TELEGRAM_CHAT_ID:-@hacker_news_top_stories}"

cd "$HERE"

# 1. Channel. Not a secret: it is the public @username of the channel.
if [ -z "$CHAT_ID" ]; then
    log_error "No channel configured. Run it as:"
    log_error "    TELEGRAM_CHAT_ID=@your_channel ./deploy.sh"
    exit 1
fi

# 2. Token available in Bitwarden (checked without ever printing it).
if ! command -v con-claves &>/dev/null; then
    log_error "con-claves (Bitwarden Secrets Manager helper) not found."
    exit 1
fi
if ! con-claves "test -n \"\${${SECRET_NAME}:-}\"" &>/dev/null; then
    log_error "Secret ${SECRET_NAME} is missing in Bitwarden. Store the BotFather token with:"
    log_error "    guardar-clave ${SECRET_NAME}"
    exit 1
fi
log_success "Token found in Bitwarden."

# 3. The token can post to the channel: getChat must succeed and the bot must be an admin.
log_info "Checking that the bot can post to ${CHAT_ID}..."
CHECK="$(CHAT_ID="$CHAT_ID" con-claves 'python3 scripts/check_channel.py' 2>&1 | tail -1)"
if [[ "$CHECK" != ok* ]]; then
    log_error "Telegram check failed: ${CHECK}"
    log_error "Add the bot to ${CHAT_ID} as administrator with 'Post messages' enabled."
    exit 1
fi
log_success "Bot ${CHECK#ok } can post to ${CHAT_ID}."

# 4. SSH and Docker on the VPS.
log_info "Checking the connection to the VPS..."
if ! ssh -o ConnectTimeout=5 -o BatchMode=yes "$SSH_HOST" "docker compose version" &>/dev/null; then
    log_error "Cannot reach '${SSH_HOST}' over SSH, or Docker Compose is missing there."
    exit 1
fi
log_success "Connected."

# 5. Code. --delete keeps the remote copy identical; .env and data never travel.
log_info "Syncing code to ${REMOTE_DIR}..."
ssh "$SSH_HOST" "mkdir -p '${REMOTE_DIR}' '${DATA_DIR}'"
rsync -az --delete \
    --exclude '.git/' --exclude '.atl/' --exclude '.claude/' --exclude '.venv/' \
    --exclude '__pycache__/' --exclude '.pytest_cache/' --exclude '.ruff_cache/' \
    --exclude '.env' --exclude 'data/' \
    ./ "${SSH_HOST}:${REMOTE_DIR}/"

# 6. .env on the server, streamed from Bitwarden.
log_info "Writing ${REMOTE_DIR}/.env from Bitwarden..."
CHAT_ID="$CHAT_ID" DATA_DIR="$DATA_DIR" con-claves \
    "printf 'TELEGRAM_BOT_TOKEN=%s\nTELEGRAM_CHAT_ID=%s\nDATA_DIR=%s\n' \"\$${SECRET_NAME}\" \"\$CHAT_ID\" \"\$DATA_DIR\"" |
    ssh "$SSH_HOST" "umask 077 && cat > '${REMOTE_DIR}/.env.new' && mv '${REMOTE_DIR}/.env.new' '${REMOTE_DIR}/.env'"

# 7. Build and (re)start.
log_info "Building and starting the container..."
ssh "$SSH_HOST" "cd '${REMOTE_DIR}' && docker compose up -d --build --remove-orphans"

sleep 5
ssh "$SSH_HOST" "docker logs --tail 15 hn-top-stories-bot"
log_success "Deployed. Follow the logs with: ssh ${SSH_HOST} docker logs -f hn-top-stories-bot"
