"""Prueba de las funciones extra: guía BiS (T10), plan de farmeo, gemas por pieza, pesos editables,
exportar/importar/compartir equipo, traducción de notas de gemas y tamaño del HTML comprimido.
Uso: python tests/extras.py   (requiere tolltip.html construido y Playwright)."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "tolltip.html"
from _serve import page_url
URL = page_url()
errors = []


def main():
    assert FILE.stat().st_size < 6_000_000, "tolltip.html debería ir comprimido y con todos los iconos incrustados (< 6 MB)"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1360, "height": 1000})
        page.add_init_script("localStorage.setItem('wotlk-gear-adv-open', '1')")
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
        page.goto(URL, wait_until="load")
        page.wait_for_function("typeof ICON_DATA === 'object' && Object.keys(ICON_DATA).length >= 2500", timeout=30000)
        assert page.evaluate("Object.keys(ICON_DATA).length >= 2500"), "faltan iconos incrustados (ICON_DATA)"
        page.wait_for_timeout(1500)
        page.evaluate("document.getElementById('rankDetails').open = true")
        page.get_by_role("button", name="Paladin", exact=True).click()
        page.get_by_role("button", name="Protection", exact=True).click()

        # 1. Guía de Icy Veins como BiS en T10 (y solo ahí)
        res = page.evaluate("""() => {
          const t10 = BIS_PHASES[4], t8 = BIS_PHASES[2];
          const ref = ENG.refBis['Paladin|Protection'].chest[0];
          const on = bisData(t10).rows.find((r) => r.slot === 'chest').list[0];
          const curatedT8 = bisData(t8).rows.some((r) => r.list.some((e) => e.curated));
          state.bisGuide = false; const off = bisData(t10).rows.some((r) => r.list.some((e) => e.curated)); state.bisGuide = true;
          return { ref, on: on.id, curated: on.curated === true, curatedT8, off };
        }""")
        assert res["on"] == res["ref"] and res["curated"] and not res["curatedT8"] and not res["off"], res
        page.locator("#bisTabs button", has_text="T10").click()
        assert page.locator("#bisGuideBox").is_visible()
        assert page.locator(".bis-guide-tag").count() >= 8
        page.locator("#bisGuide").uncheck()
        assert page.locator(".bis-guide-tag").count() == 0
        page.locator("#bisGuide").check()

        # 2. Ruta: sin equipo muestra qué conseguir primero; con el BiS puesto, no quedan mejoras y cubre el 100 %
        assert page.locator("#routeUpgrades .up-row").count() >= 12
        assert "Aún no indicaste tu equipo" in page.locator("#routeSummary").inner_text()
        assert page.locator("#bisPlan .farm-list li").count() >= 3
        res = page.evaluate("""() => {
          const d = bisData(BIS_PHASES[4]), g = {};
          d.rows.forEach((r) => { g[r.slot] = r.list[0].id; if (r.pair) g[r.slot.slice(0, -1) + '2'] = r.list[1].id; });
          state.gear[gearKey()] = g; render();
          return { summary: document.getElementById('routeSummary').innerText, ups: document.getElementById('routeUpgrades').textContent };
        }""")
        assert "100 %" in res["summary"] and "Sin mejoras en esta etapa" in res["ups"], res
        page.evaluate("state.gear[gearKey()] = {}; persist(); render();")

        # 3. Gemas por pieza: respeta o ignora el bonus según el valor
        txt = page.locator("#bisGrid").inner_text().lower()
        assert "respeta los colores" in txt or "ignora el bonus" in txt, txt[:200]

        # 4. Pesos editables: cambian el ranking y se pueden restablecer
        before = page.evaluate("bisData(BIS_PHASES[2]).rows.map((r) => r.list.map((e) => e.it.n).join(',')).join('|')")
        page.locator("#wDetails summary").click()
        inp = page.locator("#w_sta")
        assert inp.count() == 1
        inp.fill("0"); inp.dispatch_event("change"); page.wait_for_timeout(300)
        after = page.evaluate("bisData(BIS_PHASES[2]).rows.map((r) => r.list.map((e) => e.it.n).join(',')).join('|')")
        assert before != after, "el peso de Stamina a 0 debería cambiar el ranking de un tanque"
        assert page.evaluate("JSON.stringify(state.wOverride)") != "{}"
        page.locator("#wReset").click(); page.wait_for_timeout(300)
        assert page.evaluate("JSON.stringify(state.wOverride)") == "{}"
        assert page.evaluate("bisData(BIS_PHASES[2]).rows.map((r) => r.list.map((e) => e.it.n).join(',')).join('|')") == before

        # 5. Exportar, importar y compartir
        page.evaluate("""() => { state.level = 80; const d = bisData(BIS_PHASES[4]), g = {}; d.rows.forEach((r) => { g[r.slot] = r.list[0].id; if (r.pair) g[r.slot.slice(0, -1) + '2'] = r.list[1].id; }); state.gear[gearKey()] = g; render(); }""")
        want = page.evaluate("JSON.stringify(equippedMap())")
        page.locator("#eqExport").click(); page.wait_for_timeout(300)
        text = page.locator("#eqText").input_value()
        assert text.startswith("# WotLK Leveling Gear") and text.count("\\n") >= 12 or text.count("\n") >= 12, text[:200]
        page.evaluate("state.gear[gearKey()] = {}; persist(); render();")
        page.locator("#eqImport").click(); page.locator("#eqText").fill(text); page.locator("#eqApply").click(); page.wait_for_timeout(400)
        assert page.evaluate("JSON.stringify(equippedMap())") == want
        # importar por nombre y sin etiqueta
        page.evaluate("state.gear[gearKey()] = {}; persist(); render();")
        page.locator("#eqImport").click(); page.locator("#eqText").fill("Conqueror's Aegis Faceguard\nCabeza: Nombre inventado\nPecho: Blightborne Warplate"); page.locator("#eqApply").click(); page.wait_for_timeout(300)
        got = page.evaluate("Object.keys(equippedMap()).sort().join(',')")
        assert got == "chest,head", got
        assert "sin reconocer: 1" in page.locator("#eqIoMsg").inner_text()
        # enlace compartible
        page.evaluate("state.gear[gearKey()] = {}; persist(); render();")
        page.evaluate("""() => { const d = bisData(BIS_PHASES[4]); state.gear[gearKey()] = { head: d.rows[0].list[0].id }; render(); }""")
        link = page.evaluate("eqShareUrl()")
        want = page.evaluate("JSON.stringify(equippedMap())")
        page2 = browser.new_page(viewport={"width": 1360, "height": 1000})
        page2.add_init_script("localStorage.setItem('wotlk-gear-adv-open', '1')")
        page2.on("pageerror", lambda e: errors.append(str(e)))
        page2.goto(link, wait_until="domcontentloaded"); page2.wait_for_function("typeof state !== 'undefined'", timeout=30000); page2.wait_for_timeout(500)
        assert page2.evaluate("state.cls + '|' + state.spec") == "Paladin|Protection"
        assert page2.evaluate("JSON.stringify(equippedMap())") == want
        assert "#eq=" not in page2.url
        page2.close()
        page.evaluate("state.level = 20; state.gear[gearKey()] = {}; persist(); render();")

        # 6. Inglés: ninguna nota de gemas queda sin traducir y las 31 reglas existen
        res = page.evaluate("""() => {
          state.lang = 'en'; const bad = [];
          for (const k of Object.keys(DATA.specs)) {
            const ref = ENG.refGems[k];
            if (!ref.ruleEn || ES_MARK.test(ref.ruleEn.replace(/\\b(a|an)\\b/g, ''))) bad.push(k + ' regla');
            [].concat(ref.red, ref.yellow, ref.blue, ref.meta ? [ref.meta] : [], Object.values(ref.enchants)).forEach((g) => {
              const orig = (g.stats.match(/\\(([^)]*)\\)/g) || []).length, now = (noteText(g.stats).match(/\\(([^)]*)\\)/g) || []).length;
              if (orig !== now) bad.push(k + ' ' + g.name);
            });
          }
          state.lang = 'es'; return bad;
        }""")
        assert not res, res[:6]

        # 7. «Recién 80» primero y sin heroicas; PR ya las incluye
        res = page.evaluate("""() => {
          const heroic = (ph) => bisData(ph).rows.flatMap((r) => r.list).filter((e) => isHeroicOnlyDrop(e.it)).length;
          return { f80: heroic(BIS_TABS[0]), pr: heroic(BIS_PHASES[0]), first: BIS_TABS[0].key };
        }""")
        assert res["first"] == "F80" and res["f80"] == 0 and res["pr"] > 0, res

        res = page.evaluate("""() => {
          const bad = [];
          for (const key of Object.keys(DATA.specs)) {
            const [cls, spec] = key.split('|'); state.cls = cls; state.spec = spec;
            const d = bisData(BIS_TABS[0]);
            if (d.rows.length < 12) bad.push(key + ' filas ' + d.rows.length);
            if (d.rows.some((r) => r.list.length === 0 && r.slot !== 'offhand')) bad.push(key + ' slot vacío');
            if (d.rows.flatMap((r) => r.list).some((e) => isHeroicOnlyDrop(e.it) || (e.it.raid && e.it.ph > 0 && e.it.src && e.it.src.t === 'Drop' && e.it.raid))) bad.push(key + ' heroica o banda en Recién 80');
          }
          return bad;
        }""")
        assert not res, res[:8]
        page.get_by_role("button", name="Paladin", exact=True).click(); page.get_by_role("button", name="Protection", exact=True).click()

        # 7b. El BiS del equipo recomendado «Sin bandas, Fase Todas» también está en PR, salvo lo que espera a una banda (vendedores de Frost, botín de banda);
        #     las mazmorras de fases posteriores ya cuentan en PR, y el equipo de banda solo entra cuando abre su tier
        res = page.evaluate("""() => {
          const bad = [], pr = BIS_PHASES[0];
          for (const key of Object.keys(DATA.specs)) {
            const spec = DATA.specs[key], [c, s] = key.split('|'); state.cls = c; state.spec = s;
            for (const f of ['horde', 'alliance']) {
              state.faction = f;
              const sheet = computeGear(spec, { level: 80, faction: f, scope: 'noraid', phase: 0, pvp: false, fresh: false });
              bisCache.clear();
              const weapons = new Set(bisData(pr).rows.filter((x) => x.slot === 'mainhand' || x.slot === 'offhand').flatMap((x) => x.list.map((e) => e.it.n)));
              bisData(pr).rows.forEach((r) => { if (r.pair) return;
                const inPr = new Set(r.list.map((e) => e.it.n));
                if (r.slot === 'mainhand' || r.slot === 'offhand') weapons.forEach((n) => inPr.add(n)); // una daga puede ir en cualquiera de las dos manos
                const top = sheet.slots[r.slot].list[0]; if (top && !inPr.has(top.it.n) && !raidGated(top.it)) bad.push(key + ' ' + f + ' ' + r.slot + ' ' + top.it.n); });
            }
            state.faction = 'horde';
          }
          return bad;
        }""")
        assert not res, res[:6]
        res = page.evaluate("""() => {
          state.cls = 'Warrior'; state.spec = 'Protection'; bisCache.clear();
          const frost = Object.keys(DATA.items).find((i) => { const it = DATA.items[i]; return it.src && it.src.t === 'Vendor' && it.src.cur === 'frost' && it.s === 'chest' && it.sub === 'Plate'; });
          const has = (ph) => bisData(ph).rows.some((r) => r.list.some((e) => e.id === frost));
          return { frost: !!frost, early: BIS_PHASES.slice(0, 4).some(has), t10: has(BIS_PHASES[4]) };
        }""")
        assert res["frost"] and not res["early"], "los vendedores de Frost no deben aparecer antes de T10"
        res = page.evaluate("""() => {
          state.cls = 'Warrior'; state.spec = 'Protection'; bisCache.clear();
          const belt = Object.keys(DATA.items).find((i) => DATA.items[i].n === 'Titanium Links of Lore');
          const inTab = (ph) => bisData(ph).rows.some((r) => r.list.some((e) => e.it.n === 'Titanium Links of Lore'));
          // un objeto de banda de ICC (fase 4): ningún tier anterior a T10 lo muestra
          const icc = Object.keys(DATA.items).find((i) => { const it = DATA.items[i]; return it.raid && it.ph === 4 && it.s === 'waist' && it.sub === 'Plate' && it.ilvl >= 264; });
          const gated = BIS_PHASES.slice(0, 4).every((ph) => !bisData(ph).rows.some((r) => r.list.some((e) => e.id === icc)));
          bisFindShow(belt); const t1 = document.getElementById('bisFindOut').innerText;
          return { belt: inTab(BIS_PHASES[0]) && inTab(BIS_PHASES[1]), gated, icc: !!icc, t1, later: bisLater(bisData(BIS_PHASES[0]).rows.find((r) => r.slot === 'chest'), BIS_PHASES[0]).length };
        }""")
        assert res["belt"], "el cinturón de ToC (fase 4, sin banda) debe contar en PR y T7"
        assert res["icc"] and res["gated"], "el equipo de ICC no debe aparecer antes de T10"
        assert "Sí te sirve" in res["t1"] and "disponible desde PR" in res["t1"], res["t1"]
        assert res["later"] >= 1
        res = page.evaluate("""() => {
          state.cls = 'Mage'; state.spec = 'Fire'; bisCache.clear();
          const belt = Object.keys(DATA.items).find((i) => DATA.items[i].n === 'Titanium Links of Lore');
          bisFindShow(belt); return document.getElementById('bisFindOut').innerText;
        }""")
        assert "No te sirve" in res and "armadura" in res, res
        page.get_by_role("button", name="Warrior", exact=True).click(); page.get_by_role("button", name="Protection", exact=True).click()
        page.locator("#bisFind").fill("Titanium Links"); page.wait_for_timeout(300)
        assert page.locator("#bisFindList li").count() >= 1
        page.locator("#bisFind").press("Enter"); page.wait_for_timeout(300)
        assert "Titanium Links of Lore" in page.locator("#bisFindOut").inner_text() and page.locator("#bisFindList").is_hidden()
        page.locator("#bisTabs button", has_text="PR").click(); page.wait_for_timeout(300)
        assert page.locator(".bis-card .bis-later").count() >= 3
        page.get_by_role("button", name="Paladin", exact=True).click(); page.get_by_role("button", name="Protection", exact=True).click()

        # 8. Orden de secciones: a nivel 80 el BiS va antes del equipo recomendado; por debajo, después
        page.locator("#levelInput").fill("80"); page.locator("#levelInput").dispatch_event("change"); page.wait_for_timeout(500)
        order = page.evaluate("[...document.querySelector('main').children].map((e) => e.id || e.className.split(' ')[0]).join('>')")
        assert order.index("routePanel") < order.index("bisPanel") < order.index("gemPanel") < order.index("main") < order.index("lootPanel"), order
        assert page.evaluate("[...document.querySelectorAll('#jump a')].map((a) => a.dataset.j).join()") == "route,bis,emblem,pvp,gem,sheet,loot,top"
        page.locator("#levelInput").fill("60"); page.locator("#levelInput").dispatch_event("change"); page.wait_for_timeout(500)
        order = page.evaluate("[...document.querySelector('main').children].map((e) => e.id || e.className.split(' ')[0]).join('>')")
        assert order.index("main") < order.index("routePanel") < order.index("bisPanel") < order.index("gemPanel") < order.index("lootPanel"), order
        page.locator("#bisTabs button", has_text="Recién").click()
        assert page.locator("#bisGuideBox").is_hidden(), "la casilla de la guía solo debe verse en T10"
        page.locator("#bisTabs button", has_text="T10").click()
        assert page.locator("#bisGuideBox").is_visible()

        # 9. Opciones plegables con resumen y fuentes incrustadas (sin Google Fonts)
        assert "Sin bandas" in page.locator("#advState").inner_text()
        assert page.evaluate("""Promise.all([document.fonts.load('700 16px Alegreya'), document.fonts.load('400 16px "Alegreya Sans"')]).then((r) => r.every((f) => f.length > 0))"""), "las fuentes incrustadas no cargan"
        assert "fonts.googleapis" not in FILE.read_text(encoding="utf-8")

        # 10. Ruta: ninguna mejora real queda fuera de la lista (el cinturón de ToC aparece si llevas uno peor) y la etapa cambia el resultado
        res = page.evaluate("""() => {
          state.cls = 'Warrior'; state.spec = 'Protection'; state.faction = 'horde'; bisCache.clear();
          const spec = currentSpec(), w = weightsFor(spec, false, 80);
          const worse = Object.keys(DATA.items).find((i) => DATA.items[i].n === 'Waistguard of Living Iron');
          const belt = Object.keys(DATA.items).find((i) => DATA.items[i].n === 'Titanium Links of Lore');
          state.gear[gearKey()] = { waist: worse }; state.bisPhase = 'PR'; render();
          const data = bisData(BIS_PHASES[0]), row = data.rows.find((r) => r.slot === 'waist'), cur = rowCurrent(row, spec, w), ups = rowUpgrades(row, data, spec, w, cur);
          const names = new Set(ups.map((u) => u.it.n));
          const manual = (data.pools.waist || []).slice(0, 90).map((e) => e.it).filter((it) => !cur.names.has(it.n) && bisScore(spec, w, it) > cur.score * 1.03).map((it) => it.n);
          const html = document.getElementById('routeUpgrades').innerHTML;
          bisFindShow(belt);
          const find = document.getElementById('bisFindOut').innerText;
          state.bisPhase = 'F80'; render(); const f80 = document.getElementById('routeUpgrades').innerHTML;
          state.bisPhase = 'T10'; render(); const t10 = document.getElementById('routeUpgrades').innerHTML;
          state.gear[gearKey()] = {}; state.bisPhase = 'F80'; persist(); render();
          return { missing: manual.filter((n) => !names.has(n)), nUp: ups.length, inHtml: html.includes('Titanium Links of Lore'), find, differ: f80 !== t10,
                   allGain: ups.every((u) => u.gain >= 0.03) };
        }""")
        assert res["nUp"] >= 1 and not res["missing"] and res["allGain"], res
        assert res["inHtml"], "el cinturón debe aparecer en las mejoras de la etapa PR"
        assert "Frente a lo que llevas" in res["find"] and "Waistguard of Living Iron" in res["find"], res["find"]
        assert res["differ"]
        # el editor de equipo vive en el paso 1 a nivel 80 y vuelve al botín por debajo
        page.locator("#levelInput").fill("80"); page.locator("#levelInput").dispatch_event("change"); page.wait_for_timeout(500)
        assert page.evaluate("document.getElementById('eqPanel').parentElement.id") == "routeEqSlot"
        page.locator("#levelInput").fill("60"); page.locator("#levelInput").dispatch_event("change"); page.wait_for_timeout(500)
        assert page.evaluate("document.getElementById('eqPanel').parentElement.id") == "lootPanel"
        assert page.locator("#advNote").is_hidden()
        page.locator("#levelInput").fill("80"); page.locator("#levelInput").dispatch_event("change"); page.wait_for_timeout(500)
        assert page.locator("#advNote").is_visible()

        # 11. Lo que llevas puesto se marca en la ruta (con su puesto en el ranking) y en el ranking completo
        res = page.evaluate("""() => {
          state.cls = 'Paladin'; state.spec = 'Protection'; state.bisPhase = 'PR'; bisCache.clear();
          const d = bisData(BIS_PHASES[0]), head = d.rows.find((r) => r.slot === 'head'), neck = d.rows.find((r) => r.slot === 'neck');
          state.gear[gearKey()] = { head: head.list[0].id, neck: neck.list[1].id }; render();
          const route = document.getElementById('routeUpgrades').textContent + document.getElementById('routeSummary').innerText;
          const chips = document.querySelectorAll('#routeUpgrades .up-chip').length;
          const owned = document.querySelectorAll('#bisGrid li.owned').length, haves = document.querySelectorAll('#bisGrid .bis-have').length;
          const btn = !!document.getElementById('openRank');
          state.gear[gearKey()] = {}; persist(); render();
          return { route, chips, owned, haves, btn };
        }""")
        assert res["owned"] == 2 and res["haves"] == 2, res
        assert ("lo llevas" in res["route"].lower() or "ya llevas lo mejor" in res["route"].lower()) and res["btn"] and res["chips"] >= 1, res
        page.evaluate("state.gear[gearKey()] = { head: bisData(BIS_PHASES[0]).rows[0].list[0].id }; render(); document.getElementById('rankDetails').open = false;")
        page.locator("#openRank").click(); page.wait_for_timeout(300)
        assert page.evaluate("document.getElementById('rankDetails').open")
        page.evaluate("state.gear[gearKey()] = {}; persist(); render();")

        # 12. Gemas de lo que llevas puesto: la meta-gema se evalúa con tus piezas reales, no con el BiS
        res = page.evaluate("""() => {
          const out = { bad: [] };
          for (const key of Object.keys(DATA.specs)) {
            const [c, s] = key.split('|'); state.cls = c; state.spec = s; bisCache.clear();
            const d = bisData(BIS_PHASES[4]), g = {};
            d.rows.forEach((r) => { g[r.slot] = r.list[0].id; if (r.pair) g[r.slot.slice(0, -1) + '2'] = r.list[1].id; });
            state.gear[gearKey()] = g;
            const og = ownGems();
            if (og.status && og.status !== 'ok') out.bad.push(key + ' ' + og.status);
          }
          state.cls = 'Paladin'; state.spec = 'Protection'; bisCache.clear();
          const d = bisData(BIS_PHASES[4]);
          const headRow = d.rows.find((r) => r.slot === 'head'), metaHead = headRow.list.find((e) => e.it.mt), plainHead = Object.keys(DATA.items).map((i) => ({ i, it: DATA.items[i] })).find((x) => x.it.s === 'head' && !x.it.mt && x.it.sub === 'Plate' && x.it.ilvl >= 200);
          const oneSocket = Object.keys(DATA.items).find((i) => { const it = DATA.items[i]; return it.s === 'head' && it.mt && (it.sg || []).length === 1; });
          out.hasOne = !!oneSocket; state.gear[gearKey()] = { head: oneSocket }; render(); out.few = ownGems().status; out.fewText = document.getElementById('gemBody').innerText;
          state.gear[gearKey()] = { head: plainHead.i }; render(); out.nometa = ownGems().status; out.nometaRoute = document.getElementById('routeSummary').innerText;
          state.gear[gearKey()] = {}; render(); out.empty = document.getElementById('gemBody').innerText;
          return out;
        }""")
        assert not res["bad"], res["bad"][:5]
        assert res["hasOne"] and res["few"] == "bad" and "no se puede activar" in res["fewText"], res["fewText"][:400]
        assert res["nometa"] == "nometa" and "no tiene socket meta" in res["nometaRoute"], res["nometaRoute"]
        assert "Indica tu equipo" in res["empty"]

        # 13. Cada socket lleva una gema que encaja con su color cuando se recomienda respetar el bonus, y el cinturón cuenta el socket de la hebilla
        res = page.evaluate("""() => {
          const bad = [];
          for (const key of Object.keys(DATA.specs)) {
            const [c, s] = key.split('|'); state.cls = c; state.spec = s; bisCache.clear();
            const ref = ENG.refGems[key];
            for (const idx of [0, 2, 5]) {
              const d = bisData(BIS_TABS[idx]);
              entriesFromRows(d).forEach((en) => {
                const plan = gemPlan(en.it, ref, weightsFor(DATA.specs[key], false, 80), extraSocketsFor(en.key, ref));
                if (!plan) return;
                const n = (en.it.sg || []).length + extraSocketsFor(en.key, ref).length;
                if (plan.gems.length !== n) bad.push(key + ' ' + en.name + ' sockets');
                if (plan.respect) plan.cols.forEach((col, i) => { if (col !== 'prismatic' && !gemColors(plan.gems[i].name).includes(col)) bad.push(key + ' ' + en.name + ' color ' + col + ' ' + plan.gems[i].name); });
              });
            }
          }
          return bad;
        }""")
        assert not res, res[:6]
        mine = {"head": "46175", "neck": "45821", "shoulder": "44312", "back": "44188", "chest": "49816", "wrist": "44341", "hands": "48633", "waist": "49853", "legs": "49794", "feet": "49795", "ring1": "43306", "ring2": "36961", "trinket1": "50235", "trinket2": "36993", "mainhand": "49783", "offhand": "37107", "ranged": "40707"}
        res = page.evaluate("""(g) => {
          state.cls = 'Paladin'; state.spec = 'Protection'; state.gear[gearKey()] = g; render();
          const rows = [...document.querySelectorAll('.gem-own .gem-list li')].map((li) => li.innerText.replace(/\\n+/g, ' | '));
          const status = ownGems().status; state.gear[gearKey()] = {}; persist(); render(); return { rows, status };
        }""", mine)
        by = {r.split(" | ")[0].upper(): r for r in res["rows"]}
        assert len(res["rows"]) == 5 and res["status"] == "ok", res
        assert "Enduring Eye of Zul" in by["CABEZA"] and "activo" in by["CABEZA"], by["CABEZA"]
        assert "Enduring Eye of Zul" in by["MANOS"] and "activo" in by["MANOS"], by["MANOS"]
        assert "Titanium Links of Lore" in by["CINTURA"], by
        assert "Solid Majestic Zircon" in by["PIERNAS"] and "activo" in by["PIERNAS"], by["PIERNAS"]

        # 14. Se respetan las gemas que ya llevas (importadas con el JSON de WoWSims): no se rebaja el pecho y la meta se evalúa con ellas
        sims = json.dumps({"class": "paladin", "gear": {"items": [
            {"gems": [41380, 40167, 0, 0], "id": 46175}, {"gems": [0], "id": 45821}, {"gems": [0], "id": 44312}, {"gems": [0], "id": 44188},
            {"gems": [40119, 0, 0, 0], "id": 49816}, {"gems": [0], "id": 44341}, {"gems": [23115, 0, 0, 0], "id": 48653}, {"gems": [39934, 0, 0, 0], "id": 49853},
            {"gems": [39919, 0, 0, 0], "id": 49794}, {"gems": [0], "id": 49795}, {"gems": [0], "id": 43306}, {"gems": [0], "id": 36961}, {"gems": [0], "id": 50235},
            {"gems": [0], "id": 36993}, {"gems": [0], "id": 49783}, {"gems": [0], "id": 37107}, {"gems": [0], "id": 40707}]}})
        page.get_by_role("button", name="Paladin", exact=True).click(); page.get_by_role("button", name="Protection", exact=True).click()
        page.locator("#levelInput").fill("80"); page.locator("#levelInput").dispatch_event("change"); page.wait_for_timeout(500)
        page.evaluate("state.faction = 'horde'; persist(); render();")
        page.locator("#eqImport").click(); page.locator("#eqText").fill(sims); page.locator("#eqApply").click(); page.wait_for_timeout(600)
        assert "17 piezas y 6 gemas" in page.locator("#eqIoMsg").inner_text()
        assert page.evaluate("equippedMap().relic") == "40707" and page.locator("#eqText").input_value() == ""
        rows = {r.split(" | ")[0].upper(): r for r in page.evaluate("[...document.querySelectorAll('.gem-own .gem-list li')].map((li) => li.innerText.replace(/\\n+/g, ' | '))")}
        assert "Solid Majestic Zircon" in rows["PECHO"] and "ya la llevas" in rows["PECHO"] and "Dreadstone" not in rows["PECHO"], rows["PECHO"]
        assert "Enduring Eye of Zul" in rows["CABEZA"] and "ya la llevas" in rows["CABEZA"]
        assert "Gema ID 23115" in rows["MANOS"]
        assert page.evaluate("ownGems().status") == "unknown" and "No sé el color" in page.locator(".gem-own-meta").inner_text()
        page.locator('.gem-color[data-id="23115"]').select_option("red"); page.wait_for_timeout(400)
        assert page.evaluate("ownGems().status") == "ok" and "ya se activa" in page.locator(".gem-own-meta").inner_text()
        # una gema conocida peor que la recomendada se marca como cambio; la mejor se mantiene
        res = page.evaluate("""() => { const eq = equippedMap(); const lowGem = Object.values(GEM_BY_ID).filter((g) => !g.meta).sort((a, b) => Object.values(a.st).reduce((x, y) => x + y, 0) - Object.values(b.st).reduce((x, y) => x + y, 0))[0];
          state.gems[gearKey()].legs = { id: String(eq.legs), g: [lowGem.id] }; render();
          return { low: lowGem.name, txt: document.querySelector('.gem-own .gem-list').innerText }; }""")
        assert "cambia " + res["low"] in res["txt"], res
        # al cambiar la pieza equipada se descartan las gemas guardadas de esa pieza
        page.evaluate("state.gear[gearKey()].legs = '36993'; render();")
        assert page.evaluate("curGems('legs').length") == 0
        page.evaluate("state.gear[gearKey()] = {}; state.gems[gearKey()] = {}; state.gemInfo = {}; persist(); render();")

        # 15. El tablero tiene una casilla por slot: también el segundo anillo y el segundo abalorio
        page.evaluate("state.cls = 'Paladin'; state.spec = 'Protection'; state.gear[gearKey()] = {}; persist(); render();")
        page.wait_for_timeout(300)
        slots = page.evaluate("[...document.querySelectorAll('#routeBoard .rt')].map((b) => b.dataset.slot)")
        assert len(slots) == 17 and all(k in slots for k in ("ring1", "ring2", "trinket1", "trinket2")), slots
        page.locator("#routeBoard .rt[data-slot='ring2']").click(); page.wait_for_timeout(300)
        assert "Anillo 2" in page.locator("#routeDrawer h3").inner_text()
        page.locator("#routeBoard .rt[data-slot='trinket2']").click(); page.wait_for_timeout(300)
        assert "Abalorio 2" in page.locator("#routeDrawer h3").inner_text()

        # 16. «Usar el recomendado» respeta la etapa de la ruta, no la fase oculta del equipo principal
        page.evaluate("state.cls = 'Paladin'; state.spec = 'Protection'; state.level = 80; state.pvp = false; state.faction = 'alliance'; state.scope = 'noraid'; state.phase = 0; state.gear[gearKey()] = {}; state.bisPhase = 'T9'; persist(); render();")
        page.locator("#eqUseRec").click(); page.wait_for_timeout(300)
        assert page.evaluate("gearItem(equippedMap().relic).n") == "Libram of Defiance"
        assert page.evaluate("Object.values(equippedMap()).filter((id) => DATA.items[id] && DATA.items[id].ph > 3).length") == 0
        assert ">300" not in page.locator("#routeBoard").inner_text()
        browser.close()
    assert not errors, errors
    print("extras OK")


if __name__ == "__main__":
    main()
