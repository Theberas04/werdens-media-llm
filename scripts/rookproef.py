#!/usr/bin/env python3
"""Rookproef: laat de engine echt antwoorden en kijk of het klopt.

Deze proef start geen engine; hij gaat ervan uit dat er één draait en stelt hem de
vragen die niets met een model te maken hebben: welk versienummer hij heeft, hoeveel
namen er in zijn gereedschapskast staan en welke soorten gereedschap hij kent. Zo weet
je binnen een paar seconden dat de engine heel is, ook op een machine zonder
taalmodel.

Gebruik: python3 scripts/rookproef.py [adres]
"""

from __future__ import annotations

import json
import pathlib
import sys
import urllib.error
import urllib.request

WORTEL = pathlib.Path(__file__).resolve().parent.parent


def haal(basis: str, pad: str) -> dict:
    with urllib.request.urlopen(f"{basis}{pad}", timeout=30) as antwoord:
        return json.load(antwoord)


def lees(pad: str):
    return json.loads((WORTEL / pad).read_text(encoding="utf-8"))


def main() -> int:
    basis = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:11434").rstrip("/")
    fouten: list[str] = []

    try:
        versie = haal(basis, "/api/versie")
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as fout:
        print(f"  FOUT  de engine antwoordde niet op /api/versie: {fout}")
        return 1

    bestand = lees("engine/versie.json")
    print(f"  versie: engine {versie.get('huidig')} | bestand {bestand.get('versie')}")
    if versie.get("ok") is not True:
        fouten.append("de engine meldt geen ok")
    if versie.get("huidig") != bestand.get("versie"):
        fouten.append("de engine en engine/versie.json lopen uiteen")

    kast = haal(basis, "/api/catalogus")
    rijen = lees("engine/catalogus.json")
    print(f"  gereedschapskast: engine {kast.get('aantal')} | bestand {len(rijen)}")
    if kast.get("aantal") != len(rijen):
        fouten.append("de engine telt een ander aantal namen dan engine/catalogus.json")

    gereedschap = haal(basis, "/api/gereedschap")
    soorten = gereedschap.get("soorten") or {}
    print(f"  soorten gereedschap: {len(soorten)} (catalogus {gereedschap.get('catalogus')})")
    if gereedschap.get("aan") is not True:
        fouten.append("het gereedschap staat uit")
    if len(soorten) < 300:
        fouten.append(f"er zijn maar {len(soorten)} soorten gereedschap over")
    if gereedschap.get("catalogus") != len(rijen):
        fouten.append("de gereedschapslijst telt een andere catalogus dan het bestand")

    print()
    for fout in fouten:
        print(f"  FOUT  {fout}")
    if fouten:
        print(f"{len(fouten)} probleem(en) in de rookproef.")
        return 1
    print("De rookproef is geslaagd.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
