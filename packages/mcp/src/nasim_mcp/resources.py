"""MCP resources: project info, attributions and the ghazal library."""

from __future__ import annotations

from importlib import resources
from typing import TYPE_CHECKING

from nasim_mcp.context import poetry_repository

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

_ABOUT = """# NASIM (نسیم)

NASIM a Persian-first open-source toolkit for people and AI:
Iranian cities with fuzzy Persian search, live weather and US-EPA air
quality (Open-Meteo), a transparent rule-based decision engine
(should_i / what_to_wear), an exact dependency-free Jalali calendar,
and the full Hafez ghazals — with deterministic fal, couplet-level
Persian search and weather→poem matching.

Everything user-facing is in Persian; every output carries honest
labels (model estimates, not measurements) and disclaimers.

Version 0.4.0 — MIT licensed, fully open source.
Repo: https://github.com/Abolfazlrwm/Nasim
Maintainer: Abolfazl Ranjbaran (abolfazlranjbaran.dev@gmail.com)
"""


def _bundled_text(package: str, filename: str) -> str:
    return resources.files(package).joinpath(filename).read_text(encoding="utf-8")


def register(server: MCPServer) -> None:
    @server.resource(
        "nasim://about",
        name="about",
        description="معرفی پروژه‌ی نسیم: قابلیت‌ها، مجوز و مخزن.",
        mime_type="text/markdown",
    )
    def about() -> str:
        return _ABOUT

    @server.resource(
        "nasim://cities/attribution",
        name="cities-attribution",
        description="منشأ داده‌ی شهرها و مجوزهای آن (GeoNames، CC BY 4.0).",
        mime_type="text/markdown",
    )
    def cities_attribution() -> str:
        return _bundled_text("nasim", "data/ATTRIBUTION.md")

    @server.resource(
        "nasim://poetry/dataset-info",
        name="poetry-dataset-info",
        description="منشأ و مجوز دیتاست حافظ و توضیح صادقانه‌ی آن (ADR 0007).",
        mime_type="text/markdown",
    )
    def poetry_dataset_info() -> str:
        repo = poetry_repository()
        info = repo.source_info
        return (
            f"# Hafez dataset\n\n- {len(repo)} ghazals / {repo.total_couplets()} couplets\n"
            f"- Work: {info['work']}\n- Fetched: {info['fetched']}\n\n"
            f"{info['note']}\n\nSee docs/decisions/0007-hafez-dataset-licensing.md "
            "in the repository for the full licensing analysis."
        )

    @server.resource(
        "nasim://poetry/ghazal/{number}",
        name="ghazal",
        description="متن کامل یک غزل حافظ با شماره‌ی غزل (۱ تا ۴۹۵).",
        mime_type="text/plain",
    )
    def ghazal(number: int) -> str:
        repo = poetry_repository()
        try:
            poem = repo.get(number)
        except KeyError as error:
            raise ValueError(
                f"غزل شماره‌ی {number} وجود ندارد؛ دیوان باندل‌شده {len(repo)} غزل دارد."
            ) from error
        header = f"غزل {poem.id} — {poem.matla_fa}\n\n"
        return header + "\n".join(f"{first} / {second}" for first, second in poem.couplets)
