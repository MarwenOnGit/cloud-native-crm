from uuid import uuid4

import httpx
import pytest
from crm_common.customers import ensure_customer
from crm_common.testing import customer_service  # noqa: F401
from fastapi import HTTPException


def refuse(request):
    raise httpx.ConnectError("refused")


def hang(request):
    raise httpx.ReadTimeout("slow")


def test_active_customer_is_accepted(customer_service):  # noqa: F811
    ensure_customer(uuid4())


@pytest.mark.parametrize(
    ("handler", "status"),
    [
        (lambda _: httpx.Response(404), 422),
        (lambda _: httpx.Response(200, json={"archived_at": "2026-01-01T00:00:00Z"}), 422),
        (lambda _: httpx.Response(500), 503),
        (refuse, 503),
        (hang, 503),
    ],
)
def test_failures(customer_service, handler, status):  # noqa: F811
    customer_service.handler = handler
    with pytest.raises(HTTPException) as error:
        ensure_customer(uuid4())
    assert error.value.status_code == status
