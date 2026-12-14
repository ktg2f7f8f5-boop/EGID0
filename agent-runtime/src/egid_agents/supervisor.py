"""Minimal process supervisor for the API and optional colocated worker."""
import os
import signal
import subprocess
import sys
import time


stopping = False


def _stop(_signum, _frame):
    global stopping
    stopping = True


def _terminate(process, timeout=15):
    if process and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def main():
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    api = subprocess.Popen([
        sys.executable, "-m", "uvicorn", "egid_agents.api:app",
        "--host", "0.0.0.0", "--port", os.getenv("PORT", "8080")
    ])
    worker_enabled = os.getenv("EGID_WORKER_ENABLED", "false").lower() == "true"
    worker = None
    restart_delay = 2
    worker_started = 0.0

    try:
        while not stopping:
            api_code = api.poll()
            if api_code is not None:
                return api_code
            if worker_enabled:
                if worker is None:
                    worker = subprocess.Popen([sys.executable, "-m", "egid_agents.worker"])
                    worker_started = time.monotonic()
                elif worker.poll() is not None:
                    if time.monotonic() - worker_started > 60:
                        restart_delay = 2
                    time.sleep(restart_delay)
                    if stopping:
                        break
                    restart_delay = min(60, restart_delay * 2)
                    worker = subprocess.Popen([sys.executable, "-m", "egid_agents.worker"])
                    worker_started = time.monotonic()
            time.sleep(1)
        return 0
    finally:
        _terminate(worker)
        _terminate(api)


if __name__ == "__main__":
    raise SystemExit(main())
