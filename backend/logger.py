"""Logging helpers."""
import logging
from backend.config import settings

def configure_logging() -> None:
    logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO), format="%(asctime)s %(levelname)s %(name)s %(message)s")

def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
