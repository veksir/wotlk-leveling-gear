"""Regresiones de campos del pipeline que deben sobrevivir al compactado."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_recommendations as recommendations  # noqa: E402


def main():
    item = {
        "n": "Test Item",
        "i": "inv_test",
        "q": 4,
        "ilvl": 80,
        "req": 80,
        "s": "head",
        "sub": "Plate",
        "fac": "horde",
        "wg": 1,
        "src": {"t": "PvP"},
    }
    compacted = recommendations.compact(item)
    assert compacted.get("fac") == "horde", compacted
    assert compacted.get("wg") == 1, compacted

    data = json.loads((ROOT / "data" / "gear_data.json").read_text(encoding="utf-8"))
    fac = sum(1 for it in data["items"].values() if it.get("fac"))
    wg = sum(1 for it in data["items"].values() if it.get("wg"))
    assert fac > 1000, fac
    assert wg > 0, wg
    print(f"pipeline ok: fac={fac}, wg={wg}")


if __name__ == "__main__":
    main()
