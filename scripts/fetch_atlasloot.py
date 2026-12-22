"""Descarga las tablas de botín de WotLK (por jefe y dificultad) de AtlasLootClassic.

Rellena lo que el dataset principal no trae (Ulduar, Trial of the Crusader, Icecrown Citadel,
Vault of Archavon, Ruby Sanctum...) y distingue mazmorra normal de heroica. La revisión
y el checksum están fijados en data/sources.lock.json."""
from pathlib import Path

from sources import download

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "raw_atlasloot_wrath.lua"


def main():
    download("raw_atlasloot_wrath.lua", OUT)


if __name__ == "__main__":
    main()
