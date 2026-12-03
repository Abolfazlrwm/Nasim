#!/usr/bin/env python3
"""Build ``packages/core/src/nasim/data/cities.json`` from the GeoNames dump.

Data flow:
  1. Read ``cities15000.txt`` (GeoNames, CC BY 4.0), keep Iranian populated
     places with population >= MIN_POPULATION.
  2. Deduplicate by normalized ASCII name (GeoNames has some stale double
     entries); keep the row with the largest population, ties by smaller id.
  3. Attach Persian province names (curated, keyed by GeoNames admin1 code)
     and Persian city names (curated mapping below, keyed by normalized ASCII
     name). Coordinates and populations come verbatim from GeoNames.

Usage:
  python3 tools/build_cities.py \
      --geonames /path/to/cities15000.txt \
      --admin1 /path/to/admin1CodesASCII.txt \
      --out packages/core/src/nasim/data/cities.json

The script prints a review table and a summary; unmapped cities are skipped
and listed so the mapping can be extended.
"""

from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path

MIN_POPULATION = 40_000

# Province names, keyed by GeoNames admin1 code (IR.xx).
PROVINCE_FA: dict[str, str] = {
    "IR.01": "آذربایجان غربی",
    "IR.03": "چهارمحال و بختیاری",
    "IR.04": "سیستان و بلوچستان",
    "IR.05": "کهگیلویه و بویراحمد",
    "IR.07": "فارس",
    "IR.08": "گیلان",
    "IR.09": "همدان",
    "IR.10": "ایلام",
    "IR.11": "هرمزگان",
    "IR.13": "کرمانشاه",
    "IR.15": "خوزستان",
    "IR.16": "کردستان",
    "IR.22": "بوشهر",
    "IR.23": "لرستان",
    "IR.24": "مرکزی",
    "IR.25": "سمنان",
    "IR.26": "تهران",
    "IR.28": "اصفهان",
    "IR.29": "کرمان",
    "IR.32": "اردبیل",
    "IR.33": "آذربایجان شرقی",
    "IR.34": "مرکزی",
    "IR.35": "مازندران",
    "IR.36": "زنجان",
    "IR.37": "گلستان",
    "IR.38": "قزوین",
    "IR.39": "قم",
    "IR.40": "یزد",
    "IR.41": "خراسان جنوبی",
    "IR.42": "خراسان رضوی",
    "IR.43": "خراسان شمالی",
    "IR.44": "البرز",
}

PROVINCE_EN_CLEAN: dict[str, str] = {
    "IR.40": "South Khorasan",
    "IR.41": "South Khorasan",
    "IR.43": "North Khorasan",
}

# GeoNames admin1 codes that are stale (pre-2010 province splits or county
# reassignments verified against official Iranian province borders):
# Tabas moved Yazd(40) -> South Khorasan(41) in 2013; Fardis is in Alborz(44).
PROVINCE_OVERRIDES: dict[int, str] = {113659: "IR.41", 6657205: "IR.44"}

# Cities to skip: metro districts / railway stations / stale-duplicate entries.
SKIP_NAMES: set[str] = {
    "tajrish",
    "baghestan",
    "andisheh",
    "shahrejadideandisheh",
    "shahrakepardisan",
    "meshkindasht",
    "sabbashahr",
    "salehieh",
    "chahardangeh",
    "hasanabad",
    "istgaherahahanegarmsar",
    "rehnan",
    "mahdasht",
}

