"""
APScheduler configuration for automated daily parsing.
Runs parsing at a random time between configured hours.
"""

import asyncio
import logging
import random
from datetime import datetime, time, timedelta, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.events import EVENT_JOB_EXECUTED, EVENT_JOB_ERROR

from config import settings

logger = logging.getLogger(__name__)

# Global scheduler instance
scheduler: AsyncIOScheduler | None = None


async def run_parsing_job():
    """
    Scheduled job that runs the parsing with retry logic.
    """
    max_retries = 3
    retry_count = 0
    base_delay = 60  # seconds
    
    while retry_count < max_retries:
        try:
            logger.info(f"Starting scheduled parsing (attempt {retry_count + 1}/{max_retries})")
            
            # Import here to avoid circular imports
            from parser import FinanceMarkerParser
            
            parser = FinanceMarkerParser()
            result = await parser.parse()
            
            logger.info(
                f"Scheduled parsing completed successfully. "
                f"Token updated at: {result.get('updated_at')}"
            )
            return  # Success, exit
            
        except Exception as e:
            retry_count += 1
            logger.error(
                f"Parsing attempt {retry_count} failed: {e}",
                exc_info=True
            )
            
            if retry_count < max_retries:
                # Exponential backoff
                delay = base_delay * (2 ** (retry_count - 1))
                logger.info(f"Retrying in {delay} seconds...")
                await asyncio.sleep(delay)
            else:
                logger.error("All retry attempts exhausted. Parsing failed.")


def job_listener(event):
    """
    Listener for scheduler events to log job execution.
    
    Args:
        event: APScheduler event object
    """
    if event.exception:
        logger.error(
            f"Job {event.job_id} failed with exception: {event.exception}",
            exc_info=True
        )
    else:
        logger.info(f"Job {event.job_id} executed successfully")


def get_random_time_in_range(start_hour: int, end_hour: int) -> time:
    """
    Generate a random time between start_hour and end_hour.
    
    Args:
        start_hour: Starting hour (0-23)
        end_hour: Ending hour (0-23)
        
    Returns:
        Random time object
    """
    # Generate random hour and minute
    hour = random.randint(start_hour, end_hour - 1)
    minute = random.randint(0, 59)
    second = random.randint(0, 59)
    
    logger.info(
        f"Scheduled parsing time at {hour:02d}:{minute:02d}:{second:02d}"
    )
    
    return time(hour=hour, minute=minute, second=second)


def get_next_run_datetime(start_hour: int, end_hour: int) -> datetime:
    """
    Calculate the next run datetime within the time window.
    Ensures the datetime is in the future (UTC).
    """
    now = datetime.now(timezone.utc)
    random_time = get_random_time_in_range(start_hour, end_hour)

    candidate_date = now.date()
    window_end = datetime.combine(
        candidate_date, time(hour=end_hour), tzinfo=timezone.utc
    )

    if now >= window_end:
        candidate_date = candidate_date + timedelta(days=1)

    candidate_dt = datetime.combine(
        candidate_date, random_time, tzinfo=timezone.utc
    )

    if candidate_dt <= now:
        candidate_dt = candidate_dt + timedelta(days=1)

    return candidate_dt


async def start_scheduler():
    """
    Initialize and start the APScheduler.
    Schedules parsing every 3 days at a random time in the configured range.
    """
    global scheduler
    
    if scheduler is not None:
        logger.warning("Scheduler already running")
        return
    
    try:
        # Initialize scheduler
        scheduler = AsyncIOScheduler(
            timezone='UTC',
            job_defaults={
                'coalesce': True,  # Combine missed runs
                'max_instances': 1,  # Only one instance at a time
                'misfire_grace_time': 3600,  # 1 hour grace period
            }
        )
        
        # Add event listeners
        scheduler.add_listener(
            job_listener,
            EVENT_JOB_EXECUTED | EVENT_JOB_ERROR
        )
        
        # Calculate random time in range
        start_hour = settings.parser_schedule_start
        end_hour = settings.parser_schedule_end
        
        if start_hour >= end_hour:
            logger.warning(
                f"Invalid schedule range: {start_hour}-{end_hour}. "
                f"Using default 12-14."
            )
            start_hour, end_hour = 12, 14
        
        # Schedule job every 3 days starting at the next time window
        next_run = get_next_run_datetime(start_hour, end_hour)
        
        scheduler.add_job(
            run_parsing_job,
            trigger=IntervalTrigger(
                days=3,
                start_date=next_run,
                timezone='UTC'
            ),
            id='parsing_every_3_days',
            name='FinanceMarker Parsing (Every 3 Days)',
            replace_existing=True,
        )
        
        # Start the scheduler
        scheduler.start()
        
        logger.info(
            f"Scheduler started successfully. "
            f"Parsing scheduled every 3 days starting at "
            f"{next_run.strftime('%Y-%m-%d %H:%M:%S')} UTC "
            f"(range: {start_hour:02d}:00-{end_hour:02d}:00)"
        )
        
        # Log next run time
        job = scheduler.get_job('parsing_every_3_days')
        if job:
            next_run = job.next_run_time
            logger.info(f"Next scheduled run: {next_run}")
        
    except Exception as e:
        logger.error(f"Failed to start scheduler: {e}", exc_info=True)
        raise


async def shutdown_scheduler():
    """
    Gracefully shutdown the scheduler.
    """
    global scheduler
    
    if scheduler is None:
        logger.warning("Scheduler is not running")
        return
    
    try:
        logger.info("Shutting down scheduler...")
        scheduler.shutdown(wait=True)
        scheduler = None
        logger.info("Scheduler shut down successfully")
        
    except Exception as e:
        logger.error(f"Error shutting down scheduler: {e}", exc_info=True)


async def trigger_immediate_parsing():
    """
    Trigger an immediate parsing job (bypassing the schedule).
    Useful for testing or manual triggers.
    """
    logger.info("Triggering immediate parsing job")
    await run_parsing_job()


def get_scheduler_status() -> dict:
    """
    Get current status of the scheduler.
    
    Returns:
        Dictionary with scheduler status information
    """
    global scheduler
    
    if scheduler is None:
        return {
            "running": False,
            "jobs": [],
        }
    
    jobs = []
    for job in scheduler.get_jobs():
        jobs.append({
            "id": job.id,
            "name": job.name,
            "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
            "trigger": str(job.trigger),
        })
    
    return {
        "running": scheduler.running,
        "jobs": jobs,
    }


if __name__ == "__main__":
    # For testing purposes
    async def main():
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        )
        
        print("Starting scheduler test...")
        await start_scheduler()
        
        print("\nScheduler status:")
        status = get_scheduler_status()
        print(f"Running: {status['running']}")
        print(f"Jobs: {len(status['jobs'])}")
        for job in status['jobs']:
            print(f"  - {job['name']}: next run at {job['next_run_time']}")
        
        print("\nScheduler will run in background. Press Ctrl+C to stop.")
        
        try:
            # Keep running
            while True:
                await asyncio.sleep(60)
        except KeyboardInterrupt:
            print("\nShutting down...")
            await shutdown_scheduler()
    
    asyncio.run(main())
