"""Telegram notification test script for GentleTrader."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings
from app.notifications.telegram import TelegramNotifier


async def main() -> None:
    settings = get_settings()

    print("=" * 50)
    print("  GentleTrader Telegram Notification Test")
    print("=" * 50)

    token = settings.telegram_bot_token
    chat_id = settings.telegram_chat_id

    token_display = f"{token[:6]}...{token[-4:]}" if len(token) > 12 else token
    print(f"\n  TELEGRAM_BOT_TOKEN : {token_display or '(empty)'}")
    print(f"  TELEGRAM_CHAT_ID  : {chat_id or '(empty)'}")

    if not token or token == "your_telegram_bot_token":
        print("\n  [FAIL] TELEGRAM_BOT_TOKEN is missing or still a placeholder.")
        print("         Please set a real bot token in .env.shared")
        sys.exit(1)

    if not chat_id or chat_id == "your_telegram_chat_id":
        print("\n  [FAIL] TELEGRAM_CHAT_ID is missing or still a placeholder.")
        print("         Please set a real chat ID in .env.shared")
        sys.exit(1)

    notifier = TelegramNotifier()
    test_message = "GentleTrader \ud154\ub808\uadf8\ub7a8 \uc54c\ub9bc \ud14c\uc2a4\ud2b8 \u2705"

    print(f"\n  Sending test message: {test_message}")
    success = await notifier.send(test_message, parse_mode="HTML")
    await notifier.close()

    if success:
        print("\n  [OK] Message sent successfully!")
        print("       Check your Telegram chat to confirm delivery.")
    else:
        print("\n  [FAIL] Failed to send message.")
        print("       Possible causes:")
        print("         - Invalid bot token")
        print("         - Invalid chat ID")
        print("         - Bot not added to the chat / has not been started")
        print("         - Network connectivity issue")
        sys.exit(1)

    print()


if __name__ == "__main__":
    asyncio.run(main())
