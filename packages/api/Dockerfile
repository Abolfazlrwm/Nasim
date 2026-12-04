# NASIM API container. Build from the repository root:
#   docker build -f packages/api/Dockerfile -t nasim-api .
#   docker run -p 8000:8000 nasim-api
#
# Workspace projects are installed non-editable, so the final image only
# needs the virtualenv (data files are copied into site-packages).
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS build

WORKDIR /app

# Pinned dependency resolution first (layer cache), then the sources.
COPY pyproject.toml uv.lock ./
COPY packages ./packages
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.12-slim-bookworm

WORKDIR /app
COPY --from=build /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH" \
    NASIM_HOST=0.0.0.0 \
    NASIM_PORT=8000

EXPOSE 8000
CMD ["nasim-api"]
