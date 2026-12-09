"""Log setup: storage/logs/app.log and the console."""
from __future__ import annotations

import logging

from app.Support.config import Settings

FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"


def configure_logging(config: Settings) -> None:
    log = logging.getLogger("kct")
    if log.handlers:  # already configured (reload, tests)
        return
    config.logs_dir.mkdir(parents=True, exist_ok=True)
    log.setLevel(logging.INFO)
    for handler in (logging.FileHandler(config.logs_dir / "app.log", encoding="utf-8"), logging.StreamHandler()):
        handler.setFormatter(logging.Formatter(FORMAT))
        log.addHandler(handler)
