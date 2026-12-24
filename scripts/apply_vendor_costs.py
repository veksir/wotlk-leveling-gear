"""Aplica los costes reales versionados en data/vendor_costs.json a los vendedores de nivel 200+.

La tabla normalizada guarda, por ID de objeto, la moneda (`cur`), el importe (`cost`) y las
fichas u objetos adicionales (`tok`: pares [id, cantidad]). El script es idempotente y el
build falla con la lista de objetos sin coste (o con entradas obsoletas) para que se corrija
data/vendor_costs.json. Uso: python scripts/apply_vendor_costs.py"""
import json
import re
from pathlib import Path

from validate_data import validate_document, validate_vendor_costs

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "gear_data.json"
COSTS = ROOT / "data" / "vendor_costs.json"
MIN_ILVL = 200
TOKEN_CURS = {"t7-token", "t8-token", "t9-token", "t10-token"}
ALLOWED_CURS = {
    "gold", "reputation", "heroism", "valor", "conquest", "triumph", "frost", "frost-token",
    "honor", "arena", *TOKEN_CURS,
}
T9_ALLIANCE = ("Thassarian's", "Malfurion's", "Khadgar's", "Turalyon's", "Velen's", "VanCleef's", "Nobundo's", "Kalecgos's", "Wrynn's")
T9_HORDE = ("Koltira's", "Runetotem's", "Sunstrider's", "Liadrin's", "Zabra's", "Garona's", "Thrall's", "Gul'dan's", "Hellscream's")


def load_costs(path=COSTS):
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not isinstance(raw.get("items"), dict):
        raise ValueError(f"{path}: se esperaba un objeto con 'items'")
    return raw["items"]


def _valid_tokens(tok):
    if not isinstance(tok, list) or not tok:
        return False
    ids = set()
    for pair in tok:
        if not isinstance(pair, list) or len(pair) != 2:
            return False
        item_id, qty = pair
        if not isinstance(item_id, int) or isinstance(item_id, bool) or item_id <= 0:
            return False
        if not isinstance(qty, int) or isinstance(qty, bool) or qty <= 0:
            return False
        if item_id in ids:
            return False
        ids.add(item_id)
    return True


def audit_vendor_costs(items, entries):
    """Devuelve errores accionables; [] si todos los vendedores 200+ tienen coste válido."""
    errors = []
    vendors = {
        iid: it for iid, it in items.items()
        if (it.get("src") or {}).get("t") == "Vendor" and int(it.get("ilvl") or 0) >= MIN_ILVL
    }
    for iid in sorted(set(vendors) - set(entries)):
        it = vendors[iid]
        errors.append(
            f"falta coste para {iid} ({it.get('n', '?')}, iLvl {it.get('ilvl')}, vendedor "
            f"{(it.get('src') or {}).get('n', '?')}): añádelo a data/vendor_costs.json"
        )
    for iid in sorted(set(entries) - set(vendors)):
        errors.append(f"entrada sobrante en data/vendor_costs.json: {iid} no es un vendedor de iLvl {MIN_ILVL}+")
    for iid in sorted(set(entries) & set(vendors)):
        entry = entries[iid]
        label = f"{iid} ({vendors[iid].get('n', '?')})"
        if not isinstance(entry, dict):
            errors.append(f"{label}: la entrada debe ser un objeto con cur/cost")
            continue
        extra = set(entry) - {"cur", "cost", "tok"}
        if extra:
            errors.append(f"{label}: campos no permitidos en data/vendor_costs.json: {sorted(extra)}")
        cur, cost, tok = entry.get("cur"), entry.get("cost"), entry.get("tok")
        if cur not in ALLOWED_CURS:
            errors.append(f"{label}: moneda desconocida {cur!r} (válidas: {sorted(ALLOWED_CURS)})")
        if not isinstance(cost, int) or isinstance(cost, bool) or cost <= 0:
            errors.append(f"{label}: cost debe ser un entero positivo (recibido {cost!r})")
        if tok is not None and not _valid_tokens(tok):
            errors.append(f"{label}: tok debe ser una lista de pares [id, cantidad] positivos sin duplicados")
        elif cur in TOKEN_CURS and not tok:
            errors.append(f"{label}: la moneda {cur} requiere tok con las fichas concretas")
    return errors


def apply_costs(data, entries, path=COSTS):
    items = data.get("items") or {}
    errors = audit_vendor_costs(items, entries)
    if errors:
        shown = errors[:20]
        suffix = f"... y {len(errors) - len(shown)} errores más" if len(errors) > len(shown) else ""
        raise ValueError(
            f"{path.name}: {len(errors)} problema(s) en los costes de vendedores: "
            + "; ".join(shown) + (f"; {suffix}" if suffix else "")
        )
    fixed = sum(1 for it in items.values() if (it.get("src") or {}).get("t") == "Vendor" and int(it.get("ilvl") or 0) >= MIN_ILVL)
    for iid, entry in entries.items():
        src = items[iid]["src"]
        src["cur"] = entry["cur"]
        src["cost"] = entry["cost"]
        if entry.get("tok"):
            src["tok"] = [list(pair) for pair in entry["tok"]]
        else:
            src.pop("tok", None)
    for item in items.values():
        src = item.get("src") or {}
        if src.get("t") != "Vendor" or src.get("cur") not in ("conquest", "triumph"):
            continue
        if not re.search(r" of (Conquest|Triumph)$", item.get("n", "")):
            continue
        side = "Alliance" if item["n"].startswith(T9_ALLIANCE) else "Horde" if item["n"].startswith(T9_HORDE) else None
        if side:
            src["f"] = side
    validate_document("gear_data", data)
    validate_vendor_costs(data)
    return fixed


def main():
    data = json.loads(DATA.read_text(encoding="utf-8"))
    try:
        entries = load_costs()
        fixed = apply_costs(data, entries)
    except ValueError as exc:
        raise SystemExit(f"ERROR: {exc}") from exc
    DATA.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tokens = sum("tok" in entry for entry in entries.values())
    print(f"costes de vendedores aplicados: {fixed} vendedores iLvl {MIN_ILVL}+ ({tokens} con fichas/objetos en tok)")


if __name__ == "__main__":
    main()
