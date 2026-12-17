"""Check that the bot token works and the bot can post to the channel.

Reads HN_BOT_TELEGRAM_TOKEN and CHAT_ID from the environment. Prints "ok @botname"
on success, otherwise a one-line reason. Never prints the token.
"""

import json
import os
import urllib.error
import urllib.parse
import urllib.request


def call(token: str, method: str, **params) -> dict:
    url = f"https://api.telegram.org/bot{token}/{method}?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(url, timeout=15) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        return json.load(error)
    except OSError as error:
        return {"ok": False, "description": f"network error ({type(error).__name__})"}


def main() -> str:
    token = os.environ.get("HN_BOT_TELEGRAM_TOKEN", "")
    chat = os.environ.get("CHAT_ID", "")
    me = call(token, "getMe")
    if not me.get("ok"):
        return "token rejected by Telegram: " + me.get("description", "")
    member = call(token, "getChatMember", chat_id=chat, user_id=me["result"]["id"])
    if not member.get("ok"):
        return "cannot see the channel: " + member.get("description", "")
    result = member["result"]
    status = result["status"]
    if status == "creator" or (status == "administrator" and result.get("can_post_messages")):
        return "ok @" + me["result"]["username"]
    return f"bot is '{status}', not an administrator allowed to post"


if __name__ == "__main__":
    print(main())
