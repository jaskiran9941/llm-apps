"""
Entry point for Tesla Model Y Juniper inventory scanner.
Run directly or via GitHub Actions cron every 2 hours.
"""

import logging
import sys

from emailer import send_email
from scanner import get_matching_vehicles

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def main() -> None:
    logger.info("Starting Tesla Model Y Juniper inventory scan...")

    try:
        vehicles = get_matching_vehicles()
    except Exception as exc:
        logger.error("Scan failed: %s", exc, exc_info=True)
        sys.exit(1)

    logger.info("Scan complete. Found %d matching vehicles.", len(vehicles))

    try:
        send_email(vehicles)
    except Exception as exc:
        logger.error("Failed to send email: %s", exc, exc_info=True)
        sys.exit(1)

    logger.info("Done.")


if __name__ == "__main__":
    main()
