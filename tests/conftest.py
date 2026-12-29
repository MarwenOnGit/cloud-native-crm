import os
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))


@pytest.fixture(scope="session")
def stack():
    """The local processes, or None when BASE_URL points at a running deployment."""
    if os.environ.get("BASE_URL"):
        yield None
        return
    from stack import running_stack

    with running_stack() as processes:
        yield processes


@pytest.fixture(scope="session")
def api(stack):
    with httpx.Client(
        base_url=os.environ.get("BASE_URL", "http://127.0.0.1:8000"), timeout=10
    ) as c:
        yield c
