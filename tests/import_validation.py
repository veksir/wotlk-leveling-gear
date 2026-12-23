"""Validación de equipo importado por texto, hash, WowSims y persistencia.

Uso: python tests/import_validation.py   (requiere tolltip.html construido y Playwright).
"""
import base64
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
from _serve import page_url

URL = page_url()
WAIT = "typeof validateGearEntry === 'function' && typeof persist === 'function'"


def hash_link(payload):
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    return "#eq=" + base64.b64encode(raw).decode("ascii")


def main():
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1360, "height": 1000})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(URL, wait_until="load")
        page.evaluate("localStorage.clear()")
        page.reload(wait_until="load")
        page.wait_for_function(WAIT, timeout=30000)
        page.wait_for_timeout(300)

        r = page.evaluate("""() => {
          const arms = DATA.specs['Warrior|Arms'], prot = DATA.specs['Paladin|Protection'], mage = DATA.specs['Mage|Frost'];
          return {
            chestAsHead: validateGearEntry('head', '49816', prot, 80),
            chestAsChest: validateGearEntry('chest', '49816', prot, 80),
            shadow25: validateGearEntry('mainhand', '49623', arms, 25),
            shadow80: validateGearEntry('mainhand', '49623', arms, 80),
            rock40: validateGearEntry('mainhand', '9413', arms, 40),
            rock39: validateGearEntry('mainhand', '9413', arms, 39),
            wrongClass: validateGearEntry('head', '46175', arms, 80),
            palHead: validateGearEntry('head', '46175', prot, 80),
            magePlate: validateGearEntry('head', '46175', mage, 80),
            allianceOnHorde: validateGearEntry('mainhand', '25603', arms, 80, 'horde'),
            hordeOnHorde: validateGearEntry('mainhand', '25608', arms, 80, 'horde'),
            relicSlot: validateGearEntry('relic', '40707', prot, 80),
            chestAsRelic: validateGearEntry('relic', '49816', prot, 80)
          };
        }""")
        assert r == {
            "chestAsHead": False, "chestAsChest": True, "shadow25": False, "shadow80": True,
            "rock40": True, "rock39": False, "wrongClass": False, "palHead": True,
            "magePlate": False, "allianceOnHorde": False, "hordeOnHorde": True,
            "relicSlot": True, "chestAsRelic": False
        }, r

        def set_spec(cls, spec, level):
            page.evaluate("""({cls, spec, level}) => {
              state.cls = cls; state.spec = spec; state.level = level; state.faction = 'horde';
              state.gear = {}; state.gems = {}; persist(); render();
            }""", {"cls": cls, "spec": spec, "level": level})
            page.wait_for_timeout(200)

        def apply_text(text):
            page.locator("#eqImport").click()
            page.locator("#eqText").fill(text)
            page.locator("#eqApply").click()
            page.wait_for_timeout(300)

        def msg_text():
            return page.evaluate("document.getElementById('eqIoMsg').textContent")

        def stored_gear():
            return page.evaluate("JSON.parse(localStorage.getItem('wotlk-gear-equipped') || '{}')")

        # Un peto importado como cabeza se rechaza con aviso y no se guarda.
        set_spec("Paladin", "Protection", 80)
        apply_text("Cabeza: Blightborne Warplate (49816)")
        assert "sin reconocer" in msg_text(), msg_text()
        assert page.evaluate("equippedMap()") == {}, page.evaluate("equippedMap()")
        assert "49816" not in json.dumps(stored_gear()), stored_gear()

        # Mezcla válida e inválida: entra solo la válida y el estado guardado queda limpio.
        set_spec("Paladin", "Protection", 80)
        apply_text("Cabeza: Conqueror's Aegis Faceguard (46175)\nPecho: Shadowmourne (49623)")
        assert "Importadas 1 piezas; sin reconocer: 1" in msg_text(), msg_text()
        assert page.evaluate("equippedMap()") == {"head": "46175"}, page.evaluate("equippedMap()")
        assert stored_gear().get("Paladin|Protection") == {"head": "46175"}, stored_gear()

        # Shadowmourne a nivel 25 se rechaza; a nivel 80 el mismo objeto es válido.
        set_spec("Warrior", "Arms", 25)
        apply_text("Mano principal: Shadowmourne (49623)")
        assert "sin reconocer" in msg_text(), msg_text()
        assert page.evaluate("equippedMap()") == {}, page.evaluate("equippedMap()")
        assert "49623" not in json.dumps(stored_gear()), stored_gear()
        set_spec("Warrior", "Arms", 40)
        apply_text("Mano principal: The Rockpounder (9413)")
        assert "Importadas 1 piezas" in msg_text(), msg_text()
        assert page.evaluate("equippedMap()") == {"mainhand": "9413"}, page.evaluate("equippedMap()")

        # Clase incorrecta en importación de texto.
        set_spec("Warrior", "Arms", 80)
        apply_text("Cabeza: Conqueror's Aegis Faceguard (46175)")
        assert "sin reconocer" in msg_text(), msg_text()
        assert page.evaluate("equippedMap()") == {}, page.evaluate("equippedMap()")

        # WowSims: un objeto ranged que no es reliquia no se traslada a relic.
        def wowsims(items):
            return json.dumps({"class": "paladin", "gear": {"items": items}})

        items = [{"id": 0, "gems": [0]} for _ in range(17)]
        items[0] = {"id": 46175, "gems": [0]}
        items[16] = {"id": 49816, "gems": [0]}
        set_spec("Paladin", "Protection", 80)
        apply_text(wowsims(items))
        assert "Importadas 1 piezas y 0 gemas; sin reconocer: 1" in msg_text(), msg_text()
        assert page.evaluate("equippedMap()") == {"head": "46175"}, page.evaluate("equippedMap()")
        assert page.evaluate("Object.keys(state.gems[gearKey()] || {}).join(',')") == "head"
        assert "49816" not in json.dumps(stored_gear()), stored_gear()

        # WowSims: una reliquia real sí se traslada de ranged a relic.
        items = [{"id": 0, "gems": [0]} for _ in range(17)]
        items[16] = {"id": 40707, "gems": [0]}
        set_spec("Paladin", "Protection", 80)
        apply_text(wowsims(items))
        assert "Importadas 1 piezas y 0 gemas" in msg_text(), msg_text()
        assert page.evaluate("equippedMap()") == {"relic": "40707"}, page.evaluate("equippedMap()")

        # Hash compartido: se omiten las entradas inválidas y se guarda solo lo válido.
        page.evaluate("localStorage.clear()")
        payload = {"c": "Paladin", "s": "Protection", "f": "horde", "l": 80, "g": {"head": "49816", "chest": "49816"}}
        page.evaluate("(h) => { location.hash = h; }", hash_link(payload))
        page.reload(wait_until="load")
        page.wait_for_function(WAIT, timeout=30000)
        page.wait_for_timeout(300)
        assert page.evaluate("equippedMap()") == {"chest": "49816"}, page.evaluate("equippedMap()")
        assert "omitida" in msg_text(), msg_text()
        assert stored_gear().get("Paladin|Protection") == {"chest": "49816"}, stored_gear()

        # Persistencia directa: persist() no guarda entradas inválidas.
        page.evaluate("""() => {
          state.cls = 'Paladin'; state.spec = 'Protection'; state.level = 80;
          state.gear[gearKey()] = { head: '49816', chest: '49816' }; persist();
        }""")
        assert page.evaluate("equippedMap()") == {"chest": "49816"}, page.evaluate("equippedMap()")
        assert stored_gear().get("Paladin|Protection") == {"chest": "49816"}, stored_gear()

        # Persistencia al cargar: el estado inválido guardado se corrige con aviso.
        page.evaluate("""() => {
          localStorage.setItem('wotlk-gear-class', 'Paladin');
          localStorage.setItem('wotlk-gear-spec', 'Protection');
          localStorage.setItem('wotlk-gear-level', '80');
          localStorage.setItem('wotlk-gear-faction', 'horde');
          localStorage.setItem('wotlk-gear-lang', 'es');
          localStorage.setItem('wotlk-gear-equipped', JSON.stringify({ 'Paladin|Protection': { head: '49816', chest: '49816' } }));
        }""")
        page.reload(wait_until="load")
        page.wait_for_function(WAIT, timeout=30000)
        page.wait_for_timeout(300)
        assert page.evaluate("equippedMap()") == {"chest": "49816"}, page.evaluate("equippedMap()")
        assert "descartaron" in msg_text(), msg_text()
        assert stored_gear().get("Paladin|Protection") == {"chest": "49816"}, stored_gear()

        assert not errors, errors
        print("import_validation ok: texto, hash, WowSims, persistencia y validateGearEntry")
        browser.close()


if __name__ == "__main__":
    main()
