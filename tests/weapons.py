"""Validación central de armas y slots: mainhand, offhand y Titan's Grip.

Uso: python tests/weapons.py   (requiere tolltip.html construido y Playwright).
"""
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
from _serve import page_url
URL = page_url()

CASES = """() => {
  const spec = (k) => DATA.specs[k];
  const byName = (n) => Object.values(DATA.items).find((it) => it.n === n);
  const claw = byName("Claw of the Frost Wyrm");
  const vanir = byName("Vanir's Right Fist of Brutality");
  const lantresor = byName("Lantresor's Warblade");
  const axe = byName("Shadowmourne");
  const dagger = Object.values(DATA.items).find((it) => it.s === "onehand" && it.sub === "Dagger");
  const enh = spec("Shaman|Enhancement"), ele = spec("Shaman|Elemental");
  const rogue = spec("Rogue|Combat"), prot = spec("Warrior|Protection");
  const paladin = spec("Paladin|Protection");
  const arms = spec("Warrior|Arms"), fury = spec("Warrior|Fury");
  return {
    names: { claw: claw && claw.n, vanir: vanir && vanir.n, lantresor: lantresor && lantresor.n, axe: axe && axe.n },
    claw: {
      main: canUseInSlot(claw, "mainhand", enh, 80),
      off: canUseInSlot(claw, "offhand", enh, 80),
      enhPools: poolsFor(claw, enh, 80),
      eleOff: canUseInSlot(claw, "offhand", ele, 80),
      elePools: poolsFor(claw, ele, 80)
    },
    vanir: {
      main: canUseInSlot(vanir, "mainhand", rogue, 80),
      off: canUseInSlot(vanir, "offhand", rogue, 80),
      pools: poolsFor(vanir, rogue, 80)
    },
    lantresor: {
      main80: canUseInSlot(lantresor, "mainhand", fury, 80),
      off80: canUseInSlot(lantresor, "offhand", fury, 80),
      main59: canUseInSlot(lantresor, "mainhand", fury, 59),
      off59: canUseInSlot(lantresor, "offhand", fury, 59),
      armsOff: canUseInSlot(lantresor, "offhand", arms, 80),
      pools80: poolsFor(lantresor, fury, 80),
      pools59: poolsFor(lantresor, fury, 59)
    },
    axe: {
      main80: canUseInSlot(axe, "mainhand", fury, 80),
      off80: canUseInSlot(axe, "offhand", fury, 80),
      off60: canUseInSlot(axe, "offhand", fury, 60),
      off59: canUseInSlot(axe, "offhand", fury, 59),
      main59: canUseInSlot(axe, "mainhand", fury, 59),
      armsOff: canUseInSlot(axe, "offhand", arms, 80),
      pools80: poolsFor(axe, fury, 80),
      pools59: poolsFor(axe, fury, 59)
    },
    dagger: {
      rogueMain: canUseInSlot(dagger, "mainhand", rogue, 80),
      rogueOff: canUseInSlot(dagger, "offhand", rogue, 80),
      protOff: canUseInSlot(dagger, "offhand", prot, 80),
      palOff: canUseInSlot(dagger, "offhand", paladin, 80),
      roguePools: poolsFor(dagger, rogue, 80)
    }
  };
}"""

SWEEP = """() => {
  const weaponSlots = ["twohand", "onehand", "mainhand", "offhand"];
  const weapons = Object.values(GEAR_ITEMS).filter((it) => weaponSlots.includes(it.s));
  const bad = [], badGear = [];
  for (const [key, spec] of Object.entries(DATA.specs)) {
    for (let level = 1; level <= 80; level++) {
      for (const source of weapons) {
        const it = levelItem(source, level);
        const pools = poolsFor(it, spec, level);
        for (const slot of ["mainhand", "offhand"]) {
          const ok = canUseInSlot(it, slot, spec, level);
          if (source.s === "mainhand" && slot === "offhand" && ok) bad.push([key, level, source.n, "mainhand en offhand"]);
          if (source.s === "offhand" && slot === "mainhand" && ok) bad.push([key, level, source.n, "offhand en mainhand"]);
          if (!ok && pools.includes(slot)) bad.push([key, level, source.n, "pool " + slot]);
        }
        for (const slot of pools) {
          if (!canUseInSlot(it, slot, spec, level)) bad.push([key, level, source.n, "pool inválido " + slot]);
        }
      }
    }
  }
  for (const [key, spec] of Object.entries(DATA.specs)) {
    for (const level of [1, 40, 60, 80]) {
      const g = computeGear(spec, { level, faction: "horde", scope: "noraid", phase: 0, pvp: false, heirlooms: false });
      for (const slot of ["mainhand", "offhand"]) {
        for (const e of (g.slots[slot] && g.slots[slot].list) || []) {
          if (!canUseInSlot(e.it, slot, spec, level)) badGear.push([key, level, slot, e.it.n, e.it.s, e.it.sub]);
        }
      }
    }
  }
  return { bad: bad.slice(0, 20), badCount: bad.length, badGear: badGear.slice(0, 20), badGearCount: badGear.length, weapons: weapons.length };
}"""


def main():
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1360, "height": 1000})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(URL, wait_until="load")
        page.evaluate("localStorage.clear()")
        page.reload(wait_until="load")
        page.wait_for_function("typeof canUseInSlot === 'function' && document.querySelectorAll('#lootSlot option').length > 1", timeout=30000)
        page.wait_for_timeout(300)

        r = page.evaluate(CASES)
        assert r["names"] == {"claw": "Claw of the Frost Wyrm", "vanir": "Vanir's Right Fist of Brutality",
                              "lantresor": "Lantresor's Warblade", "axe": "Shadowmourne"}, r["names"]
        assert r["claw"] == {"main": False, "off": True, "enhPools": ["offhand"], "eleOff": False, "elePools": []}, r["claw"]
        assert r["vanir"] == {"main": True, "off": False, "pools": ["mainhand"]}, r["vanir"]
        assert r["lantresor"] == {"main80": True, "off80": False, "main59": True, "off59": False, "armsOff": False,
                                  "pools80": ["mainhand"], "pools59": []}, r["lantresor"]
        assert r["axe"] == {"main80": True, "off80": True, "off60": True, "off59": False, "main59": True, "armsOff": False,
                            "pools80": ["mainhand", "offhand"], "pools59": []}, r["axe"]
        assert r["dagger"] == {"rogueMain": True, "rogueOff": True, "protOff": True, "palOff": False, "roguePools": ["mainhand", "offhand"]}, r["dagger"]

        s = page.evaluate(SWEEP)
        assert s["badCount"] == 0, s["bad"]
        assert s["badGearCount"] == 0, s["badGear"]
        assert s["weapons"] > 3000, s["weapons"]
        assert not errors, errors
        print(f"weapons ok: {r['names']['claw']}, {r['names']['vanir']}, {r['names']['lantresor']}; {s['weapons']} armas x 31 especs x 80 niveles")
        browser.close()


if __name__ == "__main__":
    main()
