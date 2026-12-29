"""Valida los esquemas de datos y comprueba que los errores indiquen ruta y campo."""
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import validate_data  # noqa: E402


ITEM = {
    "n": "Test Item", "i": "inv_test", "q": 4, "ilvl": 80, "req": 80, "s": "head", "sub": "Plate",
    "at": "Plate", "st": {}, "px": {}, "sc": 0, "sg": [], "mt": False, "sb": {}, "ar": 0,
    "dps": 1.0, "spd": 2.0, "src": {"t": "Otra"}, "sk": "other", "raid": False, "pvp": False,
    "ph": 1, "cl": None, "ra": None, "h": 1, "rg": False,
}
LOOT = {"1": {"id": 1, "n": "Zona", "ty": "Dungeon", "lv": [1, 10],
              "b": {"Boss": {"123": {"d": ["N"]}}, "Zone Drop": {"456": {"d": []}}}}}
LOOT_WRATH = [{"key": "Zona", "n": "Zona", "id": 1, "type": "Dungeon", "lv": [1, 10],
               "bosses": {"Boss": {"123": {"d": ["N"], "f": "horde"}}}}]


def expect_error(artifact, data, path_part, field_part):
    try:
        validate_data.validate_document(artifact, data)
    except validate_data.SchemaValidationError as exc:
        text = str(exc)
        assert path_part in text, text
        assert field_part in text, text
        return
    raise AssertionError(f"{artifact}: se esperaba error de validación")


def main():
    validate_data.validate_document("items", {"1": ITEM})
    validate_data.validate_document("loot", LOOT)
    validate_data.validate_document("loot_wrath", LOOT_WRATH)

    bad = copy.deepcopy({"1": ITEM})
    del bad["1"]["n"]
    expect_error("items", bad, "$['1']", "'n'")
    bad = copy.deepcopy({"1": ITEM})
    bad["1"]["ilvl"] = "80"
    expect_error("items", bad, "$['1']['ilvl']", "integer")
    bad = copy.deepcopy({"1": ITEM})
    bad["1"]["st"] = {"str": "10"}
    expect_error("items", bad, "$['1']['st']['str']", "integer")
    bad = copy.deepcopy({"1": ITEM})
    bad["1"]["ph"] = 6
    expect_error("items", bad, "$['1']['ph']", "máximo 5")

    bad = copy.deepcopy(LOOT)
    del bad["1"]["b"]
    expect_error("loot", bad, "$['1']", "'b'")
    bad = copy.deepcopy(LOOT)
    bad["1"]["b"]["Boss"]["123"]["d"] = ["horde"]
    expect_error("loot", bad, "$['1']['b']['Boss']['123']['d'][0]", "one of")
    bad = copy.deepcopy(LOOT)
    bad["1"]["b"][""] = {"456": {"d": []}}
    expect_error("loot", bad, "$['1']['b']['']", "más corto")
    bad = copy.deepcopy(LOOT)
    bad["1"]["b"]["Boss"]["123"]["f"] = "neutral"
    expect_error("loot", bad, "$['1']['b']['Boss']['123']['f']", "one of")
    bad = copy.deepcopy(LOOT_WRATH)
    bad[0]["bosses"]["Boss"]["123"]["d"] = ["INVALID"]
    expect_error("loot_wrath", bad, "$[0]['bosses']['Boss']['123']['d'][0]", "INVALID")

    data = json.loads((ROOT / "data" / "gear_data.json").read_text(encoding="utf-8"))
    validate_data.validate_document("gear_data", data)
    bad = copy.deepcopy(data)
    iid = next(iter(bad["items"]))
    del bad["items"][iid]["n"]
    expect_error("gear_data", bad, f"$['items']['{iid}']", "'n'")
    bad = copy.deepcopy(data)
    bad["items"][iid]["ph"] = 6
    expect_error("gear_data", bad, f"$['items']['{iid}']['ph']", "máximo 5")

    for name in ("items", "loot", "loot_wrath"):
        path = ROOT / "data" / f"{name}.json"
        if path.exists():
            validate_data.validate_file(path, name)

    print("schemas ok: gear_data, items, loot y loot_wrath")


if __name__ == "__main__":
    main()
