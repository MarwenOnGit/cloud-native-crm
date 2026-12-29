"""How the backends call each other."""

import os

import httpx

# Kubernetes balances connections, not requests: a kept-alive connection would pin every request to
# one pod, and new or canary pods would receive nothing.
NO_REUSE = httpx.Limits(max_keepalive_connections=0)
CONNECT_SECONDS = 1
CONNECT_RETRIES = 2


def options(transport: type, default_timeout: str) -> dict:
    """Arguments for httpx.Client or httpx.AsyncClient.

    One connection per request means one DNS lookup per request. When a lookup packet is lost, which
    happens while pods come and go, Linux only tries again after 5 seconds. Giving up after 1 second
    and connecting again is safe for every method: nothing has been sent yet.
    """
    return {
        "transport": transport(limits=NO_REUSE, retries=CONNECT_RETRIES),
        "timeout": httpx.Timeout(
            float(os.environ.get("HTTP_TIMEOUT_SECONDS", default_timeout)), connect=CONNECT_SECONDS
        ),
    }
