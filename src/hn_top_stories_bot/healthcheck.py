"""Docker HEALTHCHECK: healthy while the heartbeat file is fresher than 3 polling intervals."""

from __future__ import annotations

import os
import sys
import time

from .config import load_config


def main() -> int:
    config = load_config(dict(os.environ, DRY_RUN="1"))
    try:
        age = time.time() - os.path.getmtime(config.heartbeat_path)
    except OSError:
        print("no heartbeat yet")
        return 1
    limit = 3 * config.poll_interval_seconds
    print(f"last successful pass {int(age)}s ago (limit {limit}s)")
    return 0 if age < limit else 1


if __name__ == "__main__":
    sys.exit(main())
