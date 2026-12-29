"""Importa una lista BiS por fase (copiada de una guía) y la guarda en data/reference_bis_phases.json.

Formato del archivo de texto: una línea por slot, con los objetos separados por «;» en orden (el primero es el BiS):

    Cabeza: Sanctified Lightsworn Helmet; Valorous Redemption Faceguard
    Anillos: Ring of A; Ring of B; Ring of C
    Abalorios: Trinket A; Trinket B

Si un nombre está duplicado en el dataset (mismo nombre con distinto ID/iLvl), añade el ID explícito:
«Nombre (51130)», «Nombre [51130]», «Nombre #51130» o solo «51130». El importador nunca elige a ciegas
entre duplicados: lista los candidatos y pide desambiguación. Un ID explícito con un nombre que no coincide
se reporta como colisión.

Uso:
    python scripts/import_bis_list.py "Paladin|Protection" PR lista.txt
    fase: F80, PR, T7, T8, T9 o T10   (opciones: --out ruta.json, --allow-missing)

Los nombres se resuelven con data/gear_data.json. Después ejecuta
python scripts/build_page.py: la página usa esa lista como BiS de la fase (casilla «Usar la guía de referencia»)."""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "gear_data.json"
OUT = ROOT / "data" / "reference_bis_phases.json"
PHASES = ["F80", "PR", "T7", "T8", "T9", "T10"]
SLOTS = {
    "head": "head", "cabeza": "head", "neck": "neck", "cuello": "neck", "shoulder": "shoulder", "shoulders": "shoulder", "hombros": "shoulder",
    "back": "back", "cloak": "back", "espalda": "back", "chest": "chest", "pecho": "chest", "wrist": "wrist", "wrists": "wrist", "bracers": "wrist",
    "muñecas": "wrist", "hands": "hands", "manos": "hands", "waist": "waist", "belt": "waist", "cintura": "waist", "legs": "legs", "piernas": "legs",
    "feet": "feet", "pies": "feet", "ring": "ring", "rings": "ring", "anillo": "ring", "anillos": "ring", "trinket": "trinket", "trinkets": "trinket",
    "abalorio": "trinket", "abalorios": "trinket", "mainhand": "mainhand", "main hand": "mainhand", "weapon": "mainhand", "mano principal": "mainhand",
    "offhand": "offhand", "off hand": "offhand", "shield": "offhand", "mano secundaria": "offhand", "ranged": "ranged", "relic": "ranged",
    "reliquia": "ranged", "a distancia": "ranged", "libram": "ranged", "idol": "ranged", "totem": "ranged", "sigil": "ranged", "wand": "ranged",
}
EXPLICIT_ID_PATTERNS = (
    re.compile(r"^(.*?)\s*[\(\[]\s*(\d+)\s*[\)\]]\s*$"),
    re.compile(r"^(.*?)\s*#\s*(\d+)\s*$"),
)
BARE_ID_RE = re.compile(r"^\d+$")


def norm(name):
    return " ".join(str(name).replace("\u2018", "'").replace("\u2019", "'").lower().split())


def compatible(ref_slot, item_slot):
    if ref_slot == "ranged":
        return item_slot in ("ranged", "thrown", "relic")
    if ref_slot == "relic":
        return item_slot == "relic"
    if ref_slot == "mainhand":
        return item_slot in ("mainhand", "onehand", "twohand")
    if ref_slot == "offhand":
        return item_slot in ("offhand", "held", "onehand", "twohand")
    return item_slot == ref_slot


def parse_list(text):
    """Devuelve ({slot: [nombres]}, [líneas que no se entienden])."""
    out, bad = {}, []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        label, sep, rest = line.partition(":")
        slot = SLOTS.get(norm(label)) if sep else None
        if not slot:
            bad.append(line)
            continue
        names = [n.strip() for n in rest.split(";") if n.strip()]
        out.setdefault(slot, []).extend(names)
    return out, bad


def parse_entry(raw):
    """Devuelve (nombre o None, ID explícito o None) para una entrada de la lista."""
    text = raw.strip()
    if BARE_ID_RE.fullmatch(text):
        return None, text
    for pattern in EXPLICIT_ID_PATTERNS:
        m = pattern.match(text)
        if m:
            name = m.group(1).strip()
            return (name or None), m.group(2)
    return text, None


