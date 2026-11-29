"""Convierte un issue aprobado (alta o avance) en cambios de content/proyectos/.

Lo ejecuta .github/workflows/ingesta.yml cuando un moderador pone la etiqueta `aprobado`.
Lee el evento desde el archivo $GITHUB_EVENT_PATH (nunca del shell, para no interpolar
texto de terceros) y escribe la respuesta para el issue en --mensaje.

Salida: 0 = aplicado (hay que hacer commit), 1 = rechazado (el mensaje explica por qué).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from hispaport import formularios as f  # noqa: E402
from hispaport import modelo as m  # noqa: E402


def procesar(evento: dict, carpeta: Path, base_url: str = "") -> tuple[bool, str]:
    issue = evento.get("issue") or {}
    etiquetas = {(e.get("name") or "").lower() for e in issue.get("labels", [])}
    autor = ((issue.get("user") or {}).get("login") or "").strip()
    numero = int(issue.get("number") or 0)
    hoy = datetime.fromisoformat((issue.get("created_at") or "").replace("Z", "+00:00")).date()
    cuerpo = issue.get("body") or ""

    try:
        if "alta-proyecto" in etiquetas:
            p = f.alta_desde_issue(cuerpo, autor, numero, hoy)
            if (carpeta / f"{p.id}.json").exists():
                raise m.DatoInvalido(f"Ya existe un proyecto con el identificador «{p.id}». Cambia el nombre.")
            m.guardar_proyecto(p, carpeta)
            ficha = f"{base_url}proyecto/{p.id}.html" if base_url else f"proyecto/{p.id}.html"
            return True, (
                f"✅ **{p.nombre}** ya está en HispaPort.\n\n"
                f"- Ficha: {ficha}\n- ID del proyecto (para publicar avances): `{p.id}`\n\n"
                "Ahora publica tu primer avance con la plantilla «Publicar avance» para entrar en el ranking."
            )
        if "avance" in etiquetas:
            pid, avance = f.avance_desde_issue(cuerpo, numero, hoy, verificado="verificado" in etiquetas)
            ruta = carpeta / f"{pid}.json"
            if not ruta.exists():
                raise m.DatoInvalido(f"No existe ningún proyecto con el ID «{pid}».")
            p = m.proyecto_desde_dict(json.loads(ruta.read_text(encoding="utf-8")))
            if autor.lower() not in (a.lower() for a in p.autores_github):
                raise m.DatoInvalido(
                    f"@{autor} no figura como autor de «{p.nombre}». Pide a quien registró el proyecto "
                    "que abra un issue para añadirte como coautor.")
            if any(a.issue == numero for a in p.avances):
                raise m.DatoInvalido("Este issue ya se publicó.")
            p.avances.append(avance)
            p.avances.sort(key=lambda a: (a.fecha, a.issue or 0))
            m.guardar_proyecto(p, carpeta)
            return True, (
                f"✅ Avance publicado en **{p.nombre}**: {m.ETAPA_NOMBRE[avance.etapa]}, "
                f"puntuación {avance.progreso:g} / 100".replace(".", ",")
                + (f", {avance.fps:g} FPS" if avance.fps is not None else "")
                + f" · {m.VERIFICACION[avance.verificacion]}."
            )
        raise m.DatoInvalido("El issue no tiene la etiqueta «alta-proyecto» ni «avance».")
    except m.DatoInvalido as e:
        return False, f"⚠️ No se ha podido publicar: {e}\n\nEdita el issue y un moderador lo volverá a aprobar."


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("evento", type=Path)
    ap.add_argument("--contenido", type=Path, default=RAIZ / "content" / "proyectos")
    ap.add_argument("--mensaje", type=Path, required=True)
    ap.add_argument("--base-url", default=None, help="por defecto, «url» de content/site.json")
    a = ap.parse_args()
    if a.base_url is None:
        cfg = json.loads((RAIZ / "content" / "site.json").read_text(encoding="utf-8"))
        a.base_url = cfg.get("url") or ""
    evento = json.loads(a.evento.read_text(encoding="utf-8"))
    ok, mensaje = procesar(evento, a.contenido, a.base_url)
    a.mensaje.write_text(mensaje + "\n", encoding="utf-8")
    print(mensaje)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
