"""Genera la web estática de HispaPort en _site/ (solo biblioteca estándar de Python 3.12).

  python -I build.py                 # datos reales de content/proyectos/
  python -I build.py --demo          # añade los proyectos de ejemplo de content/demo/ (vista previa)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import date, datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))

from hispaport import modelo as m  # noqa: E402
from hispaport.render import Sitio  # noqa: E402

MARCA = ".hispaport-build"


def preparar_salida(salida: Path) -> None:
    if salida.exists():
        if not (salida / MARCA).exists():
            raise SystemExit(f"{salida} existe y no lo creó build.py; no lo borro. Bórralo a mano.")
        shutil.rmtree(salida)
    salida.mkdir(parents=True)
    (salida / MARCA).write_text("generado por build.py\n", encoding="utf-8")


def construir(salida: Path, demo: bool = False, hoy: date | None = None) -> Sitio:
    cfg = json.loads((RAIZ / "content" / "site.json").read_text(encoding="utf-8"))
    cfg["_version"] = _hash_static()
    proyectos = m.cargar_proyectos(RAIZ / "content" / "proyectos")
    if demo:
        ids = {p.id for p in proyectos}
        proyectos += [p for p in m.cargar_proyectos(RAIZ / "content" / "demo") if p.id not in ids]
    sitio = Sitio(cfg, proyectos, hoy or datetime.now(timezone.utc).date(), demo=demo)

    preparar_salida(salida)
    escribir = lambda rel, txt: _escribir(salida / rel, txt)  # noqa: E731
    escribir("index.html", sitio.portada())
    escribir("participar.html", sitio.participar())
    escribir("404.html", sitio.no_encontrada())
    for p in sitio.proyectos:
        escribir(f"proyecto/{p.id}.html", sitio.ficha(p))
    escribir("data/proyectos.json", sitio.json_publico())
    escribir("feed.xml", sitio.rss())
    escribir(".nojekyll", "")
    shutil.copytree(RAIZ / "static", salida / "static")
    return sitio


def _hash_static() -> str:
    h = hashlib.sha256()
    for ruta in sorted((RAIZ / "static").rglob("*")):
        if ruta.is_file():
            h.update(ruta.name.encode())
            h.update(ruta.read_bytes())
    return h.hexdigest()[:10]


def _escribir(ruta: Path, texto: str) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8", newline="\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=RAIZ / "_site")
    ap.add_argument("--demo", action="store_true", help="incluir los proyectos de ejemplo")
    a = ap.parse_args()
    sitio = construir(a.out, demo=a.demo)
    print(f"HispaPort generado en {a.out}: {len(sitio.proyectos)} proyectos"
          + (" (con datos de ejemplo)" if a.demo else ""))


if __name__ == "__main__":
    main()
