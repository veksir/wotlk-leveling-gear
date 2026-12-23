"""Regresiones de campos del pipeline que deben sobrevivir al compactado."""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_all  # noqa: E402
import build_recommendations as recommendations  # noqa: E402
import sources  # noqa: E402


def main():
    assert build_all.canonical_json({"b": 1, "a": 2}) == build_all.canonical_json({"a": 2, "b": 1})
    assert build_all.normalize_text("a\r\nb\rc\n") == "a\nb\nc\n"
    with tempfile.TemporaryDirectory() as tmp:
        original = Path(tmp) / "original.html"
        built = Path(tmp) / "built.html"
        original.write_bytes(b"<p>hola</p>\r\n")
        built.write_bytes(b"<p>hola</p>\n")
        assert build_all.compare_page(original, built)
        built.write_bytes(b"<p>otro</p>\n")
        assert not build_all.compare_page(original, built)
    assert [step[0] for step in build_all.STEPS][-2:] == ["apply_race_masks.py", "validate_data.py"]
    lock = sources.load_lock()
    for name in build_all.RAW_FILES:
        entry = lock["sources"][name.name]
        assert len(entry["commit"]) == 40, name
        assert len(entry["sha256"]) == 64, name
        assert entry["commit"] in entry["url"], name
        assert "/master/" not in entry["url"] and "/live/" not in entry["url"], name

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
