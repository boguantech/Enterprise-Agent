from __future__ import annotations

import logging
import re


_SENSITIVE_QUERY_VALUE = re.compile(
    r"([?&](?:token|access_token|api_key|secret|cookie|password)=)[^&\s]+",
    re.IGNORECASE,
)


class SensitiveAccessLogFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(
                _SENSITIVE_QUERY_VALUE.sub(r"\1[REDACTED]", value) if isinstance(value, str) else value
                for value in record.args
            )
        if isinstance(record.msg, str):
            record.msg = _SENSITIVE_QUERY_VALUE.sub(r"\1[REDACTED]", record.msg)
        return True


def install_sensitive_access_log_filter() -> None:
    logger = logging.getLogger("uvicorn.access")
    if not any(isinstance(value, SensitiveAccessLogFilter) for value in logger.filters):
        logger.addFilter(SensitiveAccessLogFilter())
