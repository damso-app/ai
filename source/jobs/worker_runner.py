from __future__ import annotations

import signal
import time

from source.jobs.worker import start_job_workers, stop_job_workers


def main() -> None:
    running = True

    def _stop(_signum: int, _frame: object) -> None:
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)

    start_job_workers()
    print("damso-ai worker started", flush=True)
    try:
        while running:
            time.sleep(1)
    finally:
        stop_job_workers()
        print("damso-ai worker stopped", flush=True)


if __name__ == "__main__":
    main()
