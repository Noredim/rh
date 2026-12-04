import logging
from redis import Redis
from rq import Worker

from app.core.config import get_settings
from app.core.logging import configure_logging

logger = logging.getLogger(__name__)


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    logger.info("Starting RQ worker")
    conn = Redis.from_url(settings.redis_url)
    worker = Worker(["default", "simulations"], connection=conn)
    worker.work(with_scheduler=False)


if __name__ == "__main__":
    main()
