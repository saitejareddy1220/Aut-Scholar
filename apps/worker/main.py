"""Updated worker service with Celery integration"""

import logging

from packages.core.celery_app import celery_app
from packages.core.config import settings

logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

logger = logging.getLogger(__name__)


def main():
    """Start Celery worker"""
    logger.info("=" * 80)
    logger.info("Starting Celery Worker for Aut Scholar")
    logger.info(f"Broker: {settings.redis_url}")
    logger.info("=" * 80)

    # Warm up Bytez embeddings (non-blocking, non-fatal)
    from packages.core.providers.warmup import warmup_bytez_sync
    import threading
    
    warmup_thread = threading.Thread(target=warmup_bytez_sync, daemon=True)
    warmup_thread.start()

    # Start Celery worker
    argv = [
        "worker",
        "--loglevel=info",
        "--concurrency=2",  # 2 concurrent tasks
        "-E",  # Send task events for monitoring
        "--max-tasks-per-child=10",  # Restart worker after 10 tasks
    ]

    celery_app.worker_main(argv)


if __name__ == "__main__":
    main()
