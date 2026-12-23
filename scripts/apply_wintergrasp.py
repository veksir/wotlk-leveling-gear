"""Marca con `wg: 1` el equipo de Wintergrasp (tabla «Wintergrasp» de AtlasLootClassic_PvP) para que la
sección «Equipo PvP» lo incluya aunque no se llame «Gladiator's». Las piezas que el dataset base dejaba como
«RaidProb» pasan a PvP. Idempotente.

Uso: python3 scripts/apply_wintergrasp.py [ruta_al_lua]   (sin argumento lo descarga desde la revisión fijada)"""
import json
import re
import sys
from pathlib import Path

from sources import fetch_text
from validate_data import validate_document

DATA = Path(__file__).resolve().parent.parent / "data" / "gear_data.json"


def wintergrasp_ids(lua):
    block = lua[lua.index('data["Wintergrasp"]'):]
    return list(dict.fromkeys(re.findall(r"\{\s*\d+,\s*(\d{4,6})\s*\}", block)))


def main():
    lua = Path(sys.argv[1]).read_text(encoding="utf-8") if len(sys.argv) > 1 else fetch_text("raw_atlasloot_pvp_wrath.lua", timeout=60)
    data = json.loads(DATA.read_text(encoding="utf-8"))
    items, n, moved = data["items"], 0, 0
    for iid in wintergrasp_ids(lua):
        it = items.get(iid)
        if not it or it["ilvl"] < 200 or it["req"] != 80:  # gemas, recetas, reliquias de subida, etc.
            continue
        it["wg"] = 1
        if it["src"].get("t") == "RaidProb":
            it["src"] = {"t": "PvP"}
            it["pvp"] = 1
            it.pop("raid", None)
            moved += 1
        n += 1
    validate_document("gear_data", data)
    DATA.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("piezas de Wintergrasp marcadas:", n, "· pasadas de «banda probable» a PvP:", moved)


if __name__ == "__main__":
    main()
