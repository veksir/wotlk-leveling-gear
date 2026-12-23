"""Marca como «Craft» (fabricado por una profesión) los objetos que el dataset base dejaba como «Otra» o
«RaidProb». Fuente: base del planificador de equipo de Wowhead que usa wowsims
(assets/db_inputs/wowhead_gearplannerdb.txt): source == [1] = fabricado, sourcemore[0].s = id de la profesión.
«bop»: sin precio medio de subasta (`avgbuyout`) = no se puede comprar, solo lo usa quien lo fabrica. Heurística
(una pieza tan rara que nunca se subastó también cuenta como BoP). Idempotente.

Uso: python3 scripts/apply_crafted.py [ruta_a_wowhead_gearplannerdb.txt]   (sin argumento lo descarga desde la revisión fijada)"""
import json
import re
import sys
from pathlib import Path

from sources import fetch_text
from validate_data import validate_document

DATA = Path(__file__).resolve().parent.parent / "data" / "gear_data.json"
SKILLS = {164, 165, 171, 197, 202, 333, 755, 773}  # herrería, peletería, alquimia, sastrería, ingeniería, encantamiento, joyería, inscripción


def crafted(text):
    out = {}
    for line in text.splitlines():
        m = re.match(r'^\s*"(\d+)":(\{.*\}),?\s*$', line)
        if not m:
            continue
        try:
            o = json.loads(m.group(2))
        except ValueError:
            continue
        if o.get("source") != [1]:
            continue
        skill = ((o.get("sourcemore") or [{}])[0]).get("s")
        if skill in SKILLS:
            out[m.group(1)] = {"sk": skill, "bop": "avgbuyout" not in (o.get("stats") or {})}
    return out


def main():
    text = Path(sys.argv[1]).read_text(encoding="utf-8") if len(sys.argv) > 1 else fetch_text("raw_wowhead_gearplannerdb.txt", timeout=120)
    data = json.loads(DATA.read_text(encoding="utf-8"))
    items, n, bop = data["items"], 0, 0
    for iid, c in crafted(text).items():
        it = items.get(iid)
        if not it or it["src"].get("t") not in ("Otra", "RaidProb", "Craft"):
            continue
        it["src"] = {"t": "Craft", "sk": c["sk"], "bop": c["bop"]}
        it.pop("raid", None)
        n += 1
        bop += c["bop"]
    validate_document("gear_data", data)
    DATA.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("objetos fabricados marcados:", n, "· solo para quien tiene la profesión (BoP):", bop)


if __name__ == "__main__":
    main()
