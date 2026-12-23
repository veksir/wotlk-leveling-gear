"""Regresiones del editor: candidatos usables y validación de setEquipped.

Uso: python tests/editor_validation.py   (requiere tolltip.html construido y Playwright).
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
        page.wait_for_function("document.querySelectorAll('#lootSlot option').length > 1 && !!document.querySelector('#eq-mainhand')", timeout=20000)
        page.wait_for_timeout(500)

        # Shaman Elemental: el offhand solo ofrece escudos (y objetos permitidos), no armas de una mano.
        shaman = page.evaluate("""() => {
          const sp = DATA.specs["Shaman|Elemental"];
          state.cls = sp.cls; state.spec = sp.name; state.level = 80; state.faction = "horde"; state.gear = {};
          const p = candidates(sp);
          const slot = p.offhand || [];
          const weapons = slot.filter((e) => e.it.at !== "Shield" && ["onehand", "twohand", "mainhand", "offhand"].includes(e.it.s));
          const usable = slot.filter((e) => e.usable);
          const weapon = (p.mainhand || []).find((e) => e.usable && e.it.s === "onehand");
          return { offhand: slot.length, weapons: weapons.map((e) => e.it.n), usable: usable.length, weapon: weapon && weapon.id };
        }""")
        assert shaman["offhand"] > 0 and shaman["usable"] > 0, shaman
        assert not shaman["weapons"], "armas de una mano en offhand de Shaman Elemental: " + str(shaman["weapons"])
        assert shaman["weapon"], "falta un arma de una mano usable en mainhand de Shaman Elemental"

        shaman_set = page.evaluate("""() => {
          const sp = DATA.specs["Shaman|Elemental"];
          state.cls = sp.cls; state.spec = sp.name; state.level = 80; state.faction = "horde";
          state.gear = {};
          const p = candidates(sp);
          const weapon = (p.mainhand || []).find((e) => e.usable && e.it.s === "onehand");
          setEquipped("offhand", weapon.id);
          const rejected = !state.gear[gearKey()] || !state.gear[gearKey()].offhand;
          setEquipped("mainhand", weapon.id);
          return { rejected, mainhand: state.gear[gearKey()] && state.gear[gearKey()].mainhand };
        }""")
        assert shaman_set["rejected"], "setEquipped aceptó un arma de una mano en offhand de Shaman Elemental"
        assert shaman_set["mainhand"] == shaman["weapon"], shaman_set

        # Paladin Protection: puede equipar escudo, dos manos y tela en «Mi equipo actual»,
        # pero no un arma de una mano en el offhand.
        paladin = page.evaluate("""() => {
          const sp = DATA.specs["Paladin|Protection"];
          state.cls = sp.cls; state.spec = sp.name; state.level = 80; state.faction = "horde";
          state.gear = {}; persist();
          const p = candidates(sp);
          const shield = (p.offhand || []).find((e) => e.usable && e.it.at === "Shield");
          const onehand = (p.mainhand || []).find((e) => e.usable && e.it.s === "onehand");
          const twohand = (p.mainhand || []).find((e) => e.usable && e.it.s === "twohand");
          const cloth = (p.chest || []).find((e) => e.usable && e.it.at === "Cloth");
          return { shield: shield && shield.id, onehand: onehand && onehand.id, twohand: !!twohand, cloth: !!cloth };
        }""")
        assert paladin["shield"] and paladin["onehand"], paladin
        assert paladin["twohand"] and paladin["cloth"], paladin
        paladin_set = page.evaluate("""(ids) => {
          const sp = DATA.specs["Paladin|Protection"];
          state.cls = sp.cls; state.spec = sp.name; state.level = 80; state.faction = "horde";
          state.gear = {}; persist();
          setEquipped("offhand", ids.onehand);
          const rejected = !state.gear[gearKey()] || !state.gear[gearKey()].offhand;
          setEquipped("offhand", ids.shield);
          return { rejected, offhand: state.gear[gearKey()] && state.gear[gearKey()].offhand };
        }""", paladin)
        assert paladin_set["rejected"], "setEquipped aceptó arma de una mano en offhand de Paladin Protection"
        assert paladin_set["offhand"] == paladin["shield"], paladin_set

        # Warrior Arms nivel 20: no ofrece ni acepta Shadowmourne (nivel 80).
        arms = page.evaluate("""() => {
          const sp = DATA.specs["Warrior|Arms"];
          state.cls = sp.cls; state.spec = sp.name; state.level = 20; state.faction = "horde";
          state.gear = {}; persist();
          const p = candidates(sp);
          const shadow = (p.mainhand || []).find((e) => e.it.n === "Shadowmourne");
          setEquipped("mainhand", "49623");
          const rejected = !state.gear[gearKey()] || !state.gear[gearKey()].mainhand;
          const stored = localStorage.getItem("wotlk-gear-equipped") || "";
          const valid = (p.mainhand || []).find((e) => e.usable);
          setEquipped("mainhand", valid.id);
          const saved = JSON.parse(localStorage.getItem("wotlk-gear-equipped") || "{}");
          return {
            shadow: shadow && shadow.usable,
            rejected,
            leaked: stored.includes("49623"),
            valid: valid.id,
            saved: state.gear[gearKey()] && state.gear[gearKey()].mainhand,
            persistedValid: validateGearEntry("mainhand", saved[gearKey()] && saved[gearKey()].mainhand, sp, 20),
          };
        }""")
        assert not arms["shadow"], "Shadowmourne figura como usable a nivel 20"
        assert arms["rejected"] and not arms["leaked"], arms
        assert arms["saved"] == arms["valid"] and arms["persistedValid"], arms

        # Editor: las sugerencias ocultan candidatos por encima del nivel y armas inválidas.
        page.evaluate("""() => {
          const sp = DATA.specs["Warrior|Arms"];
          state.cls = sp.cls; state.spec = sp.name; state.level = 20; state.faction = "horde";
          state.gear = {}; render();
        }""")
        page.locator("#eq-mainhand").focus()
        page.locator("#eq-mainhand").fill("Shadowmourne")
        page.wait_for_timeout(100)
        sug = page.evaluate("""() => {
          const inp = document.querySelector('#eq-mainhand');
          const ul = inp.parentNode.querySelector('.eq-sug');
          return { hidden: ul.hidden, text: ul.textContent };
        }""")
        assert "Shadowmourne" not in sug["text"], "el editor ofrece Shadowmourne a nivel 20"

        page.evaluate("""() => {
          const sp = DATA.specs["Shaman|Elemental"];
          state.cls = sp.cls; state.spec = sp.name; state.level = 80; state.faction = "horde";
          state.gear = {}; render();
        }""")
        page.locator("#eq-offhand").focus()
        page.locator("#eq-offhand").fill("Claw of the Frost Wyrm")
        page.wait_for_timeout(100)
        sug = page.evaluate("""() => {
          const inp = document.querySelector('#eq-offhand');
          const ul = inp.parentNode.querySelector('.eq-sug');
          return { hidden: ul.hidden, text: ul.textContent };
        }""")
        assert "Claw of the Frost Wyrm" not in sug["text"], "el editor ofrece un arma de una mano en offhand de Shaman Elemental"

        assert not errors, errors
        browser.close()
    print("editor_validation ok: Shaman Elemental, Paladin Protection, Warrior Arms")


if __name__ == "__main__":
    main()
