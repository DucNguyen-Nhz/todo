import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

MOCK = Path(__file__).resolve().parents[2] / "mock" / "server.py"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def mock_server():
    """Fresh seeded mock API per test; yields its base URL."""
    port = free_port()
    proc = subprocess.Popen(
        [sys.executable, str(MOCK), "--port", str(port), "--quiet"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    base = f"http://127.0.0.1:{port}/api/v1"
    try:
        deadline = time.time() + 10
        while True:
            try:
                httpx.get(f"{base}/workspaces", timeout=0.5)
                break
            except httpx.HTTPError:
                if time.time() > deadline or proc.poll() is not None:
                    raise RuntimeError("mock server did not start")
                time.sleep(0.05)
        yield base
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


@pytest.fixture
def dead_url():
    """A base URL where nothing listens."""
    return f"http://127.0.0.1:{free_port()}/api/v1"
