import logging
import sys


def setup_logging(level: str = "INFO") -> logging.Logger:
    """Configure structured application logging."""
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        stream=sys.stdout,
    )
    return logging.getLogger("lostlens")
