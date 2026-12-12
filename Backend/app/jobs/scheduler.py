"""Runs the daily job every hour, forever. Started by the `scheduler` service in
docker-compose, so reminders go out without anyone setting up cron.

Hourly is safe because the daily job is idempotent, and it means a gym in any
timezone is processed within an hour of its own midnight.

    python -m app.jobs.scheduler          # every JOB_INTERVAL_MINUTES (default 60)
"""

import logging
import os
import signal
import threading

from app.jobs import daily

logger = logging.getLogger("gymflow.scheduler")
stop = threading.Event()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    interval = int(os.getenv("JOB_INTERVAL_MINUTES", "60")) * 60
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    logger.info("started, running the daily job every %s minutes", interval // 60)
    while not stop.is_set():
        try:
            for result in daily.run():
                logger.info("%s", result)
        except Exception:  # keep the loop alive; the next run retries
            logger.exception("daily job failed")
        stop.wait(interval)
    logger.info("stopped")


if __name__ == "__main__":
    main()
