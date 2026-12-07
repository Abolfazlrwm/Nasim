"""Rebuild the Iranian administrative city directory from hash-pinned upstreams."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "packages/core/src/nasim/data"
SOURCES = json.loads((ROOT / "tools/city-sources.json").read_text(encoding="utf-8"))
# Historical NASIM spellings; map only inside the same province.
ALIASES = {
    "قایم شهر": "قائم‌شهر",
    "شهر صدرا": "صدرا",
    "بومهن": "بوماهن",
    "کوت عبداله": "کوت عبدالله",
    "اقبالیه": "اقبالییه",
    "چهارباغ": "چارباغ",
    "چاه بهار": "چابهار",
    "هشتپر (تالش)": "تالش",
    "قاین": "قائن",
    "خورموج": "خرموج",
}


def norm(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text).translate(str.maketrans("يك", "یک"))
    return re.sub(r"[\s\u200c\u200f-]+", "", normalized).casefold()


def source(cache: Path, group: str, path: str) -> Path:
    spec = SOURCES[group]
    dest = cache / spec["commit"] / path
    if not dest.exists():
        url = f"https://raw.githubusercontent.com/{spec['repo']}/{spec['commit']}/{path}"
        with urlopen(url, timeout=40) as response:
            payload = response.read()
        if hashlib.sha256(payload).hexdigest() != spec["files"][path]:
            raise ValueError(f"Unexpected content: {path}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(payload)
    if hashlib.sha256(dest.read_bytes()).hexdigest() != spec["files"][path]:
        raise ValueError(f"Checksum mismatch: {path}")
    return dest


def main(cache: Path) -> None:
    def rows(filename):
        path = source(cache, "divisions", f"dist/json/{filename}.json")
        return json.loads(path.read_text(encoding="utf-8"))

    provinces = {p["id"]: p["name"] for p in rows("provinces")}
    counties = {c["id"]: c["name"] for c in rows("counties")}
    centers = {c["county_id"]: c for c in rows("county-centers")}
    cities = rows("cities-filtered")
    legacy = json.loads((DATA / "cities.json").read_text(encoding="utf-8"))["cities"]
    legacy_lookup = {(norm(c["province_fa"]), norm(c["name_fa"])): c for c in legacy}
    province_en = {norm(c["province_fa"]): c["province_en"] for c in legacy}
    counts = Counter((norm(provinces[c["province_id"]]), norm(c["name"])) for c in cities)
    points = source(cache, "points", "reports/coordinates-imported.csv")
    with points.open(encoding="utf-8-sig", newline="") as stream:
        evidence = list(csv.DictReader(stream))
    point_counts = Counter((norm(p["province_fa"]), norm(p["city_fa"])) for p in evidence)
    points_by_name = {
        (norm(p["province_fa"]), norm(p["city_fa"])): p
        for p in evidence
        if p["confidence"] in {"high", "medium"} and not p["contradicting_sources_km"]
    }
    result = []
    for item in cities:
        province = provinces[item["province_id"]]
        county = counties[item["county_id"]]
        name = item["name"]
        key = norm(province), norm(name)
        historic_name = ALIASES.get(name, name)
        if name == "علی آباد" and county == "علی آباد کتول":
            historic_name = county
        old = legacy_lookup.get((key[0], norm(historic_name))) if counts[key] == 1 else None
        seat = centers.get(item["county_id"], {})
        point = points_by_name.get(key) if counts[key] == point_counts[key] == 1 else None
        lat = lon = origin = point_id = None
        english = ""
        if old:
            lat, lon, english = old["lat"], old["lon"], old["name_en"]
            origin, point_id = "nasim-geonames", old["id"]
        elif seat and norm(seat["center_name"]) == key[1]:
            lat, lon, english = seat["latitude"], seat["longitude"], seat["source_name"]
            origin, point_id = "county-seat-geonames", int(seat["source_feature_id"])
        elif point:
            lat, lon, english = float(point["lat"]), float(point["lng"]), point["city_en"]
            origin, point_id = "matched-geonames", int(point["geonames_id"])
        result.append(
            {
                "id": old["id"] if old else item["id"],
                "admin_id": item["id"],
                "name_fa": name,
                "name_en": english,
                "province_fa": province,
                "province_en": province_en.get(key[0], ""),
                "county_fa": county,
                "alias": old["name_fa"] if old and old["name_fa"] != name else "",
                "lat": lat,
                "lon": lon,
                "coordinate_source": origin,
                "geonames_id": point_id,
            }
        )
    result.sort(key=lambda c: (c["id"] != 112931, c["province_fa"], c["name_fa"], c["admin_id"]))
    if len(cities) != 1481 or len({c["id"] for c in result}) != len(cities):
        raise ValueError("Incomplete or ambiguous directory")
    if not {c["id"] for c in legacy}.issubset({c["id"] for c in result}):
        raise ValueError("Historical favorites would be lost")
    payload = {"year": 1404, "version": "3.1.2", "cities": result}
    (DATA / "iran_directory.json").write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"{len(result)} cities; {sum(c['lat'] is not None for c in result)} located")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    main(parser.parse_args().cache)
