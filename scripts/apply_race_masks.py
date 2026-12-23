"""Añade `fac` ('alliance' | 'horde') a los objetos que solo puede usar una facción, usando la restricción de
raza (`raceMask`) de la base del planificador de equipo de Wowhead (wowsims). Antes la facción solo se deducía de
la fuente (misión, vendedor, jefe) y las piezas sin esa información salían en ambas facciones.
Alianza = humano 1 + enano 4 + elfo de la noche 8 + gnomo 64 + draenei 1024 = 1101;
Horda = orco 2 + no-muerto 16 + tauren 32 + trol 128 + elfo de sangre 512 = 690. Idempotente.

Uso: python3 scripts/apply_race_masks.py [ruta_a_wowhead_gearplannerdb.txt]   (sin argumento lo descarga desde la revisión fijada)"""
import json
import re
import sys
from pathlib import Path

from sources import fetch_text
from validate_data import validate_document

DATA = Path(__file__).resolve().parent.parent / "data" / "gear_data.json"
ALLIANCE, HORDE = 1101, 690


def side(mask):
    """Solo las piezas bloqueadas a UNA FACCIÓN COMPLETA (máscara = todas las razas de la Alianza o de la Horda).
    Las máscaras parciales (p. ej. 512 = solo elfo de sangre en las espadas Quel'Delar, que ambas facciones
    consiguen con la cadena de misiones) no son fiables y dejarían fuera piezas que sí se pueden usar."""
    return "alliance" if mask == ALLIANCE else "horde" if mask == HORDE else None


def main():
    text = Path(sys.argv[1]).read_text(encoding="utf-8") if len(sys.argv) > 1 else fetch_text("raw_wowhead_gearplannerdb.txt", timeout=120)
    masks = {}
    for line in text.splitlines():
        m = re.match(r'^\s*"(\d+)":(\{.*\}),?\s*$', line)
        if not m:
            continue
        try:
            rm = json.loads(m.group(2)).get("raceMask")
        except ValueError:
            continue
        if rm:
            masks[m.group(1)] = rm
    data = json.loads(DATA.read_text(encoding="utf-8"))
    n = clash = 0
    for iid, it in data["items"].items():
        it.pop("fac", None)  # recalcula desde cero (idempotente)
        f = side(masks.get(iid, 0))
        if not f:
            continue
        it["fac"] = f
        n += 1
        sf = (it["src"].get("f") or "").lower()
        if sf in ("alliance", "horde") and sf != f:
            clash += 1
    validate_document("gear_data", data)
    DATA.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("objetos con facción completa por raza:", n, "· contradicen la facción de su fuente:", clash)


if __name__ == "__main__":
    main()
