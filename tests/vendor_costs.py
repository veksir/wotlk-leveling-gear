"""Costes reales de vendedores de iLvl 200+ (emblemas, reputación, oro y fichas)."""
import copy
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import apply_vendor_costs as avc  # noqa: E402
import validate_data  # noqa: E402


def main():
    data = json.loads((ROOT / "data" / "gear_data.json").read_text(encoding="utf-8"))
    entries = avc.load_costs()
    items = data["items"]
    vendors = {iid: it for iid, it in items.items()
               if (it.get("src") or {}).get("t") == "Vendor" and int(it.get("ilvl") or 0) >= 200}
    assert len(vendors) == 1310, len(vendors)
    assert set(entries) == set(vendors), (len(entries), len(vendors))
    assert avc.audit_vendor_costs(items, entries) == []
    validate_data.validate_document("gear_data", data)
    validate_data.validate_vendor_costs(data)

    for iid, it in vendors.items():
        src = it["src"]
        assert src.get("cur") in avc.ALLOWED_CURS, (iid, src)
        assert isinstance(src.get("cost"), int) and src["cost"] > 0, (iid, src)
        if src["cur"] in avc.TOKEN_CURS:
            assert src.get("tok"), (iid, src)
        if it.get("tok"):
            assert avc._valid_tokens(it["tok"]), (iid, it["tok"])

    counts = Counter(it["src"]["cur"] for it in vendors.values())
    assert counts["reputation"] == 39 and counts["gold"] == 16, counts
    assert sum(counts[c] for c in avc.TOKEN_CURS) == 672, counts
    assert counts["triumph"] == 243 and counts["arena"] == 26, counts

    def src(iid):
        return vendors[iid]["src"]

    assert src("45114") == {"t": "Vendor", "n": "Dubin Clay", "f": "Both", "cur": "conquest", "cost": 19}, src("45114")
    assert src("45254")["cur"] == "conquest" and src("45254")["cost"] == 19, src("45254")
    assert src("39493")["cur"] == "t7-token" and src("39493")["cost"] == 1 and src("39493")["tok"] == [[40621, 1]]
    assert src("40704")["cur"] == "heroism" and src("40704")["cost"] == 50, src("40704")
    assert src("41848")["cur"] == "heroism" and src("41848")["cost"] == 45, src("41848")
    assert src("40785")["cur"] == "arena" and src("40785")["cost"] == 2250, src("40785")
    assert src("40966")["cur"] == "honor" and src("40966")["cost"] == 49600, src("40966")
    assert src("41857")["cur"] == "valor" and src("41857")["cost"] == 45, src("41857")
    assert src("47698")["cur"] == "triumph" and src("47698")["cost"] == 45, src("47698")
    assert src("47768")["cur"] == "triumph" and src("47768")["cost"] == 45 and src("47768")["tok"] == [[47242, 1]]
    assert src("47763")["cur"] == "t9-token" and src("47763")["cost"] == 1 and src("47763")["tok"] == [[47559, 1]]
    assert src("47760")["cur"] == "t9-token" and src("47760")["tok"] == [[47559, 1]]
    assert src("46111")["cur"] == "t8-token" and src("46111")["tok"] == [[45634, 1]]
    assert src("51125")["cur"] == "t10-token" and src("51125")["cost"] == 2 and src("51125")["tok"] == [[52025, 1], [50098, 1]]
    assert src("50860")["cur"] == "frost" and src("50860")["cost"] == 60, src("50860")
    assert src("50991")["cur"] == "frost" and src("50991")["cost"] == 60, src("50991")
    assert src("44073")["cur"] == "reputation" and src("44073")["cost"] == 429374, src("44073")
    assert src("44935")["cur"] == "gold" and src("44935")["cost"] == 85000000 and "tok" not in src("44935"), src("44935")
    assert src("45688")["cur"] == "gold" and src("45688")["cost"] == 12500000 and src("45688")["tok"] == [[40586, 1]]
    assert src("48639")["f"] == "Alliance" and src("48659")["f"] == "Horde", (src("48639"), src("48659"))

    missing = dict(entries)
    missing.pop("45114")
    errs = avc.audit_vendor_costs(items, missing)
    assert errs and "45114" in errs[0] and "Steamcaller" in errs[0] and "vendor_costs.json" in errs[0], errs
    try:
        avc.apply_costs(copy.deepcopy(data), missing)
    except ValueError as exc:
        assert "45114" in str(exc) and "vendor_costs.json" in str(exc), exc
    else:
        raise AssertionError("apply_costs debía fallar sin el coste de 45114")

    extra = dict(entries)
    extra["999999"] = {"cur": "gold", "cost": 1}
    assert any("999999" in e and "sobrante" in e for e in avc.audit_vendor_costs(items, extra))
    bad = copy.deepcopy(entries)
    bad["45114"]["cur"] = "inventada"
    assert any("desconocida" in e for e in avc.audit_vendor_costs(items, bad))
    bad = copy.deepcopy(entries)
    bad["39493"]["tok"] = [[40621, 0]]
    assert any("tok" in e for e in avc.audit_vendor_costs(items, bad))

    rebuilt = copy.deepcopy(data)
    for key in ("cur", "cost", "tok"):
        rebuilt["items"]["45688"]["src"].pop(key, None)
    assert avc.apply_costs(rebuilt, entries) == 1310
    assert rebuilt["items"]["45688"]["src"]["tok"] == [[40586, 1]]

    invalid = copy.deepcopy(data)
    del invalid["items"]["45114"]["src"]["cost"]
    try:
        validate_data.validate_vendor_costs(invalid)
    except validate_data.SchemaValidationError as exc:
        text = str(exc)
        assert "45114" in text and "apply_vendor_costs.py" in text, text
    else:
        raise AssertionError("validate_vendor_costs debe detectar un vendedor sin importe")

    print("vendor_costs ok: 1310 vendedores con moneda/importe, fichas, reputación, oro y auditoría accionable")


if __name__ == "__main__":
    main()
