FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /app
COPY . .
RUN uv sync --extra ui
CMD ["uv", "run", "uvicorn", "docmind.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
