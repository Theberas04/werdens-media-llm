#!/usr/bin/env python3
"""Controle op de Werdens Media LLM-repo zelf.

Deze controle draait in de bouwpijplijn en met de hand
(`python3 scripts/controleer-repo.py`). Hij kijkt naar dingen die een mens bij het
nakijken van een wijziging makkelijk mist: of de gereedschapskast nog heel is, of het
versiebestand klopt, en of er niets in de repo is beland dat daar niet hoort (sleutels,
een echt adres, een token).

Elke fout wordt verzameld; pas aan het eind volgt de uitslag, zodat je in één keer ziet
wat er mis is in plaats van één fout per keer.
"""

from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

WORTEL = pathlib.Path(__file__).resolve().parent.parent
FOUTEN: list[str] = []
GESLAAGD: list[str] = []

# Het echte adres van de live server mag niet in de repo staan; de repo gebruikt overal
# het voorbeeldadres 192.168.1.100. De waarde wordt hier opgebouwd zodat dit script zelf
# niet de enige plek is waar dat adres alsnog opduikt.
VOORBEELD_ADRES = "192.168.1.100"
ECHT_ADRES = "192.168.1." + "235"

# Bestanden die nooit in de repo horen (sleutels, inloggegevens).
VERBODEN_PADEN = {
    "engine/sleutels.json",
    "sleutels.json",
    ".env",
    "config.yaml",
}

# Patronen van echte sleutels. Bewust streng: de repo is openbaar.
SLEUTEL_PATRONEN = [
    (re.compile(r"\bsk-[A-Za-z0-9]{20,}"), "een OpenAI-achtige sleutel"),
    (re.compile(r"\bghp_[A-Za-z0-9]{20,}"), "een GitHub-token"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"), "een GitHub-token"),
    (re.compile(r"\bAIza[A-Za-z0-9_\-]{30,}"), "een Google-sleutel"),
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}"), "een Slack-token"),
    (re.compile(r"\beyJ[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{20,}\."), "een JSON Web Token"),
]


def meld(goed: bool, tekst: str) -> None:
    (GESLAAGD if goed else FOUTEN).append(tekst)


def sporen() -> list[str]:
    """Alle bestanden die git kent. Wat niet in git zit, kan ook niet uitlekken."""
    uitkomst = subprocess.run(
        ["git", "ls-files"], cwd=WORTEL, capture_output=True, text=True, check=False
    )
    if uitkomst.returncode != 0:
        FOUTEN.append("git ls-files werkte niet; is dit wel een git-map?")
        return []
    return [regel for regel in uitkomst.stdout.splitlines() if regel.strip()]


def controleer_gereedschapskast() -> None:
    pad = WORTEL / "engine" / "catalogus.json"
    if not pad.exists():
        meld(False, "engine/catalogus.json ontbreekt")
        return
    try:
        inhoud = json.loads(pad.read_text(encoding="utf-8"))
    except json.JSONDecodeError as fout:
        meld(False, f"engine/catalogus.json is geen geldige JSON: {fout}")
        return

    rijen = inhoud if isinstance(inhoud, list) else inhoud.get("namen", [])
    if not isinstance(rijen, list) or not rijen:
        meld(False, "de gereedschapskast bevat geen rijen")
        return

    families: dict[str, int] = {}
    leeg = 0
    for rij in rijen:
        if not isinstance(rij, dict):
            continue
        familie = str(rij.get("familie", "?"))
        families[familie] = families.get(familie, 0) + 1
        if not str(rij.get("wat", "")).strip():
            leeg += 1

    meld(len(rijen) >= 16000, f"gereedschapskast: {len(rijen)} namen in {len(families)} families")
    if len(rijen) < 16000:
        FOUTEN.append(f"de gereedschapskast is kleiner geworden dan 16000 namen ({len(rijen)})")
    if leeg:
        meld(False, f"{leeg} namen zonder omschrijving in de gereedschapskast")
    else:
        GESLAAGD.append("geen namen zonder omschrijving")
    grootste = sorted(families.items(), key=lambda paar: -paar[1])[:3]
    GESLAAGD.append(
        "grootste families: " + ", ".join(f"{naam} {aantal}" for naam, aantal in grootste)
    )


