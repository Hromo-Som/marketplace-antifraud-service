FROM python:3.13-slim

ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1
WORKDIR /app
RUN pip install --no-cache-dir uv
COPY pyproject.toml uv.lock ./
COPY . .
RUN uv sync --no-dev --no-install-project && chown -R 1000:1000 /app
USER 1000:1000
EXPOSE 8000