def build_index(items, slot=None):
    """Índice nombre normalizado -> IDs, opcionalmente filtrado por ranura compatible."""
    index = {}
    for iid, it in items.items():
        if slot and not compatible(slot, it.get("s")):
            continue
        index.setdefault(norm(it["n"]), []).append(str(iid))
    for ids in index.values():
        ids.sort(key=lambda iid: (-items[iid]["ilvl"], int(iid)))
    return index


def describe_candidates(ids, items):
    return ", ".join(f"{iid} (iLvl {items[iid]['ilvl']}, {items[iid]['s']})" for iid in ids)


def resolve(names_by_slot, items):
    """Resuelve nombres/IDs por ranura.

    Devuelve (ids, missing, ambiguous, collisions):
    - ids: {slot: [id, ...]} ya resueltos.
    - missing: entradas sin objeto o con ranura incompatible.
    - ambiguous: (slot, nombre, [ids candidatos]) para duplicados sin ID explícito.
    - collisions: entradas con ID explícito cuyo nombre no coincide con el del objeto.
    """
    ids, missing, ambiguous, collisions = {}, [], [], []
    indexes = {}
    for slot, entries in names_by_slot.items():
        index = indexes.setdefault(slot, build_index(items, slot))
        for raw in entries:
            name, explicit = parse_entry(raw)
            if explicit:
                it = items.get(explicit)
                if not it:
                    missing.append(f"{slot}: ID {explicit} no encontrado ({raw})")
                    continue
                if name and norm(name) != norm(it["n"]):
                    collisions.append(f"{slot}: ID {explicit} es «{it['n']}», no «{name}»")
                    continue
                if not compatible(slot, it.get("s")):
                    collisions.append(f"{slot}: ID {explicit} («{it['n']}») es de ranura {it.get('s')}")
                    continue
                iid = explicit
            else:
                candidates = index.get(norm(name), [])
                if not candidates:
                    missing.append(f"{slot}: {name}")
                    continue
                if len(candidates) > 1:
                    ambiguous.append((slot, name, candidates))
                    continue
                iid = candidates[0]
            ids.setdefault(slot, [])
            if iid not in ids[slot]:
                ids[slot].append(iid)
    return ids, missing, ambiguous, collisions


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec", help='por ejemplo "Paladin|Protection"')
    ap.add_argument("phase", choices=PHASES)
    ap.add_argument("file", type=Path)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--allow-missing", action="store_true", help="guarda lo que se resuelva aunque falten nombres, duplicados o colisiones")
    a = ap.parse_args(argv)
    data = json.loads(DATA.read_text(encoding="utf-8"))
    if a.spec not in data["specs"]:
        sys.exit(f"Especialidad desconocida: {a.spec}")
    items = data["items"]
    names, bad = parse_list(a.file.read_text(encoding="utf-8"))
    ids, missing, ambiguous, collisions = resolve(names, items)
    for line in bad:
        print("No entiendo la línea:", line)
    for m in missing:
        print("No encontrado:", m)
    for slot, name, candidates in ambiguous:
        print(f"Nombre duplicado en {slot}: «{name}» -> {describe_candidates(candidates, items)}; usa «{name} ({candidates[0]})» u otro ID")
    for c in collisions:
        print("Colisión:", c)
    problems = bool(bad or missing or ambiguous or collisions)
    if problems and not a.allow_missing:
        sys.exit("Corrige los nombres duplicados/colisiones (o usa --allow-missing) y vuelve a ejecutar.")
    if not ids:
        sys.exit("No se resolvió ningún objeto.")
    store = json.loads(a.out.read_text(encoding="utf-8")) if a.out.exists() else {}
    store.setdefault(a.spec, {})[a.phase] = ids
    a.out.write_text(json.dumps(store, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    print(f"{a.spec} {a.phase}: {sum(len(v) for v in ids.values())} objetos en {len(ids)} slots -> {a.out}")


if __name__ == "__main__":
    main()
