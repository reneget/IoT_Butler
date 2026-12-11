"""Bot entry point.

Two operational guarantees the previous version lacked:

* a Telegram session with an explicit timeout, so a blocked network makes the
  bot fail in seconds with a readable message instead of hanging forever;
* a heartbeat file the container healthcheck reads, so "the process exists" is
  no longer confused with "the polling loop is alive".
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import time
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramNetworkError, TelegramUnauthorizedError
from log.config import logger

from configurations import main_config
from handlers import register_handlers
from shared.api_client import close_http_client

# Where the liveness marker lives; the Dockerfile HEALTHCHECK reads the same path.
# A fixed path inside the container's own /tmp, not a shared temporary directory.
HEARTBEAT_PATH = Path(os.getenv("BOT_HEARTBEAT_PATH", "/tmp/bot-heartbeat"))  # noqa: S108
HEARTBEAT_INTERVAL_S = 30.0


async def heartbeat(path: Path = HEARTBEAT_PATH, interval_s: float = HEARTBEAT_INTERVAL_S) -> None:
    """Touch ``path`` every ``interval_s`` seconds for as long as the loop runs."""
    path.parent.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            # A blocking write would stall the whole polling loop on a slow disk.
            await asyncio.to_thread(path.write_text, str(int(time.time())), encoding="ascii")
        except OSError:
            logger.warning("Could not write the heartbeat file {}", path)
        await asyncio.sleep(interval_s)


async def main() -> int:
    """Start long polling and shut every client down on exit.

    Returns:
        Process exit code: ``0`` on a clean stop, ``1`` when Telegram rejects the
        token (the bot cannot do anything useful without it).
    """
    logger.info("Starting Telegram bot")
    session = AiohttpSession(timeout=30)
    bot = Bot(token=main_config.bot.token, session=session, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dispatcher = Dispatcher()
    register_handlers(dispatcher)

    heartbeat_task: asyncio.Task[None] | None = None
    try:
        try:
            await bot.delete_webhook(drop_pending_updates=False)
        except TelegramUnauthorizedError:
            logger.critical("Telegram rejected BOT_TOKEN; get a fresh token from @BotFather")
            return 1
        except TelegramNetworkError:
            # A blocked or flapping network must not put the container into a
            # restart loop: aiogram retries polling itself once we get there.
            logger.warning("Cannot reach api.telegram.org, starting polling anyway")

        heartbeat_task = asyncio.create_task(heartbeat())
        logger.info("Bot is polling")
        await dispatcher.start_polling(bot, allowed_updates=dispatcher.resolve_used_update_types())
        return 0
    finally:
        if heartbeat_task is not None:
            heartbeat_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await heartbeat_task
        # Close the Telegram session and the shared HTTP pool: an unclosed
        # AsyncClient keeps sockets and logs "Task was destroyed" on shutdown.
        await bot.session.close()
        await close_http_client()
        logger.info("Telegram bot stopped")


if __name__ == "__main__":
    try:
        code = asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Shutdown requested")
        code = 0
    raise SystemExit(code)
