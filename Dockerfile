FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.16 /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN uv sync --frozen --no-default-groups --no-editable
COPY model ./model
ENV PHI_GUARD_MODEL_DIR=/app/model PATH=/app/.venv/bin:$PATH
RUN useradd -r guard
USER guard
CMD ["sh", "-c", "uvicorn phi_screen_guard.api:app --host 0.0.0.0 --port ${PORT:-8080}"]
