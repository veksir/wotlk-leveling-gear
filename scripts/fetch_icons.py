"""Descarga los iconos de todos los objetos y reliquias de subida del dataset para incrustarlos y verlos sin internet.

Uso:
    python scripts/fetch_icons.py                # descarga a assets/icons/ (omite los que ya existen)
    python scripts/build_page.py --icons assets/icons

Opciones: --base URL (origen de los iconos), --out DIR, --limit N, --list-only (solo muestra cuántos hacen falta).
Requiere acceso a internet (EVOWOW) para descargar los que falten."""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://wotlk.evowow.com/static/images/wow/icons/medium/"


def needed_icons():
    data = json.loads((ROOT / "data" / "gear_data.json").read_text(encoding="utf-8"))
    names = {v["i"].lower() for v in data.get("items", {}).values() if v.get("i")}
    names.update(v["i"].lower() for v in data.get("heirlooms", {}).values() if v.get("i"))
    return sorted(names)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--out", type=Path, default=ROOT / "assets" / "icons")
    ap.add_argument("--page", type=Path, default=ROOT / "tolltip.html")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--list-only", action="store_true")
    a = ap.parse_args(argv)
    icons = needed_icons()
    todo = [i for i in icons if not (a.out / f"{i}.jpg").exists()]
    print(f"{len(icons)} iconos necesarios, {len(todo)} por descargar")
    if a.list_only:
        return
    a.out.mkdir(parents=True, exist_ok=True)
    ok = fail = 0
    for name in (todo[: a.limit] if a.limit else todo):
        candidates = [name] + ([name[len("classic_"):]] if name.startswith("classic_") else [])
        saved = False
        last_error = None
        for candidate in candidates:
            try:
                with urllib.request.urlopen(urllib.request.Request(a.base + candidate + ".jpg", headers={"User-Agent": "wotlk-leveling-gear"}), timeout=20) as r:
                    body = r.read()
                if len(body) < 100 or body[:3] != bytes((0xFF, 0xD8, 0xFF)):
                    raise ValueError("respuesta no es un JPEG válido")
                (a.out / f"{name}.jpg").write_bytes(body)
                ok += 1
                saved = True
                break
            except (urllib.error.URLError, ValueError, OSError) as e:
                last_error = e
        if not saved:
            fail += 1
            print("  fallo", name, last_error)
        time.sleep(0.02)
    print(f"descargados {ok}, fallidos {fail} -> {a.out}")
    if fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
