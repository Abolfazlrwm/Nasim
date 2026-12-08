"""Shipped browser code never turns strings into markup or code.

Every view is built with ``createElement``/``textContent``; API data, city
names and model answers therefore cannot inject HTML or script (DOM XSS).
This contract keeps the HTML-parsing sinks out of the code we ship.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WEB_ROOTS = [
    ROOT / "packages" / "api" / "src" / "nasim_api" / "frontend",
    ROOT / "packages" / "client-js",
    ROOT / "extension",
]
SINKS = re.compile(
    r"\.(?:innerHTML|outerHTML)\s*=|insertAdjacentHTML|document\.write|"
    r"\beval\s*\(|new\s+Function\s*\(|createContextualFragment"
)


def shipped_sources() -> list[Path]:
    files: list[Path] = []
    for root in WEB_ROOTS:
        for pattern in ("*.js", "*.mjs", "*.html"):
            files.extend(path for path in root.rglob(pattern) if "node_modules" not in path.parts)
    return sorted(files)


class WebSinkTest(unittest.TestCase):
    def test_the_scan_sees_the_shipped_code(self) -> None:
        names = {path.name for path in shipped_sources()}
        self.assertIn("app.js", names)
        self.assertIn("chat.js", names)

    def test_no_html_or_code_sinks(self) -> None:
        offenders = []
        for path in shipped_sources():
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if SINKS.search(line):
                    offenders.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()}")
        self.assertEqual(offenders, [], "use createElement/textContent instead")

    def test_the_pattern_catches_the_usual_sinks(self) -> None:
        for line in (
            "node.innerHTML = value;",
            "el.outerHTML= x",
            "box.insertAdjacentHTML('beforeend', html)",
            "document.write(x)",
            "eval(code)",
            "new Function('return 1')",
        ):
            with self.subTest(line=line):
                self.assertRegex(line, SINKS)
        self.assertNotRegex("node.textContent = value;", SINKS)


if __name__ == "__main__":
    unittest.main()
