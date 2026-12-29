"""Run the whole backend locally with a disposable database.

uv run python scripts/stack.py    gateway on http://127.0.0.1:8000, Ctrl+C to stop
"""

import os
import signal
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import httpx
from testcontainers.postgres import PostgresContainer

ROOT = Path(__file__).resolve().parent.parent
SERVICES = {"customer": 8001, "contact": 8002, "deal": 8003, "activity": 8004}
POSTGRES_IMAGE = "postgres:17.12-alpine"
GATEWAY = "http://127.0.0.1:8000"


def wait_ready(url: str, process: subprocess.Popen) -> None:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"{url} exited with code {process.returncode}")
        try:
            if httpx.get(f"{url}/health/ready", timeout=2).status_code == 200:
                return
        except httpx.TransportError:
            pass
        time.sleep(0.1)
    raise RuntimeError(f"{url} was not ready after 30 seconds")


@contextmanager
def running_stack():
    """Yields the processes by name, so tests can stop one."""
    urls = {f"{n.upper()}_SERVICE_URL": f"http://127.0.0.1:{p}" for n, p in SERVICES.items()}
    processes = {}

    def start(name, module, port, cwd, env):
        command = [sys.executable, "-m", "uvicorn", f"{module}.main:app", "--port", str(port)]
        processes[name] = subprocess.Popen(command, cwd=cwd, env=env)  # noqa: S603

    with PostgresContainer(POSTGRES_IMAGE, driver="psycopg", dbname="postgres") as postgres:
        try:
            for name, port in SERVICES.items():
                code, output = postgres.exec(["createdb", "-U", postgres.username, f"{name}_db"])
                if code:
                    raise RuntimeError(output.decode())
                database = postgres.get_connection_url().rsplit("/", 1)[0] + f"/{name}_db"
                env = os.environ | urls | {"DATABASE_URL": database}
                cwd = ROOT / "services" / name
                subprocess.run(  # noqa: S603
                    [sys.executable, "-m", "alembic", "upgrade", "head"],
                    cwd=cwd,
                    env=env,
                    check=True,
                )
                start(name, f"{name}_service", port, cwd, env)
            start("gateway", "gateway_app", 8000, ROOT / "gateway", os.environ | urls)
            for name, port in {**SERVICES, "gateway": 8000}.items():
                wait_ready(f"http://127.0.0.1:{port}", processes[name])
            yield processes
        finally:
            for process in processes.values():
                process.terminate()
            for process in processes.values():
                process.wait(timeout=10)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    with running_stack():
        print(f"\nReady: {GATEWAY}/api/dashboard (Ctrl+C to stop)", flush=True)
        try:
            signal.pause()
        except KeyboardInterrupt:
            pass
