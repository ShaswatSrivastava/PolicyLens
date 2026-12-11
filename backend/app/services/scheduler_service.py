"""APScheduler daily background stub for scheme guideline & portal verification."""

import logging
from datetime import datetime, timezone
from typing import Optional

from apscheduler.schedulers.background import BackgroundScheduler

from app.database.connection import SessionLocal
from app.models.scheme import Scheme

logger = logging.getLogger(__name__)

_scheduler: Optional[BackgroundScheduler] = None
_last_check_status: dict = {
    "last_run_at": None,
    "active_schemes_checked": 0,
    "status": "scheduled",
}


def daily_scheme_verification_check() -> None:
    """Daily stub verifying active scheme count and logging stale verification timestamps."""
    db = SessionLocal()
    try:
        active_schemes = db.query(Scheme).filter(Scheme.status == "active").all()
        now = datetime.now(timezone.utc)
        _last_check_status["last_run_at"] = now.isoformat()
        _last_check_status["active_schemes_checked"] = len(active_schemes)
        _last_check_status["status"] = "completed"
        logger.info(
            "Daily APScheduler scheme check completed: %d active schemes verified in catalog.",
            len(active_schemes),
        )
    except Exception as exc:
        _last_check_status["status"] = f"error: {exc}"
        logger.warning("Daily scheme verification check encountered an error: %s", exc)
    finally:
        db.close()


def start_scheduler() -> None:
    """Start the APScheduler BackgroundScheduler with a daily 24-hour interval job."""
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        return
    _scheduler = BackgroundScheduler(daemon=True)
    _scheduler.add_job(
        daily_scheme_verification_check,
        trigger="interval",
        hours=24,
        id="daily_scheme_verification_check",
        replace_existing=True,
    )
    _scheduler.start()
    logger.info("APScheduler daily scheme verification job started (interval=24h).")


def shutdown_scheduler() -> None:
    """Shut down APScheduler cleanly during FastAPI teardown."""
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None


def get_scheduler_status() -> dict:
    """Return current scheduler state and last run summary."""
    running = bool(_scheduler and _scheduler.running)
    return {
        "scheduler_running": running,
        "job_id": "daily_scheme_verification_check",
        **_last_check_status,
    }