# Curated Persian city names, keyed by normalized GeoNames ASCII name.
FA_NAMES: dict[str, str] = {
    "tehran": "تهران",
    "mashhad": "مشهد",
    "isfahan": "اصفهان",
    "karaj": "کرج",
    "tabriz": "تبریز",
    "shiraz": "شیراز",
    "qom": "قم",
    "ahvaz": "اهواز",
    "kermanshah": "کرمانشاه",
    "rasht": "رشت",
    "kerman": "کرمان",
    "orumiyeh": "ارومیه",
    "zahedan": "زاهدان",
    "hamadan": "همدان",
    "arak": "اراک",
    "yazd": "یزد",
    "eslamshahr": "اسلامشهر",
    "ardabil": "اردبیل",
    "zanjan": "زنجان",
    "bandarabbas": "بندرعباس",
    "sanandaj": "سنندج",
    "qazvin": "قزوین",
    "khorramshahr": "خرمشهر",
    "khorramabad": "خرم‌آباد",
    "shahriar": "شهریار",
    "qods": "قدس",
    "kashan": "کاشان",
    "khomeynishahr": "خمینی‌شهر",
    "dezful": "دزفول",
    "maragheh": "مراغه",
    "sari": "ساری",
    "borujerd": "بروجرد",
    "qarchak": "قرچک",
    "golestan": "گلستان",
    "amol": "آمل",
    "pakdasht": "پاکدشت",
    "najafabad": "نجف‌آباد",
    "abadan": "آبادان",
    "varamin": "ورامین",
    "neyshabur": "نیشابور",
    "saveh": "ساوه",
    "nazarabad": "نظرآباد",
    "qaemshahr": "قائم‌شهر",
    "babol": "بابل",
    "nasimshahr": "نسیم‌شهر",
    "sirjan": "سیرجان",
    "khuy": "خوی",
    "birjand": "بیرجند",
    "bukan": "بوکان",
    "bojnurd": "بجنورد",
    "fardis": "فردیس",
    "shahinshahr": "شاهین‌شهر",
    "malayer": "ملایر",
    "piranshahr": "پیرانشهر",
    "mahabad": "مهاباد",
    "bushehr": "بوشهر",
    "saqqez": "سقز",
    "shahrud": "شاهرود",
    "bandaremahshahr": "بندر ماهشهر",
    "gonbadekavus": "گنبد کاووس",
    "marvdasht": "مرودشت",
    "rafsanjan": "رفسنجان",
    "kamalshahr": "کمال‌شهر",
    "jahrom": "جهرم",
    "ilam": "ایلام",
    "torbateheydariyeh": "تربت حیدریه",
    "marivan": "مریوان",
    "andimeshk": "اندیمشک",
    "shahreza": "شهرضا",
    "miandoab": "میاندوآب",
    "kashmar": "کاشمر",
    "iranshahr": "ایرانشهر",
    "jiroft": "جیرفت",
    "shahrekord": "شهرکرد",
    "semnan": "سمنان",
    "marand": "مرند",
    "behbahan": "بهبهان",
    "zabol": "زابل",
    "dorud": "دورود",
    "mohammadshahr": "محمدشهر",
    "izeh": "ایذه",
    "bandareanzali": "بندر انزلی",
    "pardis": "پردیس",
    "kazerun": "کازرون",
    "quchan": "قوچان",
    "borazjan": "برازجان",
    "baneh": "بانه",
    "chalus": "چالوس",
    "baharestan": "بهارستان",
    "mianeh": "میانه",
    "robatkarim": "رباط‌کریم",
    "parsabad": "پارس‌آباد",
    "shushtar": "شوشتر",
    "lahijan": "لاهیجان",
    "ahar": "اهر",
    "masjedsoleyman": "مسجدسلیمان",
    "torbatejam": "تربت جام",
    "bam": "بم",
    "fasa": "فسا",
    "minab": "میناب",
    "parand": "پرند",
    "yasuj": "یاسوج",
    "dogonbadan": "دوگنبدان",
    "behshahr": "بهشهر",
    "meshginshahr": "مشگین‌شهر",
    "eslamabadegharb": "اسلام‌آباد غرب",
    "mohammadiyeh": "محمدیه",
    "alvand": "الوند",
    "aligudarz": "الیگودرز",
    "kuhdasht": "کوهدشت",
    "fuladshahr": "فولادشهر",
    "qorveh": "قروه",
    "bonab": "بناب",
    "mehestan": "مهستان",
    "shirvan": "شیروان",
    "sahand": "سهند",
    "salmas": "سلماس",
    "naqadeh": "نقده",
    "langarud": "لنگرود",
    "bumahen": "بوماهن",
    "bandareemamkhomeyni": "بندر امام خمینی",
    "khomeyn": "خمین",
    "shush": "شوش",
    "nahavand": "نهاوند",
    "ramhormoz": "رامهرمز",
    "takestan": "تاکستان",
    "darab": "داراب",
    "abhar": "ابهر",
    "khash": "خاش",
    "mobarakeh": "مبارکه",
    "damghan": "دامغان",
    "omidiyeh": "امیدیه",
    "nurabad": "نورآباد",
    "firuzabad": "فیروزآباد",
    "aranbidgol": "آران و بیدگل",
    "baqershahr": "باقرشهر",
    "lar": "لار",
    "neka": "نکا",
    "bandarekangan": "بندر کنگان",
    "abyek": "آبیک",
    "saravan": "سراوان",
    "esfarayen": "اسفراین",
    "abadeh": "آباده",
    "zarand": "زرند",
    "golpayegan": "گلپایگان",
    "ardakan": "اردکان",
    "harsin": "هرسین",
    "kamyaran": "کامیاران",
    "borujen": "بروجن",
    "dehdasht": "دهدشت",
    "malard": "ملارد",
    "kuteabdollah": "کوت عبدالله",
    "zarrinshahr": "زرین‌شهر",
    "asadabad": "اسدآباد",
    "hashtgerd": "هشتگرد",
    "eqbaliyeh": "اقبالییه",
    "javanrud": "جوانرود",
    "bandaretorkaman": "بندر ترکمن",
    "chenaran": "چناران",
    "pishva": "پیشوا",
    "aliabadekatul": "علی‌آباد کتول",
    "bandaregenaveh": "بندر گناوه",
    "kahnuj": "کهنوج",
    "meybod": "میبد",
    "shahrebabak": "شهر بابک",
    "takab": "تکاب",
    "susangerd": "سوسنگرد",
    "kangavar": "کنگاور",
    "khalkhal": "خلخال",
    "oshnaviyeh": "اشنویه",
    "khorramdarreh": "خرمدره",
    "tuyserkan": "تویسرکان",
    "bijar": "بیجار",
    "tabas": "طبس",
    "azna": "ازنا",
    "chabahar": "چابهار",
    "sowmeehsara": "صومعه‌سرا",
    "maku": "ماکو",
    "sarakhs": "سرخس",
    "sardasht": "سردشت",
    "dehloran": "دهلران",
    "neyriz": "نی‌ریز",
    "sarpolezahab": "سرپل ذهاب",
    "bafq": "بافق",
    "hashtpar": "تالش",
    "sarab": "سراب",
    "astanehyeashrafiyeh": "آستانه اشرفیه",
    "azarshahr": "آذرشهر",
    "eqlid": "اقلید",
    "sonqor": "سنقر",
    "natanz": "نطنز",
    "gorgan": "گرگان",
    "sabzevar": "سبزوار",
    "shahresadra": "صدرا",
    "chaharbagh": "چارباغ",
    "garmsar": "گرمسار",
    "babolsar": "بابلسر",
    "azadshahr": "آزادشهر",
    "rudsar": "رودسر",
    "gonabad": "گناباد",
    "konarak": "کنارک",
    "mahallat": "محلات",
    "qaen": "قائن",
    "poldasht": "پلدشت",
    "shadegan": "شادگان",
    "shahindezh": "شاهین‌دژ",
    "khurmuj": "خرموج",
    "lordegan": "لردگان",
    "ravar": "راور",
    "nowshahr": "نوشهر",
}


