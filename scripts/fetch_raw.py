"""Descarga los datos crudos ignorados que necesita el pipeline.

Incluye los objetos y zonas base, las tablas de AtlasLoot y la base del planificador
de equipo de Wowhead. Las escrituras son atómicas para no dejar archivos a medias.

Uso: python scripts/fetch_raw.py
"""
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
BASE_ITEMS = "https://raw.githubusercontent.com/nexus-devs/wow-classic-items/master/data/json/"
BASE_ATLAS = "https://raw.githubusercontent.com/Hoizame/AtlasLootClassic/master/"
SOURCES = {
    "raw_items.json": BASE_ITEMS + "data.json",
    "raw_zones.json": BASE_ITEMS + "zones.json",
    "raw_atlasloot_wrath.lua": BASE_ATLAS + "AtlasLootClassic_DungeonsAndRaids/data-wrath.lua",
    "raw_atlasloot_pvp_wrath.lua": BASE_ATLAS + "AtlasLootClassic_PvP/data-wrath.lua",
    "raw_atlasloot_collections_wrath.lua": BASE_ATLAS + "AtlasLootClassic_Collections/data-wrath.lua",
    "raw_wowhead_gearplannerdb.txt": "https://raw.githubusercontent.com/wowsims/wotlk/master/assets/db_inputs/wowhead_gearplannerdb.txt",
}


def download(target, url):
    request = Request(url, headers={"User-Agent": "tolltip-guide/1.0"})
    data = urlopen(request, timeout=180).read()
    tmp = target.with_name(target.name + ".tmp")
    try:
        tmp.write_bytes(data)
        tmp.replace(target)
    finally:
        if tmp.exists():
            tmp.unlink()
    print(f"{target.name}: {len(data)} bytes")


def main():
    data_dir = ROOT / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        download(data_dir / name, url)


if __name__ == "__main__":
    main()
