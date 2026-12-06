"""Handle eventual consistency for individual indexed REST resources."""
import time


def is_missing(error):
    return getattr(error, "status", getattr(error, "code", None)) == 404


def read_after_indexing(read, wait_ms=40000):
    deadline = time.monotonic() + wait_ms / 1000
    while True:
        try:
            return read()
        except Exception as error:
            remaining = deadline - time.monotonic()
            if not is_missing(error) or remaining <= 0:
                raise
            time.sleep(min(0.4, remaining))
