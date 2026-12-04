"""Build the bundled Hafez dataset for NASIM from the downloaded source JSON.

Input : /tmp/hafez-staging/kavehbc-hafez.json  (495 ghazals, MIT repo
        kavehbc/hafez; transcription chain: mahmoud-eskandari/HafezFaalDatabase)
Output: packages/core/src/nasim/data/hafez.json  (NASIM schema v1)

The literary texts are public domain (Hafez, 14th century); the source
repos are credited in the file metadata, NOTICE.md and ATTRIBUTION.md.

Run:  python scripts/build_hafez_dataset.py
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

SOURCE = Path("/tmp/hafez-staging/kavehbc-hafez.json")
OUT = Path(__file__).resolve().parent.parent / "packages/core/src/nasim/data/hafez.json"

_MULTI_SPACE = re.compile(r"[ \t\u00a0]{2,}")
_ALLOWED_EXTRA = set(".,!؟?()")


def clean_line(line: str) -> str:
    """Trim, collapse spaces, drop stray controls; keep the text faithful."""
    line = line.strip().replace("\u00a0", " ")
    line = _MULTI_SPACE.sub(" ", line)
    line = line.replace(" ,", ",").replace(" .", ".")
    return line


def main() -> None:
    records = json.loads(SOURCE.read_text(encoding="utf-8"))
    assert len(records) == 495, f"expected 495 ghazals, got {len(records)}"

    poems: list[dict] = []
    total_couplets = 0
    seen_first_hemistichs: set[str] = set()

    for rec in records:
        lines = [clean_line(ln) for ln in rec["poem"]]
        assert len(lines) % 2 == 0, f"ghazal {rec['id']}: odd line count"
        assert all(lines), f"ghazal {rec['id']}: empty line"
        couplets = [[lines[i], lines[i + 1]] for i in range(0, len(lines), 2)]
        first = couplets[0][0]
        assert first not in seen_first_hemistichs, f"duplicate matla': {first[:40]}"
        seen_first_hemistichs.add(first)
        total_couplets += len(couplets)
        poems.append({"id": rec["id"], "couplets": couplets})

    dataset = {
        "schema_version": 1,
        "description": "غزل‌های دیوان حافظ (۴۹۵ غزل) — متن‌ها مالکیت عمومی (حافظ، قرن هشتم هجری)",
        "source": {
            "work": "Divan of Hafez (public domain literary work)",
            "transcription_chain": [
                {
                    "repo": "mahmoud-eskandari/HafezFaalDatabase",
                    "license": "GPL-3.0",
                    "role": "digital transcription of the couplets",
                },
                {
                    "repo": "kavehbc/hafez",
                    "license": "MIT",
                    "url": "https://github.com/kavehbc/hafez",
                    "role": "structured republication used as the source of this file",
                },
            ],
            "fetched": date.today().isoformat(),
            "note": (
                "The poem texts themselves are public domain; attribution is kept "
                "out of respect for the transcription chain. Interpretation texts "
                "from the source repos are NOT included — NASIM ships its own "
                "original interpretation layer."
            ),
        },
        "poems": poems,
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(dataset, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    size_kb = OUT.stat().st_size / 1024
    print(f"written {OUT} ({size_kb:,.0f} KB)")
    print(f"ghazals: {len(poems)}, couplets: {total_couplets}")


if __name__ == "__main__":
    main()
