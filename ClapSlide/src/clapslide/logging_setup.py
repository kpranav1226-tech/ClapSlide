"""Structured rotating file logging for ClapSlide."""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from .constants import get_log_file

_CONFIGURED = False


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    global _CONFIGURED
    logger = logging.getLogger("clapslide")
    if _CONFIGURED:
        return logger

    logger.setLevel(level)
    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    try:
        log_path = get_log_file()
        handler = RotatingFileHandler(
            log_path,
            maxBytes=1_000_000,
            backupCount=3,
            encoding="utf-8",
        )
        handler.setFormatter(fmt)
        logger.addHandler(handler)
    except Exception:
        # Fallback to null handler if filesystem is read-only
        logger.addHandler(logging.NullHandler())

    _CONFIGURED = True
    return logger
