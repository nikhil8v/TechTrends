# One image runs both parts. It starts the dashboard, unless given the pipeline's command.

FROM python:3.14-slim@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0 AS libraries
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-cache

FROM python:3.14-slim@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0
WORKDIR /app
RUN useradd --create-home app
ENV PATH="/app/.venv/bin:$PATH" PYTHONPATH=/app/src PYTHONUNBUFFERED=1
# The libraries are large and rarely change, so they have their own layer.
COPY --from=libraries /app/.venv .venv
COPY .streamlit .streamlit
COPY config config
COPY sql sql
COPY dashboard dashboard
COPY src src
ARG CODE_VERSION=local
ENV CODE_VERSION=$CODE_VERSION
USER app
EXPOSE 8080
CMD ["streamlit", "run", "dashboard/app.py", "--server.port=8080", "--server.headless=true"]
