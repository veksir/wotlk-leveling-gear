"""Regresiones de gemas/sockets, bonus de set, reliquias curadas y procs sin probabilidad.

Uso: python tests/features.py   (requiere tolltip.html construido y Playwright).
"""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
from _serve import page_url
URL = page_url()


def main():
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1360, "height": 1000})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(URL, wait_until="load")
        page.evaluate("localStorage.clear()")
        page.reload(wait_until="load")
        page.wait_for_function("document.querySelectorAll('#lootSlot option').length > 1 && !!document.querySelector('#bisGrid .bis-card')", timeout=20000)
        page.wait_for_timeout(700)

        data = page.evaluate("""() => {
          const holy = ENG.setBonus["Paladin|Holy"];
          const rogue = ENG.setBonus["Rogue|Assassination"];
          const gems = ENG.gems["Paladin|Holy"];
          const w = weightsFor(DATA.specs["Paladin|Holy"], false, 80);
          const socketItem = DATA.items["50684"];
          const socketParts = scoreParts(socketItem, w).parts;
          const trophy = DATA.items["28830"], scale = DATA.items["54571"];
          return {holy, rogue, gems, gv: w.gv, socketItem, socketParts,
                  proc: trophy && trophy.px, scale: scale && {px: scale.px, ph: scale.ph, raid: scale.raid}};
        }""")
        assert data["holy"]["slots"] == ["head", "shoulder"], data["holy"]
        assert data["rogue"]["slots"] == ["head", "hands"], data["rogue"]
        assert not set(data["holy"]["ids"]) & {"50869", "50866"}, data["holy"]  # tunic (pecho) y greaves (piernas): fuera de lo recomendado
        assert {"50865", "50867"} <= set(data["holy"]["ids"]), data["holy"]  # spaulders y headpiece: las piezas del set que sí recomienda la guía
        assert not set(data["rogue"]["ids"]) & {"50105", "50083", "50086"}, data["rogue"]
        assert data["gems"] and data["gv"] > 0, data
        assert data["socketItem"]["sc"] >= 1 and data["socketItem"]["sb"], data["socketItem"]
        assert any(p["k"] == "gems" and not p["fx"] for p in data["socketParts"]), data["socketParts"]
        assert any(p["k"] == "sbonus" and not p["fx"] for p in data["socketParts"]), data["socketParts"]
        assert data["proc"] == {"haste": 118}, data["proc"]
        assert data["scale"] and data["scale"]["px"] == {"dodge": 140} and data["scale"]["ph"] == 5, data["scale"]

        gear = page.evaluate("""() => {
          state.showHeirlooms = false;
          const holy = computeGear(DATA.specs["Paladin|Holy"], {level: 80, faction: "horde", scope: "raid", phase: 4, pvp: false});
          const dk = computeGear(DATA.specs["Death Knight|Blood Tank"], {level: 80, faction: "horde", scope: "raid", phase: 4, pvp: false});
          const relic = dk.slots.relic && dk.slots.relic.list[0];
          return {
            holyChestBonus: holy.pools.chest.some((e) => e.setBonus > 0),
            holyHeadBonus: holy.pools.head.some((e) => e.setBonus > 0),
            dkRelic: relic && {id: relic.id, name: relic.it.n, rank: relic.curRank},
            dkHeirloom: Object.values(dk.slots).flatMap((s) => s.list).some((e) => DATA.heirlooms[e.id]),
            holyTrinket: holy.slots.trinket1.list[0] && holy.slots.trinket1.list[0].id,
          };
        }""")
        assert not gear["holyChestBonus"], "el bonus de set no debe llegar a piezas off-set"
        assert gear["holyHeadBonus"], "el bonus de set debe llegar a las piezas recomendadas"
        assert gear["dkRelic"] and gear["dkRelic"]["id"] == "50462", gear["dkRelic"]
        assert gear["dkRelic"]["rank"] == 1, gear["dkRelic"]
        assert not gear["dkHeirloom"], "los heirlooms no deben aparecer sin el check"
        assert gear["holyTrinket"] == "46051", gear["holyTrinket"]

        armor = page.evaluate("""() => {
          const expected = {"Mage":"Cloth","Priest":"Cloth","Warlock":"Cloth","Druid":"Leather","Rogue":"Leather",
                            "Hunter":"Mail","Shaman":"Mail","Warrior":"Plate","Paladin":"Plate","Death Knight":"Plate"};
          const bad = [];
          for (const key in DATA.specs) {
            const spec = DATA.specs[key], want = expected[spec.cls];
            if (!want) continue;
            const g = computeGear(spec, {level: 80, faction: "horde", scope: "raid", phase: 4, pvp: false});
            for (const slot of specSlots(spec)) {
              if (!["head","shoulder","chest","wrist","hands","waist","legs","feet"].includes(slot)) continue;
              const e = g.slots[slot] && g.slots[slot].list[0];
              // Tanques: siempre su armadura. El resto, la suya o una más ligera (nunca una más pesada que no pueda llevar).
              const order = ["Cloth", "Leather", "Mail", "Plate"], tank = spec.role === "tank" || spec.role === "bear";
              if (e && e.it.at && (tank ? e.it.at !== want : order.indexOf(e.it.at) > order.indexOf(want))) bad.push([key, slot, e.it.n, e.it.at]);
            }
          }
          return bad;
        }""")
        assert not armor, "armadura de tipo incorrecto: " + str(armor)

        # Familias únicas: una Ashen Band equipada bloquea las demás; Tu ruta mide contra el hueco real,
        # las listas de anillos y alternativas BiS no repiten familia y siempre queda un anillo no único.
        unique = page.evaluate("""() => {
          const Ashen = (e) => /^Ashen Band of /.test(e.it.n), bad = {row: [], nonunique: [], gain: [], helper: [], own: [], lists: [], bis: [], setup: []};
          for (const key of Object.keys(DATA.specs)) {
            const i = key.indexOf("|"), sp = DATA.specs[key];
            state.cls = key.slice(0, i); state.spec = key.slice(i + 1); state.level = 80; state.faction = "horde";
            Object.keys(state.gear).forEach((k) => delete state.gear[k]);
            const g = computeGear(sp, {level: 80, faction: "horde", scope: "raid", phase: 4, pvp: false});
            const l1 = g.slots.ring1 && g.slots.ring1.list || [], l2 = g.slots.ring2 && g.slots.ring2.list || [];
            if (l1.some(Ashen) && l2.some(Ashen)) bad.lists.push(key);
            for (const l of [l1, l2]) if (l.filter(Ashen).length > 1) bad.lists.push(key + " dup");
            const ashen = l1.concat(l2).find(Ashen);
            if (!ashen) { bad.setup.push(key); continue; }
            state.gear[gearKey()] = {ring1: ashen.id, ring2: "45471"};
            const d = bisData(BIS_PHASES[4]), row = d.rows.find((r) => r.slot === "ring1");
            if (!row) { bad.setup.push(key + " row"); continue; }
            const w = weightsFor(sp, false, 80), cur = rowCurrent(row, sp, w), ups = rowUpgrades(row, d, sp, w, cur);
            if (ups.some(Ashen)) bad.row.push(key);
            const nu = ups.find((u) => !Ashen(u));
            if (!nu) { bad.nonunique.push(key); continue; }
            const weak = cur.bySlot.ring2 ? bisScore(sp, w, cur.bySlot.ring2) : 0;
            const want = weak > 0 ? (nu.sc - weak) / weak : Infinity;
            if (!(want === Infinity ? nu.gain === Infinity : Math.abs(nu.gain - want) < 1e-9)) bad.gain.push([key, nu.it.n, nu.gain, want]);
            const other = g.pools.ring.find((e) => Ashen(e) && e.id !== ashen.id);
            if (other) {
              if (!conflictsWithEquipped(other.it, "ring2", cur)) bad.helper.push(key);
              if (conflictsWithEquipped(other.it, "ring1", cur)) bad.own.push(key);
            }
            for (const r of d.rows) { const fams = new Set(); for (const e of r.list) { const f = uniqueFamily(e.it); if (f && fams.has(f)) bad.bis.push(key + ":" + r.slot); fams.add(f); } }
          }
          return bad;
        }""")
        assert not unique["setup"] and not unique["row"] and not unique["lists"] and not unique["bis"], "familias únicas en equipo/BiS: " + str(unique)
        assert not unique["nonunique"], "sin anillo no único recomendado: " + str(unique["nonunique"])
        assert not unique["gain"], "ganancia de anillo contra hueco equivocado: " + str(unique["gain"])
        assert not unique["helper"] and not unique["own"], "conflictsWithEquipped incorrecto: " + str(unique)

        # Bloqueo por profesión en el buscador: una pieza Craft BoP sin la profesión está bloqueada, no es inútil
        prof = page.evaluate("""() => {
          const sp = DATA.specs["Warrior|Arms"], ph = BIS_PHASES[4];
          state.cls = sp.cls; state.spec = sp.name; state.level = 80; state.faction = "horde"; state.lang = "es";
          const id = Object.keys(GEAR_ITEMS).find((k) => GEAR_ITEMS[k].n === "Charged Titanium Specs"), it = gearItem(id);
          state.profs = []; bisCache.clear();
          const off = bisItemStatus(it, ph); bisFindShow(id); const offTxt = document.getElementById("bisFindOut").innerText;
          state.profs = [202]; bisCache.clear();
          const on = bisItemStatus(it, ph); bisFindShow(id); const onTxt = document.getElementById("bisFindOut").innerText;
          state.profs = []; Object.keys(state.gear).forEach((k) => delete state.gear[k]); bisCache.clear();
          return {id, off, on, offTxt, onTxt};
        }""")
        assert prof["id"] and prof["off"]["kind"] == "blocked" and "prof" in prof["off"].get("reasons", []), prof
        assert "requiere la profesión" in prof["offTxt"] and "no aporta estadísticas" not in prof["offTxt"], prof["offTxt"]
        assert prof["on"]["kind"] in ("top", "pos") and "Podría servirte" not in prof["onTxt"], prof

        equipped = page.evaluate("""() => {
          const paladin = DATA.specs["Paladin|Holy"];
          state.cls = paladin.cls; state.spec = paladin.name; state.level = 80; state.faction = "horde";
          const paladinItems = Object.values(candidates(paladin)).flat();
          const rogue = DATA.specs["Rogue|Assassination"];
          state.cls = rogue.cls; state.spec = rogue.name;
          const rogueItems = Object.values(candidates(rogue)).flat();
          const has = (items, name) => items.some((e) => e.it.n === name);
          const bauble = paladinItems.find((e) => e.it.n === "Bauble of True Blood");
          return {
            bauble: bauble && {st: bauble.it.st},
            mask: has(paladinItems, "Vile Fumigator's Mask"),
            random: has(paladinItems, "Forgotten Necklace"),
            common: has(paladinItems, "Footpad's Shoes"),
            restricted: has(rogueItems, "Red Defias Mask"),
          };
        }""")
        assert equipped["bauble"] and equipped["bauble"]["st"].get("mp5", 0) > 0, equipped
        assert equipped["mask"], "los objetos sin estadísticas parseadas deben poder seleccionarse como equipo actual"
        assert equipped["random"] and equipped["common"] and equipped["restricted"], equipped

        assert not errors, errors
        print("features ok: gems, set bonus, curated relic, proc fallback, unique rings, equipped search")
        browser.close()


if __name__ == "__main__":
    main()
