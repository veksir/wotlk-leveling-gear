"""Cobertura de iconos locales: assets completos, JPEG válidos, build incrustado y página sin red externa.

También prueba scripts/fetch_icons.py contra un servidor local simulado y la incrustación con --icons."""
import io
import json
import subprocess
import sys
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
from _serve import page_url

URL = page_url()
JPEG_MAGIC = bytes((0xFF, 0xD8, 0xFF))


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def fake_jpeg():
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (36, 36), (200, 40, 40)).save(buf, "JPEG")
    return buf.getvalue()


def needed_icon_names():
    data = json.loads((ROOT / "data" / "gear_data.json").read_text(encoding="utf-8"))
    names = {v["i"].lower() for v in data.get("items", {}).values() if v.get("i")}
    names.update(v["i"].lower() for v in data.get("heirlooms", {}).values() if v.get("i"))
    return sorted(names)


def check_assets():
    names = needed_icon_names()
    icon_dir = ROOT / "assets" / "icons"
    missing = [n for n in names if not (icon_dir / f"{n}.jpg").exists()]
    assert not missing, f"faltan {len(missing)} iconos en assets/icons: {missing[:8]}"
    bad = [n for n in names if (icon_dir / f"{n}.jpg").read_bytes()[:3] != JPEG_MAGIC]
    assert not bad, f"{len(bad)} iconos no son JPEG: {bad[:8]}"
    return names


def check_embedded_and_offline(names):
    external = []
    errors = []

    def offline(route):
        url = route.request.url
        if url.startswith("http://127.0.0.1:") or url.startswith("data:") or url.startswith("blob:"):
            route.continue_()
        else:
            external.append(url)
            route.abort()

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1360, "height": 1000})
        page.route("**/*", offline)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(URL, wait_until="load")
        page.wait_for_function("typeof ICON_LOCAL !== 'undefined' && typeof bisData === 'function' && document.querySelectorAll('#slots img.item-icon').length > 0", timeout=30000)
        cov = page.evaluate("""(names) => {
          const bad = [];
          for (const n of names) { const v = ICON_LOCAL[n]; if (!v || typeof v !== 'string' || !v.startsWith('/9j/')) bad.push(n); }
          return { keys: Object.keys(ICON_LOCAL).length, dataKeys: typeof ICON_DATA === 'object' ? Object.keys(ICON_DATA).length : 0, bad: bad.slice(0, 10) };
        }""", names)
        assert cov["keys"] >= len(names) and cov["dataKeys"] >= len(names) and not cov["bad"], cov
        page.evaluate("""() => { state.cls = 'Paladin'; state.spec = 'Protection'; state.level = 80; state.scope = 'noraid'; state.phase = 4; state.pvp = false; state.fresh = false; state.gear = {}; render(); }""")
        page.wait_for_timeout(500)
        res = page.evaluate("""() => {
          const groups = { slots: '#slots img.item-icon', route: '#routePanel img', bis: '#bisGrid img.bis-ic' };
          const out = {};
          for (const [k, sel] of Object.entries(groups)) {
            const imgs = [...document.querySelectorAll(sel)];
            out[k] = { n: imgs.length, bad: imgs.filter((i) => !(i.getAttribute('src') || '').startsWith('data:image/jpeg;base64,/9j/')).length };
          }
          const shown = [...document.querySelectorAll('#slots [data-item], #routePanel [data-item], #bisGrid [data-item], #lootBody [data-item]')];
          out.loot = { n: document.querySelectorAll('#lootBody .loot-item').length,
                       bad: shown.filter((a) => { const it = DATA.items[a.dataset.item]; return (it && it.i && !ICON_LOCAL[it.i]) || !(a.dataset.item in DATA.items); }).length };
          return out;
        }""")
        for k, v in res.items():
            assert v["n"] > 0 and v["bad"] == 0, f"iconos rotos o externos en {k}: {v}"
        assert not external, external
        browser.close()
    assert not errors, errors


def main():
    names_all = check_assets()
    check_embedded_and_offline(names_all)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        served, out = tmp / "served", tmp / "icons"
        served.mkdir()
        listing = subprocess.run([sys.executable, str(ROOT / "scripts" / "fetch_icons.py"), "--list-only", "--out", str(out)], capture_output=True, text=True)
        assert listing.returncode == 0 and "iconos necesarios" in listing.stdout, listing.stdout + listing.stderr
        assert int(listing.stdout.split()[0]) == len(names_all)
        # El servidor simulado responde solo a los 6 primeros iconos que pedirá el script
        names = names_all[:6]
        for n in names:
            (served / f"{n}.jpg").write_bytes(fake_jpeg())
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(served)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_address[1]}/"
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "fetch_icons.py"), "--base", base, "--out", str(out), "--limit", "6"], capture_output=True, text=True)
        server.shutdown()
        assert r.returncode == 0 and "descargados 6" in r.stdout, r.stdout + r.stderr
        assert sorted(f.stem for f in out.glob("*.jpg")) == sorted(names)
        assert all((out / f"{n}.jpg").read_bytes()[:3] == JPEG_MAGIC for n in names)

        built = tmp / "con_iconos.html"
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_page.py"), "--icons", str(out), "--out", str(built)], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        with sync_playwright() as p:
            b = p.chromium.launch(); pg = b.new_page(); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(built.as_uri(), wait_until="load")
            pg.wait_for_function("typeof iconSrc === 'function' && typeof ICON_DATA === 'object'", timeout=30000)
            res = pg.evaluate("(n) => ({ local: iconSrc(n[0]).startsWith('data:image/jpeg;base64,/9j/'), fallback: iconSrc('no_existe'), keys: Object.keys(ICON_DATA).length })", names)
            assert res["local"] and res["keys"] == len(names) and res["fallback"].startswith("data:image/svg+xml") and "evowow.com" not in res["fallback"], res
            b.close()
            assert not errs, errs
    print("icons OK")


if __name__ == "__main__":
    main()
