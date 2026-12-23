"""Marca como «Vendor» (con su emblema) los objetos que se compran con emblemas y que el dataset base
dejaba como «RaidProb» (banda probable) u «Otra». Fuente: tablas de vendedores de AtlasLootClassic
(AtlasLootClassic_Collections/data-wrath.lua). Idempotente: se puede ejecutar varias veces.

Uso: python3 scripts/apply_emblem_vendors.py [ruta_al_lua]   (sin argumento lo descarga desde la revisión fijada)"""
import json
import re
import sys
from pathlib import Path

from sources import fetch_text
from validate_data import validate_document

DATA = Path(__file__).resolve().parent.parent / "data" / "gear_data.json"
TABLES = {  # tabla de AtlasLoot -> (moneda del dataset, vendedor de Dalaran)
    "EmblemofHeroism": ("heroism", "Griselda Hunderland"),
    "EmblemofValor": ("valor", "Griselda Hunderland"),
    "EmblemofConquest": ("conquest", "Dubin Clay"),
    "EmblemofTriumph": ("triumph", "Dubin Clay"),
    "EmblemofFrost": ("frost", "Horace Hunderland"),
}


# Sets de Tier 9: el nombre indica la facción (los nombres de hunter coinciden en ambas, se omiten)
T9_ALLIANCE = ("Thassarian's", "Malfurion's", "Khadgar's", "Turalyon's", "Velen's", "VanCleef's", "Nobundo's", "Kalecgos's", "Wrynn's")
T9_HORDE = ("Koltira's", "Runetotem's", "Sunstrider's", "Liadrin's", "Zabra's", "Garona's", "Thrall's", "Gul'dan's", "Hellscream's")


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
    lua = Path(sys.argv[1]).read_text(encoding="utf-8") if len(sys.argv) > 1 else fetch_text("raw_atlasloot_collections_wrath.lua", timeout=60)
    data = json.loads(DATA.read_text(encoding="utf-8"))
    items, fixed, refined = data["items"], 0, 0
    for table, facs in parse(lua).items():
        cur, vendor = TABLES[table]
        for iid, sides in facs.items():
            it = items.get(iid)
            if not it:
                continue
            f = "Both" if ("Both" in sides or len(sides) > 1) else next(iter(sides))
            src = it["src"]
            if src.get("t") == "Vendor" and src.get("cur") == cur:
                # ya es de vendedor: corrige facción (Turalyon's/Liadrin's venían como «Both») y vendedor
                if src.get("f") != f or src.get("n") != vendor:
                    src["f"], src["n"] = f, vendor
                    refined += 1
                continue
            # «Drop»: reliquias de Ulduar que también se venden por emblemas de Conquista (el vendedor es la vía accesible).
            if src.get("t") not in ("RaidProb", "Otra", "Drop") and not (src.get("t") == "Vendor" and not src.get("cur")):
                continue
            it["src"] = {"t": "Vendor", "n": vendor, "f": f, "cur": cur}
            it.pop("raid", None)
            fixed += 1
    t9 = 0
    for it in items.values():  # piezas de set T9 por emblemas de Conquista/Triunfo: facción y vendedor según el nombre
        src = it["src"]
        if src.get("t") != "Vendor" or src.get("cur") not in ("conquest", "triumph") or not re.search(r" of (Conquest|Triumph)$", it["n"]):
            continue
        side = "Alliance" if it["n"].startswith(T9_ALLIANCE) else "Horde" if it["n"].startswith(T9_HORDE) else None
        if side and (src.get("f") != side or src.get("n") != "Dubin Clay"):
            src["f"], src["n"] = side, "Dubin Clay"
            t9 += 1
    print("sets T9 con facción por nombre:", t9)
    validate_document("gear_data", data)
    DATA.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("objetos corregidos:", fixed, "· facción/vendedor afinados:", refined)


if __name__ == "__main__":
    main()
