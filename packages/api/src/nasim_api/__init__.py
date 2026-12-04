"""NASIM HTTP API package (FastAPI)."""

from nasim_api._version import __version__
from nasim_api.main import build_app

__all__ = ["__version__", "build_app"]
