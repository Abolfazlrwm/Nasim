"""Route registration for the NASIM HTTP API."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nasim_api.routes import (
    air_quality,
    alerts,
    brief,
    chat,
    cities,
    decisions,
    internal,
    meta,
    poetry,
    weather,
)

if TYPE_CHECKING:
    from fastapi import FastAPI

_ALL_MODULES = (cities, weather, air_quality, alerts, decisions, brief, poetry, chat)


def register_routes(app: FastAPI, card_at_root: bool) -> None:
    """Include every router; ``card_at_root`` applies to the meta router."""
    meta.register_meta(app, card_at_root=card_at_root)
    app.include_router(internal.router)
    for module in _ALL_MODULES:
        app.include_router(module.router)
