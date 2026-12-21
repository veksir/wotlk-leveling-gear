"""Ninguna lista (ranking, emblemas, PvP) debe recomendar piezas restringidas a la otra facción (restricción de raza)."""
from playwright.sync_api import sync_playwright
from _serve import page_url

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1360, "height": 900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(page_url(), wait_until="load")
    page.wait_for_function("!!document.querySelector('#bisGrid .bis-card')", timeout=20000)
    stats = page.evaluate("""() => { let fac = 0, lists = 0; for (const id in GEAR_ITEMS) if (GEAR_ITEMS[id].fac) fac++;
      const leaks = [];
      for (const key of Object.keys(DATA.specs)) { const [c, s] = key.split('|');
        for (const f of ['alliance', 'horde']) { state.cls = c; state.spec = s; state.faction = f; state.level = 80; bisCache.clear();
          for (const ph of BIS_TABS) bisData(ph).rows.forEach((r) => r.list.forEach((e) => { lists++; if (e.it.fac && e.it.fac !== f && leaks.length < 6) leaks.push(key + ' ' + f + ' ' + e.it.n); })); } }
      return { fac, lists, leaks }; }""")
    assert stats["fac"] > 1000, stats
    assert not stats["leaks"], stats["leaks"]
    leaks = page.evaluate("""() => { const byName = {}; for (const id in GEAR_ITEMS) (byName[GEAR_ITEMS[id].n] = byName[GEAR_ITEMS[id].n] || []).push(GEAR_ITEMS[id]);
      const out = [];
      for (const key of ['Paladin|Protection', 'Warrior|Arms', 'Mage|Fire', 'Priest|Holy']) { const [c, s] = key.split('|');
        for (const f of ['alliance', 'horde']) { state.cls = c; state.spec = s; state.faction = f; state.level = 80; state.embTypes = []; state.pvpTypes = []; state.embAllSpecs = true; state.pvpAllSpecs = true; render();
          for (const grid of ['#emblemGrid', '#pvpGrid']) document.querySelectorAll(grid + ' .bis-name').forEach((a) => {
            const its = byName[a.textContent] || []; if (its.length && its.every((i) => i.fac && i.fac !== f) && out.length < 6) out.push(key + ' ' + f + ' ' + a.textContent); }); } }
      return out; }""")
    assert not leaks, leaks
    # Quel'Delar (cadena de misiones del Battered Hilt): lo consiguen ambas facciones; el dato de raza de Wowhead
    # (solo elfo de sangre) no debe esconderla a la Alianza. Es el mejor arma a dos manos pre-raid de Retribución.
    quel = page.evaluate("""() => { const out = { fac: [], top: [] };
      for (const id in GEAR_ITEMS) if (GEAR_ITEMS[id].n.startsWith("Quel'Delar") && GEAR_ITEMS[id].fac) out.fac.push(GEAR_ITEMS[id].n);
      state.cls = 'Paladin'; state.spec = 'Retribution'; state.level = 80;
      for (const f of ['alliance', 'horde']) { state.faction = f; bisCache.clear();
        for (const key of ['F80', 'PR', 'T7']) { const r = bisData(BIS_TABS.find((t) => t.key === key)).rows.find((x) => x.slot === 'mainhand' || x.slot === 'twohand');
          if (!r.list.some((e) => e.it.n === "Quel'Delar, Might of the Faithful")) out.top.push(f + ' ' + key); } }
      return out; }""")
    assert not quel["fac"], quel
    assert not quel["top"], "Quel'Delar debe estar en la lista de Retribución: " + str(quel["top"])
    assert not errors, errors
    browser.close()
print("factions ok: %d piezas con facción completa por raza, %d entradas de ranking sin fugas entre facciones" % (stats["fac"], stats["lists"]))
