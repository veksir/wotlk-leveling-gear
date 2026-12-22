"""Descarga los datos crudos ignorados que necesita el pipeline.

Las URLs, commits y hashes están fijados en data/sources.lock.json. Cada archivo se
verifica antes de reemplazar la copia local y la escritura es atómica.

Uso: python scripts/fetch_raw.py
"""
from pathlib import Path

from sources import download, load_lock

ROOT = Path(__file__).resolve().parent.parent


def main():
    data_dir = ROOT / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    for name in load_lock()["sources"]:
        download(name, data_dir / name)


if __name__ == "__main__":
    main()
