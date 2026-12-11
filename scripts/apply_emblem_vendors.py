"""Marca como «Vendor» (con su emblema) los objetos que se compran con emblemas y que el dataset base
dejaba como «RaidProb» (banda probable) u «Otra». Fuente: tablas de vendedores de AtlasLootClassic
(AtlasLootClassic_Collections/data-wrath.lua). Idempotente: se puede ejecutar varias veces.

Uso: python3 scripts/apply_emblem_vendors.py [ruta_al_lua]   (sin argumento lo descarga)"""
import json
import re
import sys
import urllib.request
from pathlib import Path

URL = "https://raw.githubusercontent.com/Hoizame/AtlasLootClassic/master/AtlasLootClassic_Collections/data-wrath.lua"
DATA = Path(__file__).resolve().parent.parent / "data" / "gear_data.json"
TABLES = {  # tabla de AtlasLoot -> (moneda del dataset, vendedor de Dalaran)
    "EmblemofHeroism": ("heroism", "Griselda Hunderland"),
    "EmblemofValor": ("valor", "Griselda Hunderland"),
    "EmblemofConquest": ("conquest", "Dubin Clay"),
    "EmblemofTriumph": ("triumph", "Dubin Clay"),
    "EmblemofFrost": ("frost", "Horace Hunderland"),
}


def parse(lua):
    """Devuelve {tabla: {id: facciones}} con facciones en {'Horde','Alliance'}."""
    marks = [(m.start(), m.group(1)) for m in re.finditer(r'data\["(\w+)"\] = \{', lua)]
    out = {}
    for i, (p, name) in enumerate(marks):
        if name not in TABLES:
            continue
        block = lua[p:marks[i + 1][0] if i + 1 < len(marks) else len(lua)]
        facs, side = {}, None
        for line in block.splitlines():
            st = line.strip()
            if "-- horde" in st:
                side = "Horde"
            elif "-- alliance" in st:
                side = "Alliance"
            elif st.startswith(")"):
                side = None
            m = re.match(r"\{\s*\d+,\s*(\d{4,6})\s*[,}]", st)
            if m:
                facs.setdefault(m.group(1), set()).add(side or "Both")
        out[name] = facs
    return out


def main():
    lua = Path(sys.argv[1]).read_text(encoding="utf-8") if len(sys.argv) > 1 else urllib.request.urlopen(URL, timeout=60).read().decode("utf-8")
    data = json.loads(DATA.read_text(encoding="utf-8"))
    items, fixed = data["items"], 0
    for table, facs in parse(lua).items():
        cur, vendor = TABLES[table]
        for iid, sides in facs.items():
            it = items.get(iid)
            # «Drop»: reliquias de Ulduar que también se venden por emblemas de Conquista (el vendedor es la vía accesible).
            if not it or it["src"].get("t") not in ("RaidProb", "Otra", "Drop"):
                continue
            f = "Both" if ("Both" in sides or len(sides) > 1) else next(iter(sides))
            it["src"] = {"t": "Vendor", "n": vendor, "f": f, "cur": cur}
            it.pop("raid", None)
            fixed += 1
    DATA.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("objetos corregidos:", fixed)


if __name__ == "__main__":
    main()
