# multi-stage: uv sync --frozen --no-dev
FROM ghcr.io/astral-sh/uv:0.13.1 AS uvbin

FROM python:3.14-slim-bookworm AS builder
COPY --from=uvbin /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY src ./src
COPY migrations ./migrations
COPY alembic.ini ./
COPY fixtures ./fixtures
COPY static ./static
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.14-slim-bookworm AS runtime
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
RUN useradd -r -u 10001 -m appuser
COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/src /app/src
COPY --from=builder /app/migrations /app/migrations
COPY --from=builder /app/alembic.ini /app/alembic.ini
COPY --from=builder /app/fixtures /app/fixtures
COPY --from=builder /app/static /app/static
COPY --from=builder /app/pyproject.toml /app/pyproject.toml
USER appuser
EXPOSE 8080
CMD ["redline-room", "serve", "--host", "0.0.0.0", "--port", "8080"]
