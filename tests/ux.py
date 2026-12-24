"""Prueba de navegación, filtros plegables en móvil, foco visible, tamaños de letra y metadatos de la página."""
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
from _serve import page_url
URL = page_url()
errors = []


def main():
    index = (ROOT / "src" / "index.html").read_text(encoding="utf-8")
    css = (ROOT / "src" / "styles" / "app.css").read_text(encoding="utf-8")
    tiny = [m for m in re.findall(r"font-size:\s*([0-9.]+)px", css) if float(m) < 11]
    assert not tiny, f"hay tamaños de letra menores de 11px: {tiny}"
    for tag in ('name="description"', 'name="theme-color"', 'rel="icon"', 'name="color-scheme"'):
        assert tag in index, tag
    assert "power.js" not in index and "evowow.com/static/widgets" not in index
    assert not re.search(r'<script[^>]+src="https?://', index)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1360, "height": 900})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
        page.goto(URL, wait_until="load")
        page.wait_for_timeout(1500)

        # Navegación entre secciones: enlaces, destinos y sticky
        links = page.locator("#jump a")
        assert links.count() == 8 and page.locator("nav[aria-label]").count() == 1  # incluye Emblemas y PvP
        for sec in ("routePanel", "sheetPanel", "bisPanel", "gemPanel", "lootPanel", "top"):
            assert page.locator("#" + sec).count() == 1, sec
        page.locator("#jump a[data-j='gem']").click()
        page.wait_for_function("(() => { const y = document.getElementById('gemPanel').getBoundingClientRect().top; return y >= 0 && y < 200; })()", timeout=6000)
        assert page.evaluate("getComputedStyle(document.getElementById('jump')).position") == "sticky"
        assert page.locator("#jump a[aria-current='true']").count() == 1
        page.locator("#jump a[data-j='top']").click()
        page.wait_for_function("window.scrollY < 50", timeout=6000)
        assert page.locator("h1").count() == 1

        # Foco visible con teclado
        page.keyboard.press("Tab"); page.keyboard.press("Tab")
        outline = page.evaluate("(() => { const s = getComputedStyle(document.activeElement); return s.outlineStyle + ' ' + s.outlineWidth; })()")
        assert outline.startswith("solid 2px"), outline

        # Idioma del documento
        page.locator('.lang-switch button[data-lang="en"]').click()
        page.wait_for_timeout(300)
        assert page.evaluate("document.documentElement.lang") == "en"
        assert "Recommended gear" in page.locator("#jump a[data-j='sheet']").inner_text()
        page.locator('.lang-switch button[data-lang="es"]').click()

        # Móvil: los filtros se pliegan y se recuerda la elección; sin desbordes horizontales
        mob = browser.new_page(viewport={"width": 390, "height": 844})
        mob.on("pageerror", lambda e: errors.append(str(e)))
        mob.goto(URL, wait_until="load")
        mob.wait_for_timeout(1500)
        assert mob.locator("#deckToggle").is_visible() and mob.locator("#deckMain").is_visible()
        mob.locator("#deckToggle").click()
        assert not mob.locator("#deckMain").is_visible()
        assert mob.locator("#deckToggle").get_attribute("aria-expanded") == "false"
        mob.reload(wait_until="load"); mob.wait_for_timeout(1200)
        assert not mob.locator("#deckMain").is_visible(), "debería recordar que los filtros están plegados"
        assert mob.evaluate("document.documentElement.scrollWidth") <= 392
        mob.locator("#deckToggle").click()
        assert mob.locator("#deckMain").is_visible()
        assert not page.locator("#deckToggle").is_visible()

        # localStorage con formas/tipos incorrectos se limpia al cargar
        page.evaluate("""() => {
          localStorage.setItem("wotlk-gear-equipped", JSON.stringify(["head"]));
          localStorage.setItem("wotlk-gear-gems", JSON.stringify("oops"));
          localStorage.setItem("wotlk-gear-gem-info", JSON.stringify([1, 2]));
          localStorage.setItem("wotlk-gear-weights", JSON.stringify("oops"));
        }""")
        page.reload(wait_until="load")
        page.wait_for_function("typeof state !== 'undefined' && typeof state.gear === 'object'", timeout=20000)
        page.wait_for_timeout(300)
        shapes = page.evaluate("() => ({gear: state.gear, gems: state.gems, gemInfo: state.gemInfo, wOverride: state.wOverride})")
        assert all(v == {} for v in shapes.values()), shapes

        # Valores anidados maliciosos o fuera de rango se descartan (defensa en profundidad)
        page.evaluate("""() => {
          localStorage.setItem("wotlk-gear-class", "Paladin");
          localStorage.setItem("wotlk-gear-spec", "Protection");
          localStorage.setItem("wotlk-gear-level", "80");
          localStorage.setItem("wotlk-gear-faction", "horde");
          localStorage.setItem("wotlk-gear-lang", "es");
          localStorage.setItem("wotlk-gear-equipped", JSON.stringify({
            "Paladin|Protection": {chest: "49816", head: ["49816"], legs: {id: "49816"}},
            "Ahriman": ["head"],
            "Mage|Fire": {head: '"><img src=x onerror=window.__xss=1>'}
          }));
          localStorage.setItem("wotlk-gear-gems", JSON.stringify({
            "Paladin|Protection": {chest: {id: "49816", g: [0, 42133]}, head: {id: "49816", g: ["bad"]}},
            "Bad": "x"
          }));
          localStorage.setItem("wotlk-gear-gem-info", JSON.stringify({
            "90000": {c: "prismatic"},
            "90001": {c: '"><img src=x onerror=window.__xss=2>'},
            "90002": "red",
            "90003": {c: "prismatic", extra: 1}
          }));
          localStorage.setItem("wotlk-gear-weights", JSON.stringify({
            "Paladin|Protection": {crit: 1.25, hit: 99, str: -1, agi: "1", sta: {x: 1}},
            "Mage|Fire": [1, 2],
            "Bad": "x"
          }));
          window.__xss = 0;
        }""")
        page.reload(wait_until="load")
        page.wait_for_function("typeof state !== 'undefined' && document.querySelectorAll('#wGrid input').length > 0", timeout=20000)
        page.wait_for_timeout(300)
        cleaned = page.evaluate("""() => ({
          gear: equippedMap(),
          gems: state.gems["Paladin|Protection"],
          gemInfo: state.gemInfo,
          wOverride: state.wOverride,
          xss: window.__xss || 0,
          html: document.getElementById("wGrid").innerHTML,
          crit: (document.querySelector('#wGrid input[data-k="crit"]') || {}).value
        })""")
        assert cleaned["gear"] == {"chest": "49816"}, cleaned["gear"]
        assert cleaned["gems"] == {"chest": {"id": "49816", "g": [0, 42133]}}, cleaned["gems"]
        assert cleaned["gemInfo"] == {"90000": {"c": "prismatic"}, "90003": {"c": "prismatic"}}, cleaned["gemInfo"]
        assert cleaned["wOverride"] == {"Paladin|Protection": {"crit": 1.25}}, cleaned["wOverride"]
        assert cleaned["xss"] == 0 and "<img" not in cleaned["html"], cleaned
        assert cleaned["crit"] == "1.25", cleaned["crit"]

        # Un override manipulado en memoria no se interpola como HTML al redibujar
        page.evaluate("""() => {
          window.__xss = 0;
          state.wOverride["Paladin|Protection"].crit = '"><img src=x onerror=window.__xss=3>';
          render();
        }""")
        page.wait_for_timeout(150)
        assert page.evaluate("window.__xss || 0") == 0
        assert page.locator("#wGrid img").count() == 0

        # Sin red externa: la página carga, los iconos son locales y el tooltip respeta ES/EN
        external = []
        def offline(route):
            url = route.request.url
            if url.startswith("http://127.0.0.1:") or url.startswith("data:") or url.startswith("blob:"):
                route.continue_()
            else:
                external.append(url)
                route.abort()
        off = browser.new_page(viewport={"width": 1360, "height": 900})
        off.route("**/*", offline)
        off.on("pageerror", lambda e: errors.append(str(e)))
        off.goto(URL, wait_until="load")
        off.wait_for_function("typeof state !== 'undefined' && document.querySelectorAll('#slots a.item-name').length > 0", timeout=20000)
        off.wait_for_timeout(300)
        link = off.locator("#slots a.item-name").first
        link.scroll_into_view_if_needed()
        off.wait_for_timeout(100)
        link.hover()
        off.wait_for_selector("#itemTip", state="visible", timeout=3000)
        tip_es = off.locator("#itemTip").inner_text()
        assert "Nivel de objeto" in tip_es and "Estadísticas" in tip_es and "Fuente" in tip_es, tip_es
        assert "undefined" not in tip_es and "NaN" not in tip_es, tip_es
        off.locator('.lang-switch button[data-lang="en"]').click()
        off.wait_for_timeout(200)
        link = off.locator("#slots a.item-name").first
        link.hover()
        off.wait_for_selector("#itemTip", state="visible", timeout=3000)
        tip_en = off.locator("#itemTip").inner_text()
        assert "Item level" in tip_en and "Stats" in tip_en and "Source" in tip_en, tip_en
        link.focus()
        off.wait_for_selector("#itemTip", state="visible", timeout=3000)
        assert not external, external
        off.close()
        browser.close()
    assert not errors, errors
    print("ux OK")


if __name__ == "__main__":
    main()
