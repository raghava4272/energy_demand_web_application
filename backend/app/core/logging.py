"""Logging configuration helpers."""

import logging
import os


def configure_logging() -> None:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper())

