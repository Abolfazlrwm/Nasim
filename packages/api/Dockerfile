# NASIM API container. Build from the repository root:
#   docker build -f packages/api/Dockerfile -t nasim-api .
#   docker run -p 8000:8000 nasim-api
#
# Workspace projects are installed non-editable, so the final image only
# needs the virtualenv (data files are copied into site-packages).
# Base images are pinned by digest; Dependabot keeps tag and digest current.
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim@sha256:e5b65587bce7de595f299855d7385fe7fca39b8a74baa261ba1b7147afa78e58 AS build

WORKDIR /app

# Pinned dependency resolution first (layer cache), then the sources.
COPY pyproject.toml uv.lock ./
COPY packages ./packages
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.15-slim-bookworm@sha256:498829c717b1e59fc42f0e7865eafe4e04ca0f70a3769d4ae70ba218df54507c

WORKDIR /app
COPY --from=build /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH" \
    NASIM_HOST=0.0.0.0 \
    NASIM_PORT=8000

EXPOSE 8000
CMD ["nasim-api"]
