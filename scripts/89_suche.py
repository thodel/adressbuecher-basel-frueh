"""89_suche.py — Startseite mit Suche über alle Bände und Eintragsseiten (scripts/site_search.py).

    python scripts/90_site.py && python scripts/89_suche.py --out _site

Liest data/csv/04_entries.csv (Spalten wie COLS in scripts/90_site.py; 1841 und 1850 aus adressbuecher-basel
übernommen), die Bände aus config/volumes.json und die gedruckten Seitenzahlen aus data/csv/03_page_status.csv.
Die bisherige Seite aus site/ (Suchen und Blättern) liegt im Korrekturmodus unter korrektur/, mit den Seitenbildern
in korrektur/img/; darauf zeigt auch der Link «Seitenbild» der Eintragsseite. Koordinaten gibt es (noch) keine.
"""
from __future__ import annotations

import argparse
import csv
import importlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import site_nav  # noqa: E402
import site_search  # noqa: E402

S = importlib.import_module("90_site")
ROOT = S.ROOT
REPO = "https://github.com/thodel/adressbuecher-basel-frueh"

CITY = {
    "key": "basel-frueh", "name": "Basel", "span": "1789–1850", "lang": "de",
    "title": "Frühe Basler Adressbücher 1789–1850",
    "lead": "Handelsleute, Häuser und Einwohner aus den Handlungs-Schemata, Häuserverzeichnissen und Adressbüchern der "
            "Stadt Basel 1789–1850, maschinell gelesen und in Felder zerlegt. Gesucht wird über alle Bände.",
    "tagline": "Adressbücher · Einwohner · Häuser · Berufe",
    "repo": REPO, "center": [47.5596, 7.5886],
    # Korrekturmodus = die bisherige Seite (Zustand im #-Teil); die Feldsuche filtert auf genau diesen Eintrag
    "korr": "korrektur/#v=search&band={vol}&f=entry_id~eq~{id}",
    "nav": [["methoden.html", "Methode und Vorbehalte"]],
    "note": "Quellen: Staatsarchiv Basel-Stadt, Digitaler Lesesaal (gemeinfrei). Gelesen mit qwen3.8 (Universität Bern) "
            "und Google Gemini; 1841 und 1850 aus adressbuecher-basel übernommen. Lesefehler sind möglich – vor dem "
            "Zitieren am Seitenbild prüfen.",
    "page_note": "Seitenbilder: Staatsarchiv Basel-Stadt (gemeinfrei), verkleinert. «Seite» ist die gedruckte Seite, sonst die PDF-Seite.",
}
LABELS = {  # wie LABEL in site/app.js
    "entry_id": "Kennung", "volume": "Band", "page": "PDF-Seite", "printed_page": "gedruckte Seite", "section": "Abschnitt",
    "line_from": "Zeile von", "line_to": "Zeile bis", "kind": "Art", "heading": "Rubrik", "place": "Ort",
    "surname": "Nachname", "forename": "Vorname", "title": "Anrede/Titel", "occupation": "Beruf / Gewerbe",
    "address": "Adresse", "quarter": "Quartier", "street": "Gasse", "house_no": "Hausnummer", "house_name": "Hausname",
    "origin": "Herkunft", "birth_year": "Geburtsjahr", "household": "Haushalt", "note": "Vermerk",
    "continues": "Seitenwechsel", "text": "Wortlaut", "doubt": "Zweite Lesung weicht ab bei",
    "doubt_detail": "Abweichungen (1. → 2. Lesung)", "reader": "Gelesen mit", "run": "Lauf",
}
# schon als Feld des Eintrags gezeigt (oder Verweis auf das Seitenbild)
CORE = {"entry_id", "volume", "printed_page", "section", "surname", "forename", "title", "occupation", "street",
        "house_no", "quarter", "origin", "heading", "text", "page_image"}


def street_of(e: dict) -> str:
    """Gasse, sonst die Adresse, wenn sie einen Namen trägt (nicht nur die Hausnummer wie 1850 «1314»)."""
    if e["street"].strip():
        return e["street"].strip()
    a = e["address"].strip(" .")
    return a if any(len(w) >= 4 for w in re.findall(r"[^\W\d_]+", a)) else ""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    cfg = sorted(json.loads((ROOT / "config/volumes.json").read_text(encoding="utf-8"))["volumes"],
                 key=lambda v: (int(v["year"]), v["volume"]))
    vols = {v["volume"]: v for v in cfg}
    CITY["volumes"] = {v["volume"]: v["short"] for v in cfg}
    parts: dict[str, str] = {}
    for v in cfg:
        for s in v["sections"]:
            parts.setdefault(s["section"], s["label"])
    CITY["parts"] = parts
    printed = {(r["volume"], r["page"]): r["printed_page"]
               for r in csv.DictReader((ROOT / "data/csv/03_page_status.csv").open(encoding="utf-8")) if r["printed_page"]}

    with (ROOT / "data/csv/04_entries.csv").open(encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        entries = list(rd)
        cols = S.COLS + site_nav.extra_columns(entries, rd.fieldnames, S.COLS)

    recs, seen = [], {}
    for e in entries:
        v = vols.get(e["volume"])
        if not v:
            continue
        img = e.get("page_image", "")
        # 1841/1850 (aus adressbuecher-basel) tragen einige Kennungen doppelt, für verschiedene Einträge: der zweite
        # bekommt «#2» (die Korrektur-Links von site_search lassen den Zusatz weg, der Korrekturmodus zeigt dann beide)
        n = seen[e["entry_id"]] = seen.get(e["entry_id"], 0) + 1
        recs.append({
            "id": e["entry_id"] if n == 1 else f"{e['entry_id']}#{n}", "vol": e["volume"], "year": int(v["year"]), "part": e["section"],
            "name": e["surname"], "forename": e["forename"], "title": e["title"], "occupation": e["occupation"],
            "street": street_of(e), "no": e["house_no"], "area": e["quarter"], "origin": e["origin"],
            "heading": e["heading"], "text": e["text"],
            "page": e["printed_page"] or printed.get((e["volume"], e["page"])) or e["page"],
            "page_url": f"korrektur/{img}" if img else "",  # site/img/ liegt nur unter korrektur/ (nicht doppelt)
            "fields": [(c, e.get(c, "")) for c in cols if c not in CORE],
        })
    site_search.build(args.out, city=CITY, records=recs, labels={**site_nav.LABELS["de"], **LABELS})


if __name__ == "__main__":
    main()
