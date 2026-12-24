"""Descarga los iconos usados por los objetos desde el repositorio Gethe/wow-ui-textures (texturas de la interfaz
de Blizzard) y los reduce a 36 px JPEG en assets/icons/, para incrustarlos con `build_page.py --icons assets/icons`.
Alternativa a fetch_icons.py cuando no hay acceso a wotlk.evowow.com. Necesita git y Pillow.

Uso: python3 scripts/fetch_icons_github.py [--min-ilvl 0]"""
import argparse
import io
import json
import subprocess
import sys
import tempfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sources import repository_entry

ROOT = Path(__file__).resolve().parent.parent
PIN = repository_entry("wow-ui-textures")
RAW = f"https://raw.githubusercontent.com/{PIN['repo']}/{PIN['commit']}/"
EVOWOW = "https://wotlk.evowow.com/static/images/wow/icons/medium/"
ap = argparse.ArgumentParser()
ap.add_argument("--min-ilvl", type=int, default=0)
ARGS = ap.parse_args()


def repo_paths():
    with tempfile.TemporaryDirectory() as tmp:
        repo = PIN["url"] + ".git"
        subprocess.run(["git", "init", tmp], check=True, capture_output=True)
        subprocess.run(["git", "-C", tmp, "remote", "add", "origin", repo], check=True, capture_output=True)
        subprocess.run(["git", "-C", tmp, "fetch", "--depth", "1", "--filter=blob:none", "origin", PIN["commit"]], check=True, capture_output=True)
        out = subprocess.run(["git", "-C", tmp, "ls-tree", "-r", "--name-only", "FETCH_HEAD"], check=True, capture_output=True, text=True).stdout
    return {p.split("/")[-1][:-4].lower(): p for p in out.splitlines() if p.startswith("ICONS/") and p.lower().endswith(".png")}


def fetch(name, path, dest):
    from PIL import Image
    try:
        target = dest / (name + ".jpg")
        tmp = target.with_name(target.name + ".tmp")
        if path:
            request = urllib.request.Request(RAW + urllib.request.quote(path), headers={"User-Agent": "wotlk-leveling-gear"})
            raw = urllib.request.urlopen(request, timeout=30).read()
            im = Image.open(io.BytesIO(raw)).convert("RGB").resize((36, 36), Image.LANCZOS)
            im.save(tmp, "JPEG", quality=82, optimize=True)
        else:
            request = urllib.request.Request(EVOWOW + name + ".jpg", headers={"User-Agent": "wotlk-leveling-gear"})
            raw = urllib.request.urlopen(request, timeout=30).read()
            if raw[:3] != bytes((0xFF, 0xD8, 0xFF)):
                return False
            tmp.write_bytes(raw)
        tmp.replace(target)
        return True
    except Exception:
        return False


def icon_names(data, min_ilvl):
    names = {v["i"].lower() for v in data.get("items", {}).values()
             if v.get("i") and (min_ilvl <= 0 or (v.get("req", 0) >= min_ilvl and v.get("ilvl", 0) >= min_ilvl))}
    names.update(v["i"].lower() for v in data.get("heirlooms", {}).values() if v.get("i"))
    return sorted(names)


def main():
    data = json.loads((ROOT / "data" / "gear_data.json").read_text(encoding="utf-8"))
    need = icon_names(data, ARGS.min_ilvl)
    dest = ROOT / "assets" / "icons"
    dest.mkdir(parents=True, exist_ok=True)
    paths = repo_paths()
    todo, fallback = [], []
    for name in need:
        if (dest / (name + ".jpg")).exists():
            continue
        candidates = [name] + ([name[len("classic_"):]] if name.startswith("classic_") else [])
        path = next((paths[c] for c in candidates if c in paths), None)
        todo.append((name, path))
        if not path:
            fallback.append(name)
    print("necesarios:", len(need), "· por descargar:", len(todo), "· sin textura en el repositorio:", len(fallback))
    if fallback:
        print("  se intentará EVOWOW:", ", ".join(fallback))
    with ThreadPoolExecutor(16) as ex:
        ok = sum(ex.map(lambda t: fetch(t[0], t[1], dest), todo))
    print("descargados:", ok, "de", len(todo))
    if ok != len(todo):
        sys.exit(1)


if __name__ == "__main__":
    main()
