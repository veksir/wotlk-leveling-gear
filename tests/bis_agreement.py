"""Coincidencia del BiS calculado con las guías curadas de T10 (Icy Veins): umbrales mínimos para no retroceder."""
from playwright.sync_api import sync_playwright
from _serve import page_url

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1360, "height": 900})
    page.goto(page_url(), wait_until="load")
    page.wait_for_function("!!document.querySelector('#bisGrid .bis-card')", timeout=20000)
    r = page.evaluate("""() => { const ph = BIS_TABS.find((t) => t.key === 'T10'); let n = 0, top1 = 0, top3 = 0, absent = 0;
      for (const key of Object.keys(DATA.specs)) { const [c, s] = key.split('|'); state.cls = c; state.spec = s; state.faction = 'alliance'; state.level = 80; state.bisGuide = false; bisCache.clear();
        const ref = bisGuideFor(ph); if (!ref) continue;
        bisData(ph).rows.forEach((r) => { if (r.pair) return; const ids = ref[r.slot === 'relic' ? 'ranged' : r.slot]; if (!ids || !ids.length) return;
          const g = gearItem(ids[0]); if (!g) return; const f = itemFactions(g); if (!f.has('both') && !f.has('alliance')) return;
          const pos = r.list.map((e) => e.it.n).indexOf(g.n); n++; if (pos === 0) top1++; if (pos >= 0 && pos < 3) top3++; if (pos < 0) absent++; }); }
      return { n, top1, top3, absent }; }""")
    assert r["n"] > 300, r
    assert r["top1"] / r["n"] >= 0.65, r
    assert r["top3"] / r["n"] >= 0.90, r
    assert r["absent"] <= 15, r
    browser.close()
print("bis_agreement ok: %d slots, BiS exacto %.0f %%, en el top 3 %.0f %%, ausentes %d" % (r["n"], 100 * r["top1"] / r["n"], 100 * r["top3"] / r["n"], r["absent"]))
