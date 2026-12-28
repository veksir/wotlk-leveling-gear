"""Secciones «Equipo de emblemas», «Equipo PvP», panel de gemas por color y navegación (nivel 80, 3.3.5)."""
import re
from playwright.sync_api import sync_playwright
from _serve import page_url

URL = page_url()
SET = """([c, s, f]) => { state.cls = c; state.spec = s; state.faction = f || 'alliance'; state.level = 80;
  state.embTypes = []; state.pvpTypes = []; state.embOnlyPhase = false; state.embAllSpecs = false; state.pvpAllSpecs = false;
  persist(); render(); }"""
CARD = """(slot) => [...document.querySelectorAll('%s .bis-card')].filter(c => c.querySelector('h3').textContent === slot)
  .map(c => [...c.querySelectorAll('li')].map(l => ({ name: l.querySelector('.bis-name').textContent, text: l.textContent.replace(/\\s+/g, ' ') })))[0] || []"""


def pct(text):
    m = re.search(r"([+−-])\s*(\d+(?:[.,]\d+)?)\s*%", text)
    return None if not m else (-1 if m.group(1) in "−-" else 1) * float(m.group(2).replace(",", "."))


with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1360, "height": 1000})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(URL, wait_until="load")
    page.wait_for_function("!!document.querySelector('#bisGrid .bis-card')", timeout=20000)

    # --- Paladín Protección: lista completa, ordenada, solo piezas de la especialidad ---
    page.evaluate(SET, ["Paladin", "Protection"])
    emblem = lambda slot: page.evaluate(CARD % "#emblemGrid", slot)
    pvp = lambda slot: page.evaluate(CARD % "#pvpGrid", slot)
    names = [x["name"] for x in emblem("Hombros")]
    assert "Shoulderplates of Enduring Order" in names, names
    assert not any("Aegis Shoulderplates" in n for n in names), "piezas de Retribución en un tanque: " + str(names)
    assert emblem("Reliquia de clase"), "la reliquia de clase debe tener opciones de emblemas"
    shoulders = {x["name"]: x["text"] for x in emblem("Hombros")}
    assert "45 emblemas" in shoulders["Shoulderplates of Enduring Order"], shoulders
    assert "60 emblemas" in shoulders["Lightsworn Shoulderguards"], shoulders
    assert any("Verdigris Chain Belt" in x["name"] and "60 emblemas" in x["text"] for x in emblem("Cintura")), "cintura de Escarcha = 60"
    all_names = " ".join(x["name"] for sl in ("Cabeza", "Hombros", "Pecho", "Manos", "Piernas") for x in emblem(sl))
    assert "Turalyon's" in all_names and "Liadrin's" not in all_names, "set T9 de la otra facción: " + all_names
    page.evaluate(SET, ["Paladin", "Protection", "horde"])
    all_names = " ".join(x["name"] for sl in ("Cabeza", "Hombros", "Pecho", "Manos", "Piernas") for x in emblem(sl))
    assert "Liadrin's" in all_names and "Turalyon's" not in all_names, "set T9 de la otra facción: " + all_names
    page.evaluate(SET, ["Paladin", "Protection"])
    assert emblem("Espalda"), "Espalda debe tener opciones de emblemas"
    assert page.locator("#emblemFilter button[data-emb]").count() >= 4
    src_info = page.evaluate("""() => {
      const d = (id) => obtainInfo(DATA.items[id]).detail;
      return { emblem: d('47698'), frost: d('50860'), rep: d('44073'), gold: d('44935'), ring: d('45688'), token: d('39493'), trophy: d('47768') };
    }""")
    assert "Emblema de Triunfo ×45" in src_info["emblem"], src_info
    assert "Emblema de Escarcha ×60" in src_info["frost"], src_info
    assert "Reputación" in src_info["rep"] and "Tanak" in src_info["rep"] and " g" in src_info["rep"], src_info
    assert "Oro" in src_info["gold"] and "Harold Winston" in src_info["gold"] and " g" in src_info["gold"], src_info
    assert "Oro" in src_info["ring"] and "Band of the Kirin Tor" in src_info["ring"], src_info
    assert "Ficha de T7 ×1" in src_info["token"] and "Emblema de Heroísmo" not in src_info["token"], src_info
    assert "Emblema de Triunfo ×45" in src_info["trophy"] and "Trofeo del Cruzado ×1" in src_info["trophy"], src_info
    page.evaluate("() => { state.lang = 'en'; persist(); }")
    en_info = page.evaluate("() => ({ emblem: obtainInfo(DATA.items['47698']).detail, rep: obtainInfo(DATA.items['44073']).detail, token: obtainInfo(DATA.items['39493']).detail, trophy: obtainInfo(DATA.items['47768']).detail })")
    assert "Emblem of Triumph ×45" in en_info["emblem"] and "Reputation" in en_info["rep"], en_info
    assert "Tier 7 token ×1" in en_info["token"] and "Trophy of the Crusade ×1" in en_info["trophy"], en_info
    page.evaluate("() => { state.lang = 'es'; persist(); }")

    # comparación con el equipo puesto y orden descendente
    page.evaluate("""() => { const id = Object.keys(GEAR_ITEMS).filter(i => GEAR_ITEMS[i].n === 'Shoulderplates of Frozen Blood')
      .sort((a, b) => GEAR_ITEMS[b].ilvl - GEAR_ITEMS[a].ilvl)[0];
      const k = gearKey(); state.gear[k] = state.gear[k] || {}; state.gear[k].shoulder = id; persist(); render(); }""")
    rows = emblem("Hombros")
    values = [pct(r["text"]) for r in rows]
    assert all(v is not None for v in values), [(r["name"], r["text"][:70]) for r, v in zip(rows, values) if v is None]
    assert values == sorted(values, reverse=True), "la lista debe ir de mejor a peor: " + str(values)
    assert "Shoulderplates of Frozen Blood" in page.locator("#emblemGrid .bis-card", has_text="Hombros").first.inner_text()

    # filtro por tipo de emblema (uno y varios)
    page.locator('#emblemFilter button[data-emb="triumph"]').click()
    page.wait_for_timeout(150)
    rows = emblem("Hombros")
    assert rows and all("Emblema de Triunfo" in r["text"] for r in rows), rows
    page.locator('#emblemFilter button[data-emb="conquest"]').click()
    page.wait_for_timeout(150)
    texts = " ".join(r["text"] for r in emblem("Manos"))
    assert "Emblema de Triunfo" in texts and "Emblema de Conquista" in texts and "Emblema de Valor" not in texts and "Emblema de Heroísmo" not in texts
    page.locator('#emblemFilter button[data-emb="*"]').click()

    # interruptores
    base = int(re.match(r"(\d+)", page.locator("#emblemCount").inner_text()).group(1))
    page.locator("#embOnlyPhase").check()
    only = int(re.match(r"(\d+)", page.locator("#emblemCount").inner_text()).group(1))
    page.locator("#embOnlyPhase").uncheck()
    page.locator("#embAllSpecs").check()
    allsp = int(re.match(r"(\d+)", page.locator("#emblemCount").inner_text()).group(1))
    page.locator("#embAllSpecs").uncheck()
    assert only <= base < allsp, (only, base, allsp)

    # --- PvP: costos y separación honor / arena ---
    page.evaluate(SET, ["Warrior", "Arms"])
    helm = " ".join(r["text"] for r in pvp("Cabeza") if "Wrathful" in r["name"])
    assert "2.370 puntos de arena" in helm and "rating 1950" in helm, helm
    girdle = " ".join(r["text"] for r in pvp("Cintura") if "Furious" in r["name"])
    assert "49.600 honor" in girdle, girdle
    page.locator('#pvpFilter button[data-pvp="honor"]').click()
    page.wait_for_timeout(150)
    for slot in ("Cabeza", "Cintura", "Cuello", "Abalorios"):
        for r in pvp(slot):
            assert "honor" in r["text"] and "puntos de arena" not in r["text"], (slot, r)
    page.locator('#pvpFilter button[data-pvp="*"]').click()
    page.locator('#pvpFilter button[data-pvp="arena"]').click()
    page.wait_for_timeout(150)
    for r in pvp("Cabeza"):
        assert "puntos de arena" in r["text"] and "honor" not in r["text"].replace("Sin dato", ""), r
    page.locator('#pvpFilter button[data-pvp="*"]').click()
    page.locator('#pvpFilter button[data-pvp="wg"]').click()
    page.wait_for_timeout(150)
    wg_head = pvp("Cabeza")
    assert wg_head and all("Titan-Forged" in r["name"] and "Wintergrasp" in r["text"] for r in wg_head), wg_head
    assert any("25 marcas de Wintergrasp" in r["text"] and "Marshal Magruder" in r["text"] for r in pvp("Cuello")), pvp("Cuello")
    assert any("40 marcas de Wintergrasp" in r["text"] and "Knight Dameron" in r["text"] for r in pvp("Cabeza")), wg_head
    assert any("15 marcas de Wintergrasp" in r["text"] for r in pvp("Pies"))
    page.evaluate(SET, ["Warrior", "Arms", "horde"])
    page.locator('#pvpFilter button[data-pvp="wg"]').click()
    page.wait_for_timeout(150)
    assert any("Stone Guard Mukar" in r["text"] for r in pvp("Cabeza")) and not any("Dameron" in r["text"] for r in pvp("Cabeza"))
    page.evaluate(SET, ["Warrior", "Arms"])
    page.locator('#pvpFilter button[data-pvp="wg"]').click()
    page.locator('#pvpFilter button[data-pvp="*"]').click()
    medallions = " ".join(r["name"] for r in pvp("Abalorios"))
    assert "Medallion of the Alliance" in medallions and "of the Horde" not in medallions, medallions

    # --- PvP honor: precios reales de Furious 232 (EVOWOW) ---
    page.evaluate(SET, ["Death Knight", "Unholy"])
    dk_shoulders = {r["name"]: r["text"] for r in pvp("Hombros")}
    row = dk_shoulders["Furious Gladiator's Plate Shoulders"]
    assert "34.700 honor" in row and "50 Emblema de Triunfo" in row and "28.800" not in row, row
    costs = page.evaluate("""() => [['40827', 'head'], ['40787', 'chest'], ['40848', 'legs'], ['40868', 'shoulder'], ['40809', 'hands']]
      .map(([id, slot]) => { const c = pvpCostOf(DATA.items[id]); return [id, slot, c.cost && c.cost.honor, c.emblem && c.emblem.n]; })""")
    assert costs == [["40827", "head", 54500, 75], ["40787", "chest", 54500, 75], ["40848", "legs", 34700, 75],
                     ["40868", "shoulder", 34700, 50], ["40809", "hands", 43300, 50]], costs

    # --- gemas: una gema solo azul no sale en ranuras roja ni amarilla ---
    page.evaluate(SET, ["Paladin", "Protection"])
    cols = page.evaluate("""() => [...document.querySelectorAll('.gem-ref .bis-card')].map(c => c.querySelector('h3').textContent + ': ' +
      [...c.querySelectorAll('.gem-link')].map(a => a.textContent).join(' | '))""")
    joined = " ## ".join(cols)
    for col in cols:
        if col.startswith(("Roja", "Amarilla")):
            assert "Solid Majestic Zircon" not in col, col
    assert any(c.startswith("Azul") and "Solid Majestic Zircon" in c for c in cols), joined

    # --- navegación y nivel < 80 ---
    assert page.locator('#jump a[data-j="emblem"]').is_visible() and page.locator('#jump a[data-j="pvp"]').is_visible()
    page.evaluate("() => { state.level = 60; persist(); render(); }")
    assert page.locator("#emblemPanel").is_hidden() and page.locator("#pvpPanel").is_hidden()
    assert page.locator('#jump a[data-j="emblem"]').is_hidden()

    # --- las 31 especialidades, en español e inglés, sin errores ni textos rotos ---
    specs = page.evaluate("() => Object.keys(DATA.specs)")
    for lang in ("es", "en"):
        page.evaluate("(l) => { state.lang = l; persist(); }", lang)
        for key in specs:
            cls, spec = key.split("|")
            page.evaluate(SET, [cls, spec, "horde"])
            for pid in ("#emblemPanel", "#pvpPanel"):
                txt = page.locator(pid).inner_text()
                assert "undefined" not in txt and "NaN" not in txt and "[object" not in txt, (lang, key, pid)
        heading = page.locator("#emblemHeading").inner_text() + "|" + page.locator("#pvpHeading").inner_text()
        assert heading == ("Equipo de emblemas|Equipo PvP" if lang == "es" else "Emblem gear|PvP gear"), heading
    page.evaluate("() => { state.lang = 'es'; persist(); }")

    # --- móvil: sin desbordamiento horizontal ---
    mob = browser.new_page(viewport={"width": 390, "height": 844})
    mob.on("pageerror", lambda e: errors.append(str(e)))
    mob.goto(URL, wait_until="load")
    mob.wait_for_function("!!document.querySelector('#emblemGrid .bis-card')", timeout=20000)
    mob.evaluate(SET, ["Paladin", "Protection"])
    over = mob.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    assert over <= 1, "desbordamiento horizontal en móvil: %s px" % over

    assert not errors, errors
    browser.close()
print("emblems_pvp ok: emblemas ordenados y filtrados, PvP con costos, gemas por color, 31 especialidades en es/en, móvil")
