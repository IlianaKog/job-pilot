"""Daily collector. Run with: python -m app.worker"""

import asyncio
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select

from .config import settings
from .db import SessionLocal, init_db
from .models import Search
from .services.collect import collect_for_search

log = logging.getLogger("worker")


async def collect_all() -> None:
    with SessionLocal() as session:
        for search in session.scalars(select(Search)).all():
            try:
                added, found = await collect_for_search(session, search)
                log.info("search %s (%s): %d found, %d new", search.id, search.role, found, added)
            except Exception:
                log.exception("search %s failed", search.id)


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    init_db()
    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(collect_all, "cron", hour=settings.collect_hour, minute=0)
    scheduler.start()
    log.info("worker started; collecting daily at %02d:00 UTC", settings.collect_hour)
    await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(main())
