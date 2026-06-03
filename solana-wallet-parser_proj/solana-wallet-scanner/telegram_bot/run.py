"""Run: python -m telegram_bot.run"""

import asyncio

from telegram_bot.bot import run_bot

if __name__ == "__main__":
    asyncio.run(run_bot())
