# Build from the repository root: docker build -f services/customer/Dockerfile .
FROM python:3.14.11-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.12.5 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
# Third-party packages first: the same cached layer serves all five backends.
COPY pyproject.toml uv.lock ./
COPY libs/common/pyproject.toml libs/common/
RUN uv sync --frozen --no-dev --no-install-workspace --package crm-common
COPY libs/common libs/common
COPY services/customer services/customer
RUN uv sync --frozen --no-dev --no-editable --package customer-service

FROM python:3.14.11-slim
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY --from=build /app/.venv .venv
COPY services/customer/alembic.ini ./
COPY services/customer/migrations migrations
ARG VERSION=dev
ENV APP_VERSION=$VERSION
USER 10001
EXPOSE 8001
HEALTHCHECK --interval=10s --timeout=4s --start-period=30s --start-interval=1s \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8001/health/ready', timeout=3)"]
CMD ["uvicorn", "customer_service.main:app", "--host", "0.0.0.0", "--port", "8001"]
