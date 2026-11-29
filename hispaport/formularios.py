"""Formularios de GitHub Issues: definición única, generación de las plantillas YAML y lectura.

Flujo: el equipo rellena «Registrar proyecto» o «Publicar avance» en GitHub → un moderador
revisa y pone la etiqueta `aprobado` → la Action llama a tools/ingesta.py, que usa este módulo
para convertir el cuerpo del issue en la ficha JSON. El cuerpo del issue es dato no confiable.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date

from . import modelo as m

SIN_RESPUESTA = "_No response_"


@dataclass
class Campo:
    id: str
    tipo: str  # input | textarea | dropdown | checkboxes
    etiqueta: str
    descripcion: str = ""
    obligatorio: bool = False
    opciones: list[str] = field(default_factory=list)
    placeholder: str = ""
    obligatorias: list[bool] | None = None  # checkboxes que hay que marcar sí o sí


NORMAS = [
    "No distribuyo el juego ni archivos filtrados, ni enlazaré descargas o ejecutables.",
    "Lo que publico es mío o de mi equipo y acepto que aparezca en HispaPort.",
]

ALTA = [
    Campo("nombre", "input", "Nombre del proyecto", "Como queréis que aparezca en el ranking (máx. 60).", True,
          placeholder="Ej.: Proyecto Vicecity"),
    Campo("pais", "dropdown", "País", "Desde dónde trabaja el equipo (el de la mayoría).", True,
          opciones=list(m.PAISES.values())),
    Campo("enfoque", "dropdown", "Enfoque técnico", obligatorio=True, opciones=list(m.ENFOQUES.values())),
    Campo("descripcion", "textarea", "Descripción", "Qué hacéis y cómo, en 1-3 frases. Sin enlaces (máx. 600).", True),
    Campo("equipo", "input", "Equipo", "Nombres o alias separados por comas.", placeholder="Ana, Txema, El Chino"),
    Campo("coautores", "input", "Coautores en GitHub",
          "Usuarios de GitHub que también podrán publicar avances (tú ya estás incluido).",
          placeholder="@usuario1, @usuario2"),
    Campo("discord", "input", "Usuario de Discord", "Opcional. Para que la comunidad pueda contactaros."),
    Campo("x", "input", "Usuario de X", "Opcional. Sin la @.", placeholder="mi_proyecto"),
    Campo("normas", "checkboxes", "Normas", obligatorio=True, opciones=NORMAS, obligatorias=[True, True]),
]

AVANCE = [
    Campo("proyecto", "input", "Identificador del proyecto",
          "Aparece en vuestra ficha de HispaPort («ID del proyecto»).", True, placeholder="proyecto-vicecity"),
    Campo("etapa", "dropdown", "Hasta dónde llega",
          "La etapa más alta que alcanzáis hoy. Da de 0 a 50 puntos: " + " · ".join(
              f"{n} ({pts}): {d}" for _, n, pts, d in m.ETAPAS),
          obligatorio=True, opciones=[n for _, n, _, _ in m.ETAPAS]),
    Campo("historia", "dropdown", "Historia",
          "Hasta dónde se puede jugar. Junto con gráficos, rendimiento y estabilidad, suma los últimos "
          "50 puntos, pero solo cuenta si habéis llegado a «Jugable».",
          opciones=list(m.HISTORIA.values())),
    Campo("graficos", "dropdown", "Gráficos", "Lo cerca que está la imagen de la consola.",
          opciones=list(m.GRAFICOS.values())),
    Campo("estabilidad", "dropdown", "Estabilidad", "Cuánto aguanta sin cerrarse.",
          opciones=list(m.ESTABILIDAD.values())),
    Campo("fps", "input", "FPS medios",
          "Opcional. Número aproximado jugando en el PC de pruebas (rendimiento = FPS ÷ 30, máx. 10 puntos).",
          placeholder="24"),
    Campo("nota", "textarea", "Novedad", "Qué habéis conseguido desde el último avance. Sin enlaces (máx. 500).", True),
    Campo("funciona", "textarea", "Qué funciona",
          "Opcional. Lo más destacable que ya funciona, una cosa por línea (máx. 5 líneas de 160 caracteres).",
          placeholder="Conducción y físicas de vehículos\nGuardado de partida"),
    Campo("bloqueos", "textarea", "Qué lo bloquea",
          "Opcional. Lo que falla o falta, una cosa por línea (máx. 5 líneas de 160 caracteres).",
          placeholder="Sin audio en cinemáticas\nTirones al compilar shaders"),
    Campo("cpu", "input", "CPU de pruebas", placeholder="Ryzen 7 5800X3D"),
    Campo("gpu", "input", "GPU de pruebas", placeholder="RTX 4070"),
    Campo("ram", "input", "RAM", placeholder="32 GB"),
    Campo("evidencia", "textarea", "Evidencia para moderación",
          "Vídeo o captura vuestra que lo demuestre (YouTube, X…). Solo la ve el equipo de moderación: "
          "la web NO la enlaza. Sin evidencia el avance sale como «Autodeclarado»."),
    Campo("normas", "checkboxes", "Normas", obligatorio=True, opciones=NORMAS, obligatorias=[True, True]),
]

FORMULARIOS = {
    "alta-proyecto": ("Registrar proyecto", "Da de alta tu port en el ranking hispano de HispaPort.",
                      "[Alta] ", ALTA),
    "avance": ("Publicar avance", "Cuenta un progreso nuevo de tu proyecto: etapa, historia, gráficos, FPS y estabilidad.",
               "[Avance] ", AVANCE),
}


# ------------------------------------------------------------------- generación YAML

def _y(texto: str) -> str:
    return json.dumps(texto, ensure_ascii=False)  # una cadena JSON es YAML válido


def plantilla_yaml(clave: str) -> str:
    nombre, descripcion, prefijo, campos = FORMULARIOS[clave]
    lineas = [
        "# Generado por tools/plantillas.py desde hispaport/formularios.py. No lo edites a mano.",
        f"name: {_y(nombre)}",
        f"description: {_y(descripcion)}",
        f"title: {_y(prefijo)}",
        f"labels: [{_y(clave)}]",
        "body:",
        "  - type: markdown",
        "    attributes:",
        "      value: " + _y("Un moderador revisará el formulario. Cuando lo apruebe, la web se actualiza "
                             "sola en unos minutos. **Nunca** pongas enlaces de descarga ni archivos del juego."),
    ]
    for c in campos:
        lineas += [f"  - type: {c.tipo}", f"    id: {c.id}", "    attributes:", f"      label: {_y(c.etiqueta)}"]
        if c.descripcion:
            lineas.append(f"      description: {_y(c.descripcion)}")
        if c.placeholder:
            lineas.append(f"      placeholder: {_y(c.placeholder)}")
        if c.tipo == "dropdown":
            lineas.append("      options:")
            lineas += [f"        - {_y(o)}" for o in c.opciones]
        if c.tipo == "checkboxes":
            lineas.append("      options:")
            for i, o in enumerate(c.opciones):
                lineas.append(f"        - label: {_y(o)}")
                if c.obligatorias and c.obligatorias[i]:
                    lineas.append("          required: true")
        if c.obligatorio and c.tipo != "checkboxes":
            lineas += ["    validations:", "      required: true"]
    return "\n".join(lineas) + "\n"


# ------------------------------------------------------------------- lectura del issue

def leer_cuerpo(cuerpo: str, campos: list[Campo]) -> dict[str, str]:
    """Trocea el Markdown que GitHub genera («### Etiqueta» + respuesta) en orden del formulario.

    Se busca cada encabezado después del anterior, así un «### …» escrito dentro de una
    respuesta solo puede afectar a campos posteriores, que se validan igual.
    """
    texto = (cuerpo or "").replace("\r\n", "\n")
    posiciones = []
    desde = 0
    for c in campos:
        mt = re.compile(r"^### " + re.escape(c.etiqueta) + r"[ \t]*$", re.M).search(texto, desde)
        if not mt:
            raise m.DatoInvalido(f"No encuentro el campo «{c.etiqueta}». ¿Usaste la plantilla sin tocar los títulos?")
        posiciones.append((c.id, mt.start(), mt.end()))
        desde = mt.end()
    valores = {}
    for i, (cid, _, fin) in enumerate(posiciones):
        corte = posiciones[i + 1][1] if i + 1 < len(posiciones) else len(texto)
        valor = texto[fin:corte].strip()
        valores[cid] = "" if valor == SIN_RESPUESTA else valor
    return valores


def marcados(valor: str, opciones: list[str]) -> list[str]:
    hechos = set()
    for linea in valor.splitlines():
        mt = re.match(r"^\s*-\s*\[([ xX])\]\s*(.+?)\s*$", linea)
        if mt and mt.group(1) in "xX":
            hechos.add(mt.group(2))
    return [o for o in opciones if o in hechos]


def _de_opcion(valor: str, tabla: dict[str, str], campo: str) -> str:
    for clave, texto in tabla.items():
        if valor.strip() == texto:
            return clave
    raise m.DatoInvalido(f"Opción no válida en «{campo}».")


def _normas_ok(valor: str) -> None:
    if marcados(valor, NORMAS) != NORMAS:
        raise m.DatoInvalido("Hay que aceptar las normas para publicar en HispaPort.")


def alta_desde_issue(cuerpo: str, autor: str, numero: int, hoy: date) -> m.Proyecto:
    v = leer_cuerpo(cuerpo, ALTA)
    _normas_ok(v["normas"])
    nombre = m.limpiar_texto(v["nombre"], "Nombre del proyecto", 60)
    autores = [m.limpiar_usuario_github(autor)]
    for trozo in re.split(r"[,\s]+", v["coautores"]):
        if trozo.strip():
            u = m.limpiar_usuario_github(trozo)
            if u.lower() not in (a.lower() for a in autores):
                autores.append(u)
    equipo = [e for e in (t.strip() for t in v["equipo"].split(",")) if e]
    datos = {
        "id": m.crear_id(nombre), "nombre": nombre,
        "pais": _de_opcion(v["pais"], m.PAISES, "País"),
        "enfoque": _de_opcion(v["enfoque"], m.ENFOQUES, "Enfoque técnico"),
        "descripcion": v["descripcion"], "alta": hoy.isoformat(), "equipo": equipo,
        "autores_github": autores, "discord": v["discord"], "x": v["x"], "issue": numero, "avances": [],
    }
    return m.proyecto_desde_dict(datos)


def avance_desde_issue(cuerpo: str, numero: int, hoy: date, verificado: bool) -> tuple[str, m.Avance]:
    v = leer_cuerpo(cuerpo, AVANCE)
    _normas_ok(v["normas"])
    pid = v["proyecto"].strip().lower()
    if not m.ID_RE.match(pid):
        raise m.DatoInvalido("El identificador del proyecto no es válido.")
    if verificado:
        verif = "verificado"
    elif v["evidencia"].strip():
        verif = "revisado"
    else:
        verif = "autodeclarado"
    datos = {
        "fecha": hoy.isoformat(),
        "etapa": _de_opcion(v["etapa"], m.ETAPA_NOMBRE, "Hasta dónde llega"),
        "historia": _de_opcion(v["historia"], m.HISTORIA, "Historia") if v["historia"] else None,
        "graficos": _de_opcion(v["graficos"], m.GRAFICOS, "Gráficos") if v["graficos"] else None,
        "estabilidad": _de_opcion(v["estabilidad"], m.ESTABILIDAD, "Estabilidad") if v["estabilidad"] else None,
        "fps": v["fps"], "nota": v["nota"], "verificacion": verif, "issue": numero,
        "hardware": {k: v[k] for k in ("cpu", "gpu", "ram") if v[k]},
        "funciona": v["funciona"], "bloqueos": v["bloqueos"],
    }
    return pid, m.avance_desde_dict(datos)
