"""Logging configuration.

No direct MERN equivalent — the original app had no logging setup
whatsoever, just two incidental `console.log` calls in
`utils/helper.js` and `utils/attachUser.js` (both debug leftovers, not
intentional logging). This fulfills the LOGGING section of the
instructions ("Log Errors, Requests, Authentication, Database").

Called once from `main.py`'s startup (Step 14). Supports both
human-readable (development) and JSON (production/log-aggregator-friendly)
output, controlled by `settings.LOG_JSON`.
"""

import logging
import logging.config

from app.core.config import Settings


def configure_logging(settings: Settings) -> None:
    formatter: dict
    if settings.LOG_JSON:
        formatter = {
            "()": "pythonjsonlogger.jsonlogger.JsonFormatter",
            "format": "%(asctime)s %(name)s %(levelname)s %(message)s",
        }
    else:
        formatter = {
            "format": "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        }

    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {"default": formatter},
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": "default",
                }
            },
            "root": {
                "handlers": ["console"],
                "level": settings.LOG_LEVEL,
            },
            "loggers": {
                # Quiet down noisy third-party loggers unless we're
                # explicitly debugging at a lower level.
                "sqlalchemy.engine": {
                    "level": "INFO" if settings.DATABASE_ECHO else "WARNING",
                    "propagate": True,
                },
                "uvicorn.access": {"level": "INFO", "propagate": True},
            },
        }
    )
