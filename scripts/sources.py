"""Acceso único a las fuentes fijadas en data/sources.lock.json."""
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
LOCK_PATH = ROOT / "data" / "sources.lock.json"


def load_lock():
    return json.loads(LOCK_PATH.read_text(encoding="utf-8"))


def source_entry(name):
    try:
        return load_lock()["sources"][name]
    except KeyError as exc:
        raise SystemExit(f"sources.lock.json: fuente desconocida {name}") from exc


def repository_entry(name):
    try:
        return load_lock()["repositories"][name]
    except KeyError as exc:
        raise SystemExit(f"sources.lock.json: repositorio desconocido {name}") from exc


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def pinned_url(name):
    return source_entry(name)["url"]


def fetch_bytes(name, timeout=180):
    entry = source_entry(name)
    request = Request(entry["url"], headers={"User-Agent": "tolltip-guide/1.0"})
    data = urlopen(request, timeout=timeout).read()
    actual = sha256_bytes(data)
    if actual != entry["sha256"]:
        raise SystemExit(f"{name}: SHA-256 no coincide (esperado {entry['sha256']}, recibido {actual})")
    return data


def fetch_text(name, timeout=180):
    return fetch_bytes(name, timeout).decode("utf-8")


def download(name, target, timeout=180):
    target = Path(target)
    data = fetch_bytes(name, timeout)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".tmp")
    try:
        tmp.write_bytes(data)
        tmp.replace(target)
    finally:
        if tmp.exists():
            tmp.unlink()
    print(f"{target.name}: {len(data)} bytes")
    return target
