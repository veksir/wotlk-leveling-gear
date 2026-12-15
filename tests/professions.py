"""Piezas fabricadas: las BoP (solo las usa quien tiene la profesión) se ocultan salvo que se marque «Mis profesiones»."""
from playwright.sync_api import sync_playwright
from _serve import page_url

URL = page_url()
COUNT = """() => { const out = { bop: [], boe: 0 };
  for (const key of Object.keys(DATA.specs)) {
    const [c, s] = key.split('|'); state.cls = c; state.spec = s; state.faction = 'alliance'; state.level = 80;
    for (const ph of BIS_TABS) {
      const d = bisData(ph);
      d.rows.forEach((r) => r.list.forEach((e) => { const sr = e.it.src || {};
        if (sr.t === 'Craft' && sr.bop) out.bop.push(key + ' ' + ph.key + ' ' + e.it.n);
        if (sr.t === 'Craft' && !sr.bop) out.boe++; }));
    }
  }
  return out; }"""

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1360, "height": 1000})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(URL, wait_until="load")
    page.wait_for_function("!!document.querySelector('#bisGrid .bis-card')", timeout=20000)

    # datos: las fabricadas ya no figuran como «banda probable» ni «otra fuente»
    stats = page.evaluate("""() => { let craft = 0, bop = 0, bad = 0;
      for (const id in GEAR_ITEMS) { const s = GEAR_ITEMS[id].src; if (s.t === 'Craft') { craft++; if (s.bop) bop++; if (!s.sk) bad++; } }
      return { craft, bop, bad }; }""")
    assert stats["craft"] > 1200 and stats["bop"] > 250 and stats["bad"] == 0, stats

    # sin profesiones marcadas: ninguna pieza BoP en los rankings de ninguna especialidad/etapa
    page.evaluate("() => { state.profs = []; bisCache.clear(); candCache.key = ''; }")
    res = page.evaluate(COUNT)
    assert not res["bop"], res["bop"][:5]

    # con todas las profesiones marcadas aparecen piezas BoP en algún ranking
    page.evaluate("() => { state.profs = PROFS.map((p) => p[0]); bisCache.clear(); candCache.key = ''; }")
    res_all = page.evaluate(COUNT)
    assert res_all["bop"], "marcar las profesiones debe permitir piezas BoP"
    page.evaluate("() => { state.profs = []; bisCache.clear(); candCache.key = ''; }")

    # control en pantalla: botones, persistencia y texto de la fuente
    page.evaluate("() => { state.cls = 'Warrior'; state.spec = 'Arms'; state.level = 80; persist(); render(); }")
    assert page.locator("#profs button").count() == 8
    assert page.locator("#profs").is_visible(), "el selector de profesiones debe verse sin abrir «Más opciones»"
    assert "no se muestran" in page.locator("#profHint").inner_text()
    page.locator('#profs button[data-prof="164"]').click()
    assert page.locator('#profs button[data-prof="164"]').get_attribute("aria-pressed") == "true"
    assert page.evaluate("() => localStorage.getItem(STORE.profs)") == "[164]"
    assert "Herrería" in page.locator("#profHint").inner_text() and "no se muestran" not in page.locator("#profHint").inner_text()
    # varios clics seguidos: respuesta inmediata en los botones y un solo recálculo
    t = page.evaluate("""() => { const a = performance.now(); ['165', '197', '755'].forEach((id) => document.querySelector('#profs button[data-prof="' + id + '"]').click()); return performance.now() - a; }""")
    assert t < 150, "los botones de profesión deben responder al instante: %d ms" % t
    page.wait_for_timeout(1500)
    assert page.evaluate("() => localStorage.getItem(STORE.profs)") == "[164,165,197,755]"
    page.evaluate("() => { state.profs = [164]; persist(); renderProfs(); }")
    info = page.evaluate("() => { const id = Object.keys(GEAR_ITEMS).find((i) => GEAR_ITEMS[i].src.t === 'Craft' && GEAR_ITEMS[i].src.bop && GEAR_ITEMS[i].src.sk === 164); return obtainInfo(GEAR_ITEMS[id]); }")
    assert info["kind"] == "Profesión" and "Herrería" in info["detail"] and "solo para quien" in info["detail"], info
    info = page.evaluate("() => { const id = Object.keys(GEAR_ITEMS).find((i) => GEAR_ITEMS[i].src.t === 'Craft' && !GEAR_ITEMS[i].src.bop); return obtainInfo(GEAR_ITEMS[id]); }")
    assert "BoE" in info["detail"], info
    page.locator('#profs button[data-prof="164"]').click()
    assert page.evaluate("() => localStorage.getItem(STORE.profs)") == "[]"
    assert not errors, errors
    browser.close()
print("professions ok: %d fabricadas (%d BoP) fuera de los rankings salvo que marques la profesión" % (stats["craft"], stats["bop"]))
