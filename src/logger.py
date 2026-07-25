import logging
import sys

from . import config

_CONFIGURED_LOGGERS = set()


def get_logger(name=__name__):
    """Return a module-level logger with a consistent format.

    Safe to call repeatedly (e.g. on every Lambda invocation) without
    duplicating handlers, which otherwise causes duplicate log lines
    on warm Lambda containers.
    """
    logger = logging.getLogger(name)

    if name in _CONFIGURED_LOGGERS:
        return logger

    logger.setLevel(config.LOG_LEVEL.upper())

    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S%z",
    )
    handler.setFormatter(formatter)

    logger.addHandler(handler)
    logger.propagate = False

    _CONFIGURED_LOGGERS.add(name)
    return logger