def norm_ascii(name: str) -> str:
    """Normalize a GeoNames ASCII name to a lookup key (letters only, lower)."""
    text = unicodedata.normalize("NFKD", name)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return "".join(ch for ch in text.lower() if ch.isalpha())


def load_admin1_names(path: Path) -> dict[str, str]:
    """admin1 code -> English name (from admin1CodesASCII.txt)."""
    mapping: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        fields = line.split("\t")
        if fields and fields[0].startswith("IR."):
            mapping[fields[0]] = fields[2]
    return mapping


def load_iranian_cities(path: Path) -> list[dict[str, object]]:
    """Parse cities15000.txt rows for Iran, population >= MIN_POPULATION."""
    cities: list[dict[str, object]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        fields = line.split("\t")
        if len(fields) < 15:
            continue
        (
            geonameid,
            _name,
            ascii_name,
            _alt,
            lat,
            lon,
            _fclass,
            fcode,
            country,
            _cc2,
            admin1,
            _admin2,
            _admin3,
            _admin4,
            population,
        ) = fields[:15]
        if country != "IR" or not fcode.startswith("PPL"):
            continue
        if int(population) < MIN_POPULATION:
            continue
        cities.append(
            {
                "id": int(geonameid),
                "ascii": ascii_name,
                "lat": float(lat),
                "lon": float(lon),
                # cities15000 rows carry the bare numeric admin1 code; the
                # admin1CodesASCII.txt and PROVINCE_FA keys are prefixed "IR.".
                "admin1": f"IR.{admin1}",
                "population": int(population),
            }
        )
    return cities


def deduplicate(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    """Keep the highest-population row per ASCII name (ties: smaller id).

    ``nurabad`` is a legitimate name shared by two different cities
    (Lorestan and Fars), so province is part of the key for it.
    """
    groups: dict[str, list[dict[str, object]]] = {}
    for row in rows:
        key = norm_ascii(str(row["ascii"]))
        if key == "nurabad":
            key = f"{key}@{row['admin1']}"
        groups.setdefault(key, []).append(row)

    result: list[dict[str, object]] = []
    for key, group in groups.items():
        if key.split("@")[0] in SKIP_NAMES:
            continue
        best = max(group, key=lambda r: (int(r["population"]), -int(r["id"])))
        best = dict(best)
        best["key"] = key
        result.append(best)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--geonames", type=Path, required=True)
    parser.add_argument("--admin1", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    admin1_names = load_admin1_names(args.admin1)
    rows = deduplicate(load_iranian_cities(args.geonames))
    rows.sort(key=lambda r: (-int(r["population"]), int(r["id"])))

    output: list[dict[str, object]] = []
    unmapped: list[str] = []
    for row in rows:
        key = str(row["key"])
        name_fa = FA_NAMES.get(key.split("@")[0])
        if name_fa is None:
            unmapped.append(f"{row['ascii']} ({row['population']})")
            continue
        admin1 = PROVINCE_OVERRIDES.get(int(row["id"]), str(row["admin1"]))
        if admin1 not in PROVINCE_FA:
            unmapped.append(f"{row['ascii']} [province {admin1}]")
            continue
        province_en = PROVINCE_EN_CLEAN.get(admin1, admin1_names.get(admin1, admin1))
        output.append(
            {
                "id": int(row["id"]),
                "name_fa": name_fa,
                "name_en": str(row["ascii"]),
                "province_fa": PROVINCE_FA[admin1],
                "province_en": province_en,
                "lat": float(row["lat"]),
                "lon": float(row["lon"]),
                "population": int(row["population"]),
            }
        )

    payload = {
        "meta": {
            "name": "nasim cities dataset",
            "version": 1,
            "source": "GeoNames cities15000 dump (download.geonames.org)",
            "license": "CC BY 4.0",
            "coords_and_population_source": "GeoNames (geonameid kept as id)",
            "persian_names": "curated by the NASIM project",
            "min_population": MIN_POPULATION,
        },
        "cities": output,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print(f"cities written: {len(output)} -> {args.out}")
    print(f"provinces covered: {len({c['province_fa'] for c in output})}/31")
    if unmapped:
        print("unmapped (skipped):")
        for name in unmapped:
            print("  -", name)
    print("review table (first 10):")
    for city in output[:10]:
        print(
            f"  {city['name_fa']} | {city['name_en']} | {city['province_fa']}"
            f" | {city['population']}"
        )


if __name__ == "__main__":
    main()
