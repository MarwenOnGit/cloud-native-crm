"""Check, through its API, that a customer can receive new records."""

import logging
import os
import uuid
from functools import cache

import httpx
from fastapi import HTTPException

from .app import request_id

log = logging.getLogger("crm")

# Kubernetes balances connections, not requests: a kept-alive connection would pin every request to
# one pod, and new or canary pods would receive nothing.
NO_REUSE = httpx.Limits(max_keepalive_connections=0)


@cache
def client() -> httpx.Client:
    return httpx.Client(
        base_url=os.environ["CUSTOMER_SERVICE_URL"],
        timeout=float(os.environ.get("HTTP_TIMEOUT_SECONDS", "2")),
        limits=NO_REUSE,
    )


def ensure_customer(customer_id: uuid.UUID) -> None:
    try:
        response = client().get(
            f"/customers/{customer_id}", headers={"X-Request-ID": request_id.get()}
        )
        if response.status_code != 404:
            response.raise_for_status()
    except httpx.HTTPError as error:
        log.warning("customer-service call failed: %s", type(error).__name__)
        raise HTTPException(503, "customer-service is unavailable, try again later") from error
    if response.status_code == 404 or response.json()["archived_at"]:
        raise HTTPException(422, "Customer does not exist or is archived")
