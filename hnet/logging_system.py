# -*- coding: utf-8 -*-
"""HydrogenNET günlük (log) sistemi.

Tüm LAN, sunucu, kayıt ve oyun olayları hem `logs/hydrogennet.log`
dosyasına hem de arayüzdeki "Sistem Günlüğü" panelinin okuduğu halka
tamponuna yazılır.
"""
from __future__ import annotations

import logging
import sys
import threading
import time
from collections import deque
from logging.handlers import RotatingFileHandler

from config import LOG_DIR

LOGGER_NAME = "HydrogenNET"
_MAX_LINES = 400
_lines: deque[dict] = deque(maxlen=_MAX_LINES)
_lock = threading.Lock()
_configured = False


class _RingHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        try:
            entry = {
                "time": time.strftime("%H:%M:%S", time.localtime(record.created)),
                "level": record.levelname,
                "text": record.getMessage(),
            }
            with _lock:
                _lines.append(entry)
        except Exception:
            pass


def setup_logging() -> logging.Logger:
    global _configured
    logger = logging.getLogger(LOGGER_NAME)
    if _configured:
        return logger
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger.setLevel(logging.DEBUG)
    logger.propagate = False
    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-7s | %(threadName)-14s | %(message)s",
        "%Y-%m-%d %H:%M:%S",
    )
    file_handler = RotatingFileHandler(
        LOG_DIR / "hydrogennet.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(fmt)
    file_handler.setLevel(logging.DEBUG)
    logger.addHandler(file_handler)

    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
    console.setLevel(logging.WARNING)
    logger.addHandler(console)

    ring = _RingHandler()
    ring.setLevel(logging.DEBUG)
    logger.addHandler(ring)
    _configured = True
    return logger


def log(level: str, message: str) -> None:
    """Kısa kullanım: log("INFO", "mesaj")."""
    logger = setup_logging()
    lvl = getattr(logging, str(level).upper(), logging.INFO)
    logger.log(lvl, message)


def get_log_lines(limit: int = 200) -> list[dict]:
    with _lock:
        return list(_lines)[-limit:]


def clear_log_view() -> None:
    with _lock:
        _lines.clear()
