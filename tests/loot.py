"""Normalización del botín: jefes explícitos, dificultades separadas y facción."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_loot  # noqa: E402

DIFFS = {"N", "H", "10", "25", "10H", "25H"}
FACTIONS = {"horde", "alliance"}

LUA = '''
data["TrialoftheCrusader"] = {
    MapID = 4722,
    ContentType = RAID_CONTENT,
    LevelRange = {80, 80},
    items = {
        {
            name = AL["Test Boss"],
            [NORMAL_DIFF] = AtlasLoot:GetRetByFaction(
                { -- horde
                    { 1, 111 },
                },
                { -- alli
                    { 1, 222 },
                }
            ),
            [T10_1_DIFF] = {
                { 1, 333 },
            },
            [T10_2_DIFF] = {
                { 1, 444 },
            },
            [RAID25H_DIFF] = {
                { 1, 555 },
            },
        },
    },
}
'''


def test_parser():
    zones = build_loot.parse_lua(LUA)
    assert len(zones) == 1
    zone = zones[0]
    assert zone["id"] == 4722 and zone["n"] == "Trial of the Crusader" and zone["type"] == "Raid"
    boss = zone["bosses"]["Test Boss"]
    assert boss["111"] == {"d": ["N"], "f": "horde"}
    assert boss["222"] == {"d": ["N"], "f": "alliance"}
    assert boss["333"] == {"d": ["25"]}
    assert boss["444"] == {"d": ["25H"]}
    assert boss["555"] == {"d": ["25H"]}


def iter_entries(loot):
    for zid, zone in loot.items():
        for boss, items in zone["b"].items():
            for iid, drop in items.items():
                yield zid, zone, boss, iid, drop


def main():
    test_parser()
    gear = json.loads((ROOT / "data" / "gear_data.json").read_text(encoding="utf-8"))
    gear_loot = gear["loot"]
    assert len(gear_loot) == 73, len(gear_loot)
    loot_path = ROOT / "data" / "loot.json"
    if loot_path.exists():
        loot = json.loads(loot_path.read_text(encoding="utf-8"))
        assert gear_loot == {zid: zone["b"] for zid, zone in loot.items()}, "gear_data.loot debe conservar el modelo normalizado"
    else:
        loot = {zid: {"b": bosses} for zid, bosses in gear_loot.items()}
    assert len(loot) == 73, len(loot)

    for zid, zone, boss, iid, drop in iter_entries(loot):
        assert boss and boss.strip(), (zid, iid)
        assert set(drop) <= {"d", "f"} and set(drop) >= {"d"}, (zid, boss, iid, drop)
        assert isinstance(drop["d"], list) and len(drop["d"]) == len(set(drop["d"])), (zid, boss, iid, drop)
        assert set(drop["d"]) <= DIFFS, (zid, boss, iid, drop)
        if "f" in drop:
            assert drop["f"] in FACTIONS, (zid, boss, iid, drop)
        assert not (FACTIONS & set(drop["d"])), (zid, boss, iid, drop)

    zone_drop_zones = [zone for zone in loot.values() if "Zone Drop" in zone["b"]]
    zone_drop_entries = [drop for zone in zone_drop_zones for drop in zone["b"]["Zone Drop"].values()]
    assert len(zone_drop_zones) == 39, len(zone_drop_zones)
    assert len(zone_drop_entries) == 620, len(zone_drop_entries)
    assert all(drop["d"] == [] and "f" not in drop for drop in zone_drop_entries)
    assert any(drop["d"] == [] for _, _, _, _, drop in iter_entries(loot)), "debe documentarse el botín sin dificultad"

    toc = loot["4722"]
    toc_entries = [drop for items in toc["b"].values() for drop in items.values()]
    counts = {f: sum(1 for drop in toc_entries if drop.get("f") == f) for f in FACTIONS}
    assert counts == {"horde": 316, "alliance": 316}, counts
    assert all(drop.get("f") in FACTIONS for drop in toc_entries), "cada objeto de ToC debe tener facción separada"
    assert all(set(drop["d"]) <= DIFFS for drop in toc_entries)

    for item in gear["items"].values():
        src = item.get("src") or {}
        if src.get("t") != "Drop":
            continue
        if "f" in src:
            assert src["f"] in FACTIONS, (item["n"], src)
        if "df" in src:
            assert not (FACTIONS & set(str(src["df"]).split("/"))), (item["n"], src)

    print(f"loot ok: {len(loot)} zonas, {len(zone_drop_zones)} con Zone Drop, ToC {counts}")


if __name__ == "__main__":
    main()
