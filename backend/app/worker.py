import logging
import signal
import sys
import time

from app.config import get_settings
from app.database import SessionLocal
from app.services.job_service import process_due_jobs

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("flyrank.worker")

_running = True


def _handle_signal(signum, _frame):
    global _running
    logger.info("Received signal %s; shutting down worker gracefully", signum)
    _running = False


def run_worker() -> None:
    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)
    settings = get_settings()
    logger.info("FlyRank background worker started (poll_interval=%.2fs)", settings.WORKER_POLL_INTERVAL_SECONDS)

    while _running:
        db = SessionLocal()
        try:
            processed = process_due_jobs(db, limit=20)
            if processed > 0:
                logger.info("Processed %d due background job(s)", processed)
        except Exception as exc:
            logger.error("Worker cycle error: %s", exc)
        finally:
            db.close()

        time.sleep(settings.WORKER_POLL_INTERVAL_SECONDS)


if __name__ == "__main__":
    run_worker()
    sys.exit(0)
