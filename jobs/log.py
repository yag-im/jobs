import json
import logging
from datetime import UTC, datetime
from typing import Literal

LogFormat = Literal["json", "console"]

# attributes present on every LogRecord; anything else was passed via `extra=` (or injected, e.g. by OTel)
_RESERVED_ATTRS = frozenset(logging.makeLogRecord({}).__dict__) | {"message", "asctime"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        payload.update({k: v for k, v in record.__dict__.items() if k not in _RESERVED_ATTRS})
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        if record.stack_info:
            payload["stack_info"] = self.formatStack(record.stack_info)
        return json.dumps(payload, default=str)


class ColorFormatter(logging.Formatter):
    RESET = "\033[0m"
    DIM = "\033[2m"
    CYAN = "\033[36m"
    LEVEL_COLORS = {
        logging.DEBUG: "\033[34m",  # blue
        logging.INFO: "\033[32m",  # green
        logging.WARNING: "\033[33m",  # yellow
        logging.ERROR: "\033[31m",  # red
        logging.CRITICAL: "\033[1;41m",  # bold, red background
    }

    def format(self, record: logging.LogRecord) -> str:
        level_color = self.LEVEL_COLORS.get(record.levelno, "")
        line = (
            f"{self.DIM}[{self.formatTime(record)}]{self.RESET} "
            f"{self.CYAN}[{record.name}]{self.RESET} "
            f"{level_color}[{record.levelname}]{self.RESET} "
            f"{record.getMessage()}"
        )
        if record.exc_info:
            line += f"\n{level_color}{self.formatException(record.exc_info)}{self.RESET}"
        if record.stack_info:
            line += f"\n{self.formatStack(record.stack_info)}"
        return line


def init_log(log_format: LogFormat, log_level: int = logging.DEBUG) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(ColorFormatter() if log_format == "console" else JsonFormatter())

    root_log = logging.getLogger()
    root_log.handlers.clear()
    root_log.addHandler(handler)
    root_log.setLevel(log_level)
    root_log.propagate = False

    # talkative modules:
    for module in ["schedule", "urllib3", "httpx2", "httpcore2"]:
        logging.getLogger(module).setLevel(logging.INFO)
