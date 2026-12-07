"""Relative links in user-facing Markdown must resolve to tracked files."""

from __future__ import annotations

import pathlib
import re

_ROOT = pathlib.Path(__file__).resolve().parents[3]


class TestDocumentationLinks:
    """Relative links in user-facing Markdown must resolve to tracked files."""

    _LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")

    def _documents(self) -> list[pathlib.Path]:
        top = [
            _ROOT / name
            for name in (
                "README.md",
                "README.fa.md",
                "CONTRIBUTING.md",
                "SECURITY.md",
                "PRIVACY.md",
                "NOTICE.md",
            )
        ]
        return [
            *(path for path in top if path.exists()),
            *sorted((_ROOT / "docs").rglob("*.md")),
            *sorted(_ROOT.glob("packages/*/README.md")),
            _ROOT / "extension/README.md",
        ]

    def test_relative_links_resolve(self) -> None:
        broken = []
        checked = 0
        for document in self._documents():
            text = document.read_text(encoding="utf-8")
            # Fenced examples may legitimately show placeholder links.
            text = re.sub(r"```.*?```", "", text, flags=re.S)
            for target in self._LINK.findall(text):
                if re.match(r"[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("#"):
                    continue
                path = target.split("#", 1)[0]
                checked += bool(path)
                if path and not (document.parent / path).resolve().exists():
                    broken.append(f"{document.relative_to(_ROOT).as_posix()} -> {target}")
        assert checked > 50, "the link scanner found too few links to be meaningful"
        assert not broken, "broken relative links:\n" + "\n".join(broken)
