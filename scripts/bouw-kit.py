#!/usr/bin/env python3
"""Bouwt de Windows-kit van de Werdens Media LLM als ZIP.

De kit bevat precies wat je op een Windows-pc nodig hebt: de engine, de twee hulplagen
(werkruimte en media), de scripts voor Windows, Proxmox en het trainen, het logo, de
voorbeeldinstellingen en de uitleg. De documentatiemap met filmpjes en schermafbeeldingen
blijft eruit, want die is alleen voor de repo zelf.

Gebruik: python3 scripts/bouw-kit.py [doel.zip]
"""

from __future__ import annotations

import pathlib
import sys
import zipfile

WORTEL = pathlib.Path(__file__).resolve().parent.parent
NAAM = "WerdensMediaLLM-Windows"

# Wat er los in de kit komt te staan.
LOSSE_BESTANDEN = [
    "engine/wllm.py",
    "engine/catalogus.json",
    "engine/versie.json",
    "config.example.env",
    "README.md",
]

# Wat er helemaal in komt (mappen worden uitgelezen, zonder rommel).
MAPPEN = ["media", "workspace", "deploy", "assets"]

# Wat er nooit in hoort.
OVERGESLAGEN = {"__pycache__", ".git", ".github", "docs", "models", "blobs", "manifests"}

# Deze bestanden moeten er in elk geval in zitten, anders is de kit onbruikbaar.
VERPLICHT = [
    "engine/wllm.py",
    "engine/catalogus.json",
    "engine/versie.json",
    "deploy/windows/start-werdens-media-llm.ps1",
    "deploy/windows/start-werdens-media-llm.bat",
    "deploy/windows/setup.py",
    "deploy/windows/controleer-update.ps1",
    "LEES-MIJ-WINDOWS.md",
    "README.md",
]


def verzamel() -> list[pathlib.Path]:
    """Alle bestanden voor de kit, als paden ten opzichte van de repo."""
    uit: list[pathlib.Path] = []

    for naam in LOSSE_BESTANDEN:
        pad = WORTEL / naam
        if not pad.is_file():
            raise SystemExit(f"De kit mist een bestand: {naam}")
        uit.append(pathlib.Path(naam))

    for mapnaam in MAPPEN:
        basis = WORTEL / mapnaam
        if not basis.is_dir():
            raise SystemExit(f"De kit mist een map: {mapnaam}")
        for pad in sorted(basis.rglob("*")):
            if not pad.is_file():
                continue
            if pad.is_symlink():
                continue
            delen = pad.relative_to(WORTEL).parts
            if OVERGESLAGEN.intersection(delen):
                continue
            if pad.suffix in {".pyc", ".pyo"}:
                continue
            uit.append(pathlib.Path(*delen))

    return uit


def bouw(doel: pathlib.Path) -> int:
    bestanden = verzamel()
    with zipfile.ZipFile(doel, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as pakket:
        for pad in bestanden:
            boog = f"{NAAM}/{pad.as_posix()}"
            pakket.write(WORTEL / pad, boog)
            if pad.as_posix() == "deploy/windows/README.md":
                pakket.write(WORTEL / pad, f"{NAAM}/LEES-MIJ-WINDOWS.md")

    with zipfile.ZipFile(doel) as pakket:
        beschadigd = pakket.testzip()
        if beschadigd:
            raise SystemExit(f"De kit is beschadigd bij {beschadigd}")
        namen = pakket.namelist()

    ontbreekt = [deel for deel in VERPLICHT if not any(n.endswith(deel) for n in namen)]
    if ontbreekt:
        raise SystemExit("De kit mist: " + ", ".join(ontbreekt))
    if any("__pycache__" in naam for naam in namen):
        raise SystemExit("Er zit rommel (__pycache__) in de kit")

    grootte = doel.stat().st_size
    print(f"Kit gebouwd: {doel.name}")
    print(f"  bestanden: {len(namen)}")
    print(f"  grootte:   {grootte / 1024 / 1024:.1f} MB")
    mappen = sorted({n.split("/")[1] for n in namen if n.count("/") >= 2})
    print(f"  mappen:    {', '.join(mappen)}")
    return 0


def main() -> int:
    doel = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else WORTEL / f"{NAAM}.zip"
    return bouw(doel)


if __name__ == "__main__":
    sys.exit(main())
