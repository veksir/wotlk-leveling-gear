"""Recupera la fuente de objetos que el dataset base dejaba como «Otra» o «RaidProb», usando la base del
planificador de equipo de Wowhead (wowsims): source [2] = botín de un jefe (sourcemore: jefe `n`, zona `z`),
source [5] = vendedor (sourcemore: vendedor `n`). Solo reclasifica cuando hay un nombre y, para botín, una
zona conocida por el propio dataset (z -> nombre y categoría). No toca objetos fabricados ni de PvP. Idempotente.

Uso: python3 scripts/apply_sources_gp.py [ruta_a_wowhead_gearplannerdb.txt] [--dry]"""
import json
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path

URL = "https://raw.githubusercontent.com/wowsims/wotlk/master/assets/db_inputs/wowhead_gearplannerdb.txt"
DATA = Path(__file__).resolve().parent.parent / "data" / "gear_data.json"


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry" in sys.argv
    text = Path(args[0]).read_text(encoding="utf-8") if args else urllib.request.urlopen(URL, timeout=120).read().decode("utf-8")
    data = json.loads(DATA.read_text(encoding="utf-8"))
    items = data["items"]
    zones = {}
    for it in items.values():  # zona -> (nombre, categoría) según las fuentes que el dataset ya conoce
        s = it["src"]
        if s.get("t") == "Drop" and s.get("zid") and s.get("z") and s.get("zc"):
            zones[s["zid"]] = (s.get("z"), s.get("zc"))
    stats = Counter()
    for line in text.splitlines():
        m = re.match(r'^\s*"(\d+)":(\{.*\}),?\s*$', line)
        if not m or m.group(1) not in items:
            continue
        it = items[m.group(1)]
        if it["src"].get("t") not in ("Otra", "RaidProb"):
            continue
        try:
            o = json.loads(m.group(2))
        except ValueError:
            continue
        source, more = o.get("source") or [], [x for x in (o.get("sourcemore") or []) if x.get("n")]
        if not more:
            stats["sin datos"] += 1
            continue
        first = more[0]
        if source == [5]:
            new = {"t": "Vendor", "n": first["n"], "f": "Both"}  # conserva `raid`: las piezas de set se compran con fichas que solo caen en banda
            stats["vendedor"] += 1
        elif 2 in source and first.get("z") in zones:
            z, zc = zones[first["z"]]
            new = {"t": "Drop", "z": z, "zc": zc, "zid": first["z"], "n": first["n"]}
            if zc == "Raid":
                it["raid"] = 1
            else:
                it.pop("raid", None)
            stats["botín (" + str(zc) + ")"] += 1
        else:
            stats["sin zona conocida"] += 1
            continue
        it["src"] = new
    print(dict(stats))
    if not dry:
        DATA.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main()