def controleer_versie() -> None:
    pad = WORTEL / "engine" / "versie.json"
    if not pad.exists():
        meld(False, "engine/versie.json ontbreekt")
        return
    try:
        inhoud = json.loads(pad.read_text(encoding="utf-8"))
    except json.JSONDecodeError as fout:
        meld(False, f"engine/versie.json is geen geldige JSON: {fout}")
        return
    versie = str(inhoud.get("versie", "")).strip()
    datum = str(inhoud.get("datum", "")).strip()
    goed = bool(re.fullmatch(r"\d+\.\d+\.\d+", versie)) and bool(
        re.fullmatch(r"\d{4}-\d{2}-\d{2}", datum)
    )
    meld(goed, f"versiebestand: {versie} van {datum}")
    if not goed:
        FOUTEN.append(
            "engine/versie.json moet een versie als 1.2.3 en een datum als 2026-01-31 bevatten"
        )


def controleer_verboden_bestanden(sporen_lijst: list[str]) -> None:
    gevonden = sorted(VERBODEN_PADEN.intersection(sporen_lijst))
    if gevonden:
        FOUTEN.append("deze bestanden horen niet in de repo: " + ", ".join(gevonden))
    else:
        GESLAAGD.append("geen sleutelbestanden of inloggegevens in de repo")


def controleer_inhoud(sporen_lijst: list[str]) -> None:
    adres_plekken: list[str] = []
    sleutel_plekken: list[str] = []
    for naam in sporen_lijst:
        pad = WORTEL / naam
        if not pad.is_file():
            continue
        try:
            tekst = pad.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if ECHT_ADRES in tekst:
            adres_plekken.append(naam)
        for patroon, omschrijving in SLEUTEL_PATRONEN:
            if patroon.search(tekst):
                sleutel_plekken.append(f"{naam} ({omschrijving})")
                break

    if adres_plekken:
        FOUTEN.append(
            "het echte adres van de server staat in de repo (gebruik "
            f"{VOORBEELD_ADRES}): " + ", ".join(adres_plekken[:5])
        )
    else:
        GESLAAGD.append(f"nergens het echte adres; overal {VOORBEELD_ADRES}")

    if sleutel_plekken:
        FOUTEN.append("er staat een sleutel of token in de repo: " + ", ".join(sleutel_plekken[:5]))
    else:
        GESLAAGD.append("geen sleutels of tokens in de repo gevonden")


def controleer_shellscripts(sporen_lijst: list[str]) -> None:
    scripts = [naam for naam in sporen_lijst if naam.endswith(".sh")]
    if not scripts:
        GESLAAGD.append("geen shellscripts om na te kijken")
        return
    stuk = []
    for naam in scripts:
        uitkomst = subprocess.run(
            ["bash", "-n", naam], cwd=WORTEL, capture_output=True, text=True, check=False
        )
        if uitkomst.returncode != 0:
            stuk.append(f"{naam}: {uitkomst.stderr.strip().splitlines()[:1]}")
    if stuk:
        FOUTEN.append("shellscripts met een taalfout: " + "; ".join(stuk))
    else:
        GESLAAGD.append(f"{len(scripts)} shellscripts zonder taalfout")


def main() -> int:
    sporen_lijst = sporen()
    if not sporen_lijst:
        print("Geen bestanden gevonden om na te kijken.")
        return 1

    controleer_gereedschapskast()
    controleer_versie()
    controleer_verboden_bestanden(sporen_lijst)
    controleer_inhoud(sporen_lijst)
    controleer_shellscripts(sporen_lijst)

    print(f"Nagekeken: {len(sporen_lijst)} bestanden in de repo\n")
    for regel in GESLAAGD:
        print(f"  ok    {regel}")
    for regel in FOUTEN:
        print(f"  FOUT  {regel}")
    print()
    if FOUTEN:
        print(f"{len(FOUTEN)} probleem(en) gevonden.")
        return 1
    print("Alles in orde.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
