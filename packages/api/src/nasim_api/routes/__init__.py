"""Route registration for the NASIM HTTP API."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nasim_api.routes import (
    air_quality,
    brief,
    cities,
    decisions,
    meta,
    poetry,
    weather,
)

if TYPE_CHECKING:
    from fastapi import FastAPI

_ALL_MODULES = (meta, cities, weather, air_quality, decisions, brief, poetry)


def register_routes(app: FastAPI) -> None:
    """Include every router onto the app."""
    for module in _ALL_MODULES:
        app.include_router(module.router)
