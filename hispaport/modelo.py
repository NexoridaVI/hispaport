"""Modelo de datos de HispaPort: países, enfoques, fases, hitos y validación de fichas.

Cada proyecto vive en content/proyectos/<id>.json. Todo lo que llega por formulario es dato
de terceros: se valida aquí con reglas estrictas y se escapa siempre al renderizar.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

PAISES: dict[str, str] = {
    "ES": "España", "MX": "México", "AR": "Argentina", "CO": "Colombia", "CL": "Chile",
    "PE": "Perú", "VE": "Venezuela", "EC": "Ecuador", "GT": "Guatemala", "CU": "Cuba",
    "BO": "Bolivia", "DO": "República Dominicana", "HN": "Honduras", "PY": "Paraguay",
    "SV": "El Salvador", "NI": "Nicaragua", "CR": "Costa Rica", "PA": "Panamá",
    "UY": "Uruguay", "PR": "Puerto Rico", "GQ": "Guinea Ecuatorial",
    "US": "EE. UU. (comunidad hispana)", "XX": "Otro país",
}

ENFOQUES: dict[str, str] = {
    "recompilacion": "Recompilación estática",
    "emulador": "Emulador",
    "capa": "Capa de compatibilidad",
    "reenlazador": "Reenlazador",
    "puente": "Puente de API",
    "investigacion": "Investigación",
    "otro": "Otro enfoque",
}

FASES: dict[str, str] = {
    "investigacion": "Investigación",
    "arranca": "Arranca",
    "jugable-fallos": "Jugable con fallos",
    "jugable": "Jugable",
    "estable": "Estable",
}

# (clave, texto, peso). Los pesos suman 100: el progreso es la suma de hitos conseguidos.
HITOS: list[tuple[str, str, int]] = [
    ("arranca", "Arranca el ejecutable", 10),
    ("menu", "Llega al menú principal", 10),
    ("mundo", "Carga el mundo abierto", 15),
    ("control", "Se controla al personaje", 15),
    ("conducir", "Se puede conducir", 10),
    ("misiones", "Misiones jugables", 15),
    ("audio", "Audio funcionando", 10),
    ("estable", "30 minutos sin cierres", 15),
]
HITO_TEXTO = {k: t for k, t, _ in HITOS}
HITO_CORTO = {"arranca": "Arranca", "menu": "Menú", "mundo": "Mundo", "control": "Control",
              "conducir": "Conducir", "misiones": "Misiones", "audio": "Audio", "estable": "Estable"}
# Mini-barras de la tarjeta: cada grupo es una parte del progreso (se muestra en % del grupo).
GRUPOS: list[tuple[str, list[str]]] = [
    ("Arranque", ["arranca", "menu"]),
    ("Jugabilidad", ["mundo", "control", "conducir", "misiones"]),
    ("Acabado", ["audio", "estable"]),
]
FPS_OBJETIVO = 60
HITO_PESO = {k: p for k, _, p in HITOS}

VERIFICACION: dict[str, str] = {
    "verificado": "Verificado por HispaPort",
    "revisado": "Evidencia revisada",
    "autodeclarado": "Autodeclarado",
}
VERIF_ORDEN = {"verificado": 2, "revisado": 1, "autodeclarado": 0}

ID_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?$")
GITHUB_USER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
X_USER_RE = re.compile(r"^[A-Za-z0-9_]{1,15}$")
DISCORD_RE = re.compile(r"^[a-z0-9_.]{2,32}$")


class DatoInvalido(ValueError):
    """Un campo no cumple las reglas. El mensaje va en español porque se le enseña al autor."""


@dataclass
class Avance:
    fecha: date
    fase: str
    nota: str
    hitos: list[str] = field(default_factory=list)
    fps: float | None = None
    hardware: dict[str, str] = field(default_factory=dict)
    verificacion: str = "autodeclarado"
    issue: int | None = None
    bloqueos: list[str] = field(default_factory=list)

    @property
    def progreso(self) -> int:
        return sum(HITO_PESO[h] for h in self.hitos)


@dataclass
class Proyecto:
    id: str
    nombre: str
    pais: str
    enfoque: str
    descripcion: str
    alta: date
    equipo: list[str] = field(default_factory=list)
    autores_github: list[str] = field(default_factory=list)
    discord: str = ""
    x: str = ""
    issue: int | None = None
    demo: bool = False
    avances: list[Avance] = field(default_factory=list)

    @property
    def ultimo(self) -> Avance | None:
        return self.avances[-1] if self.avances else None

    @property
    def progreso(self) -> int:
        return self.ultimo.progreso if self.ultimo else 0

    @property
    def fps(self) -> float | None:
        return self.ultimo.fps if self.ultimo else None

    @property
    def fase(self) -> str:
        return self.ultimo.fase if self.ultimo else "investigacion"

    @property
    def verificacion(self) -> str:
        return self.ultimo.verificacion if self.ultimo else "autodeclarado"

    @property
    def actualizado(self) -> date:
        return self.ultimo.fecha if self.ultimo else self.alta


# ---------------------------------------------------------------- utilidades de texto

def limpiar_texto(valor: object, campo: str, maximo: int, obligatorio: bool = True) -> str:
    if valor is None:
        valor = ""
    if not isinstance(valor, str):
        raise DatoInvalido(f"«{campo}» tiene que ser texto.")
    texto = unicodedata.normalize("NFC", valor)
    # Fuera caracteres de control (salvo saltos de línea) y espacios raros de relleno.
    texto = "".join(c for c in texto if c in "\n" or unicodedata.category(c)[0] != "C")
    texto = re.sub(r"[ \t]+", " ", texto)
    texto = re.sub(r"\n{3,}", "\n\n", texto).strip()
    if obligatorio and not texto:
        raise DatoInvalido(f"Falta «{campo}».")
    if len(texto) > maximo:
        raise DatoInvalido(f"«{campo}» es demasiado largo (máximo {maximo} caracteres).")
    if re.search(r"https?://|www\.", texto, re.I):
        raise DatoInvalido(f"«{campo}» no puede llevar enlaces.")
    return texto


def crear_id(nombre: str) -> str:
    base = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9]+", "-", base).strip("-")[:40].strip("-")
    if not base or not ID_RE.match(base):
        raise DatoInvalido("El nombre del proyecto necesita al menos una letra o número.")
    return base


def limpiar_usuario_github(valor: str) -> str:
    v = valor.strip().lstrip("@")
    if not GITHUB_USER_RE.match(v) or "--" in v or v.endswith("-"):
        raise DatoInvalido(f"«{valor}» no es un usuario de GitHub válido.")
    return v


def limpiar_x(valor: str) -> str:
    v = valor.strip()
    v = re.sub(r"^(https?://)?(www\.)?(x|twitter)\.com/", "", v, flags=re.I).lstrip("@").strip("/")
    if not v:
        return ""
    if not X_USER_RE.match(v):
        raise DatoInvalido("El usuario de X no es válido (solo letras, números y _; máximo 15).")
    return v


def limpiar_discord(valor: str) -> str:
    v = valor.strip().lstrip("@").lower()
    if not v:
        return ""
    if not DISCORD_RE.match(v):
        raise DatoInvalido("El usuario de Discord no es válido (2-32 caracteres: letras, números, _ y .).")
    return v


def leer_fps(valor: object) -> float | None:
    if valor in (None, ""):
        return None
    if isinstance(valor, bool):
        raise DatoInvalido("Los FPS tienen que ser un número.")
    if isinstance(valor, str):
        m = re.fullmatch(r"\s*(\d{1,3}(?:[.,]\d{1,2})?)\s*(?:fps)?\s*", valor, re.I)
        if not m:
            raise DatoInvalido("Los FPS tienen que ser un número (por ejemplo 24 o 17,5).")
        valor = float(m.group(1).replace(",", "."))
    if not isinstance(valor, (int, float)) or not 0 <= valor <= 500:
        raise DatoInvalido("Los FPS tienen que estar entre 0 y 500.")
    return round(float(valor), 1)


def _fecha(valor: object, campo: str) -> date:
    try:
        return date.fromisoformat(str(valor))
    except ValueError as e:
        raise DatoInvalido(f"«{campo}» no es una fecha válida.") from e


def _lista_texto(valor: object, campo: str, maximo: int, largo: int) -> list[str]:
    if not isinstance(valor, list) or len(valor) > maximo:
        raise DatoInvalido(f"«{campo}» tiene que ser una lista de como mucho {maximo} elementos.")
    return [limpiar_texto(v, campo, largo) for v in valor]


# ---------------------------------------------------------------- (de)serialización

def avance_desde_dict(d: dict) -> Avance:
    if not isinstance(d, dict):
        raise DatoInvalido("Avance mal formado.")
    fase = d.get("fase")
    if fase not in FASES:
        raise DatoInvalido(f"Fase desconocida: {fase!r}.")
    hitos = d.get("hitos", [])
    if not isinstance(hitos, list) or any(h not in HITO_PESO for h in hitos) or len(set(hitos)) != len(hitos):
        raise DatoInvalido("Lista de hitos no válida.")
    verif = d.get("verificacion", "autodeclarado")
    if verif not in VERIFICACION:
        raise DatoInvalido(f"Verificación desconocida: {verif!r}.")
    hw_in = d.get("hardware", {}) or {}
    if not isinstance(hw_in, dict) or set(hw_in) - {"cpu", "gpu", "ram"}:
        raise DatoInvalido("Hardware mal formado.")
    hardware = {k: limpiar_texto(v, k.upper(), 60, obligatorio=False) for k, v in hw_in.items()}
    issue = d.get("issue")
    if issue is not None and (not isinstance(issue, int) or issue < 1):
        raise DatoInvalido("Número de issue no válido.")
    bloqueos = d.get("bloqueos", []) or []
    if isinstance(bloqueos, str):
        bloqueos = [b.strip(" -•*	") for b in bloqueos.splitlines()]
    bloqueos = [b for b in bloqueos if isinstance(b, str) and b.strip()]
    if len(bloqueos) > 5:
        raise DatoInvalido("«Qué lo bloquea»: como mucho 5 líneas.")
    return Avance(
        fecha=_fecha(d.get("fecha"), "fecha"),
        fase=fase,
        nota=limpiar_texto(d.get("nota"), "novedad", 500),
        hitos=[k for k, _, _ in HITOS if k in hitos],  # orden canónico
        fps=leer_fps(d.get("fps")),
        hardware={k: v for k, v in hardware.items() if v},
        verificacion=verif,
        issue=issue,
        bloqueos=[limpiar_texto(b, "qué lo bloquea", 160) for b in bloqueos],
    )


def proyecto_desde_dict(d: dict) -> Proyecto:
    if not isinstance(d, dict):
        raise DatoInvalido("Ficha mal formada.")
    pid = d.get("id")
    if not isinstance(pid, str) or not ID_RE.match(pid):
        raise DatoInvalido(f"Identificador no válido: {pid!r}.")
    if d.get("pais") not in PAISES:
        raise DatoInvalido(f"País desconocido: {d.get('pais')!r}.")
    if d.get("enfoque") not in ENFOQUES:
        raise DatoInvalido(f"Enfoque desconocido: {d.get('enfoque')!r}.")
    autores = d.get("autores_github", [])
    if not isinstance(autores, list) or not autores or len(autores) > 10:
        raise DatoInvalido("Hace falta al menos un autor de GitHub (máximo 10).")
    avances = d.get("avances", [])
    if not isinstance(avances, list) or len(avances) > 500:
        raise DatoInvalido("Lista de avances no válida.")
    p = Proyecto(
        id=pid,
        nombre=limpiar_texto(d.get("nombre"), "nombre", 60),
        pais=d["pais"],
        enfoque=d["enfoque"],
        descripcion=limpiar_texto(d.get("descripcion"), "descripción", 600),
        alta=_fecha(d.get("alta"), "alta"),
        equipo=_lista_texto(d.get("equipo", []), "equipo", 12, 40),
        autores_github=[limpiar_usuario_github(a) for a in autores],
        discord=limpiar_discord(d.get("discord", "") or ""),
        x=limpiar_x(d.get("x", "") or ""),
        issue=d.get("issue") if isinstance(d.get("issue"), int) else None,
        demo=bool(d.get("demo", False)),
        avances=[avance_desde_dict(a) for a in avances],
    )
    p.avances.sort(key=lambda a: (a.fecha, a.issue or 0))
    return p


def avance_a_dict(a: Avance) -> dict:
    d: dict = {"fecha": a.fecha.isoformat(), "fase": a.fase, "hitos": a.hitos, "nota": a.nota,
               "verificacion": a.verificacion}
    if a.fps is not None:
        d["fps"] = a.fps
    if a.hardware:
        d["hardware"] = a.hardware
    if a.bloqueos:
        d["bloqueos"] = a.bloqueos
    if a.issue is not None:
        d["issue"] = a.issue
    return d


def proyecto_a_dict(p: Proyecto) -> dict:
    d: dict = {
        "id": p.id, "nombre": p.nombre, "pais": p.pais, "enfoque": p.enfoque,
        "descripcion": p.descripcion, "alta": p.alta.isoformat(), "equipo": p.equipo,
        "autores_github": p.autores_github,
    }
    if p.discord:
        d["discord"] = p.discord
    if p.x:
        d["x"] = p.x
    if p.issue is not None:
        d["issue"] = p.issue
    if p.demo:
        d["demo"] = True
    d["avances"] = [avance_a_dict(a) for a in p.avances]
    return d


def cargar_proyectos(carpeta: Path) -> list[Proyecto]:
    proyectos = []
    if not carpeta.is_dir():
        return proyectos
    for ruta in sorted(carpeta.glob("*.json")):
        try:
            p = proyecto_desde_dict(json.loads(ruta.read_text(encoding="utf-8")))
        except (DatoInvalido, json.JSONDecodeError) as e:
            raise DatoInvalido(f"{ruta.name}: {e}") from e
        if p.id != ruta.stem:
            raise DatoInvalido(f"{ruta.name}: el id «{p.id}» no coincide con el nombre del archivo.")
        proyectos.append(p)
    return proyectos


def guardar_proyecto(p: Proyecto, carpeta: Path) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{p.id}.json"
    ruta.write_text(json.dumps(proyecto_a_dict(p), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return ruta


def ranking(proyectos: list[Proyecto]) -> list[Proyecto]:
    """Más progreso primero; a igualdad, mejor verificado, más FPS y más reciente."""
    return sorted(
        proyectos,
        key=lambda p: (-p.progreso, -VERIF_ORDEN[p.verificacion], -(p.fps or 0),
                       -p.actualizado.toordinal(), p.nombre.lower()),
    )
