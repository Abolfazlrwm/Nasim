"""ASGI entry point — ``uvicorn nasim_api.app:app``."""

from nasim_api.main import build_app

app = build_app()
