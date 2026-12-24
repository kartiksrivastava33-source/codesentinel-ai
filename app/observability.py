"""Minimal structured logging for review and agent events."""

import json
import logging
from datetime import datetime, timezone

logger = logging.getLogger("codesentinel")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


def log_event(event, **fields):
    logger.info(
        json.dumps(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "event": event,
                **fields,
            },
            default=str,
        )
    )
