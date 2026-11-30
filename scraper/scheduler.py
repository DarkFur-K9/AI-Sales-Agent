"""Scraper background scheduler.

Configures APScheduler cron job to run property scraping on a weekly schedule
(Sunday 2:00 AM IST) and perform change detection before database writes.
"""

import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

logger = logging.getLogger("casagrand.scraper.scheduler")

_scheduler: AsyncIOScheduler = None


async def scheduled_weekly_scrape():
    """Weekly execution callback for property scraper."""
    logger.info("Executing scheduled weekly Casagrand property scraping job.")
    # Calls scraper pipeline runner
    from scripts.run_scraper import run_full_pipeline
    try:
        await run_full_pipeline()
    except Exception as e:
        logger.error(f"Scheduled scraping job encountered an error: {e}")


def init_scraper_scheduler() -> AsyncIOScheduler:
    """Initialize APScheduler with weekly cron trigger."""
    global _scheduler
    if _scheduler is not None:
        return _scheduler

    _scheduler = AsyncIOScheduler(timezone="Asia/Kolkata")
    # Sunday at 02:00 AM IST
    trigger = CronTrigger(day_of_week="sun", hour=2, minute=0)
    _scheduler.add_job(
        scheduled_weekly_scrape,
        trigger=trigger,
        id="weekly_casagrand_scrape",
        replace_existing=True,
    )
    logger.info("Configured weekly Casagrand property scraper schedule (Sunday 02:00 AM IST).")
    return _scheduler
