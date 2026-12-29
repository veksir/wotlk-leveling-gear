"""Regresiones de integridad del dataset: fases, reliquias y semántica PvP/fuente.

Uso: python tests/integrity.py (solo datos versionados; no requiere navegador).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_item_db  # noqa: E402
import build_recommendations  # noqa: E402


def main():
    assert not build_recommendations.heirloom_stats_valid([[1, {"st": {}}]])
    assert build_recommendations.heirloom_stats_valid([[1, {"st": {"str": 1}}]])
    data = json.loads((ROOT / "data" / "gear_data.json").read_text(encoding="utf-8"))
    items = data["items"]
    heirlooms = data["heirlooms"]
    stats = json.loads((ROOT / "data" / "heirloom_stats.json").read_text(encoding="utf-8"))

    assert build_item_db.normalize_phase(5) == 5
    assert build_item_db.normalize_phase(6) == 0
    assert build_item_db.normalize_phase(None) == 0
    assert build_item_db.normalize_phase("3") == 0
    bad_phase = [(i, it["n"], it.get("ph", 0)) for i, it in items.items() if it.get("ph", 0) not in range(0, 6)]
    assert not bad_phase, bad_phase[:10]
    assert items["22712"].get("ph", 0) == 0, items["22712"].get("ph")
    assert any(it.get("ph") == 5 for it in items.values()), "las fases 5 deben conservarse"

    proc_only = sorted(i for i, it in heirlooms.items() if it.get("x"))
    assert proc_only == ["42991", "42992"], proc_only
    assert not (set(proc_only) & set(stats)), "los abalorios solo proc no deben tener filas placeholder"
    for iid, it in heirlooms.items():
        rows = it.get("hl")
        if iid in proc_only:
            assert rows is None, iid
            continue
        assert rows, iid
        assert any(row[1].get("st") or row[1].get("ar") or row[1].get("dps") for row in rows), iid
        levels = [row[0] for row in rows]
        assert levels == sorted(set(levels)), iid
        assert 1 <= levels[0] and levels[-1] <= 80, iid
    for iid, rows in stats.items():
        assert rows and any(row[1].get("st") or row[1].get("ar") or row[1].get("dps") for row in rows), iid

    # `pvp` es la categoría del equipo PvP; `src.t` es la vía de obtención. Son ejes independientes:
    # todo objeto con fuente PvP es PvP, pero el equipo PvP también se compra, cae o sale de misiones.
    assert all(it.get("pvp") for it in items.values() if it["src"].get("t") == "PvP")
    vendor = items["40785"]
    assert vendor.get("pvp") and vendor["src"]["t"] == "Vendor" and vendor["src"].get("cur") == "arena", vendor
    dropped = items["11729"]
    assert dropped.get("pvp") and dropped["src"]["t"] == "Drop", dropped
    mixed = [i for i, it in items.items() if it.get("pvp") and it["src"].get("t") != "PvP"]
    assert mixed, "el dataset debe conservar el equipo PvP comprado, de botín o de misión"
    print(f"integrity ok: {len(heirlooms)} reliquias ({len(proc_only)} solo proc), "
          f"{len(items)} objetos, fases 0–5 y {len(mixed)} piezas PvP con fuente no PvP documentadas")


if __name__ == "__main__":
    main()
