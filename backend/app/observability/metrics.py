from collections import Counter
from time import perf_counter
from contextlib import contextmanager

counts: Counter = Counter()
duration: Counter = Counter()


@contextmanager
def measure(operation):
    start = perf_counter()
    try:
        yield
    except Exception:
        counts[operation + "_errors"] += 1
        raise
    finally:
        counts[operation] += 1
        duration[operation] += perf_counter() - start


def snapshot():
    return {"counts": dict(counts), "total_seconds": dict(duration)}
