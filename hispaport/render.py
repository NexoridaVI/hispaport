"""HTML de HispaPort. Todo texto de terceros pasa por esc(). Sin estilos ni scripts en línea
(la CSP solo permite 'self'), así que las barras y gráficas son SVG con atributos."""
from __future__ import annotations

import html
import json
import re
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime
from urllib.parse import quote

from . import modelo as m

MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def esc(t: object) -> str:
    return html.escape(str(t), quote=True)


def fecha_corta(d: date) -> str:
    return f"{d.day} {MESES[d.month - 1]} {d.year}"


def hace(d: date, hoy: date) -> str:
    dias = (hoy - d).days
    if dias <= 0:
        return "hoy"
    if dias == 1:
        return "ayer"
    if dias < 30:
        return f"hace {dias} días"
    return fecha_corta(d)


def fps_txt(fps: float | None) -> str:
    return "—" if fps is None else f"{fps:g}".replace(".", ",")


def barra(pct: int, clase: str = "") -> str:
    pct = max(0, min(100, int(pct)))
    return (f'<svg class="barra {clase}" viewBox="0 0 100 8" preserveAspectRatio="none" role="img" '
            f'aria-label="Progreso {pct} %"><rect class="barra-fondo" width="100" height="8" rx="4"/>'
            f'<rect class="barra-valor" width="{pct}" height="8" rx="4"/></svg>')


def pais(codigo: str, con_nombre: bool = True) -> str:
    nombre = m.PAISES.get(codigo, codigo)
    txt = f' <span class="pais-nombre">{esc(nombre)}</span>' if con_nombre else ""
    return f'<span class="pais" title="{esc(nombre)}"><b>{esc(codigo)}</b>{txt}</span>'


def iniciales(nombre: str) -> str:
    palabras = [w for w in re.split(r"[\s\-_.]+", nombre) if w]
    if len(palabras) >= 2:
        return (palabras[0][0] + palabras[1][0]).upper()
    return nombre[:2].capitalize()


def pct_txt(valor: float) -> str:
    """73.1 → «73,1»; 40.0 → «40»."""
    return f"{round(valor, 1):g}".replace(".", ",")


def barra_pista(pct: float, clase: str = "") -> str:
    """Barra 0-100: relleno continuo hasta pct (azul → oro según la posición), con un corte en cada
    etapa (10, 20, 30, 40 y 50); el tramo 50-100 es el de las cuatro barras."""
    pct = max(0.0, min(100.0, float(pct)))
    cortes = "".join(f'<rect x="{pts - .2:g}" width=".4" height="10" class="pista-corte"/>'
                     for _, _, pts, _ in m.ETAPAS[1:])
    return f"""<svg class="pista-barra {clase}" viewBox="0 0 100 10" preserveAspectRatio="none" role="img" aria-label="{pct_txt(pct)} de 100 puntos">
    <defs>
      <linearGradient id="pista-grad" gradientUnits="userSpaceOnUse" x1="0" x2="100" y1="0" y2="0"><stop offset="0" stop-color="#5b6cff"/><stop offset=".55" stop-color="#b0a6f5"/><stop offset="1" stop-color="#e8b84a"/></linearGradient>
      <clipPath id="pista-clip"><rect width="100" height="10" rx="1.2" ry="5"/></clipPath>
    </defs>
    <g clip-path="url(#pista-clip)">
      <rect width="100" height="10" class="pista-fondo"/>
      <rect width="{pct:g}" height="10" fill="url(#pista-grad)"/>
      {cortes}
    </g>
  </svg>"""


def etapa_alcanzada(etapa: str, k: str) -> bool:
    return m.ETAPA_ORDEN[k] <= m.ETAPA_ORDEN[etapa]


def sello(verif: str) -> str:
    return f'<span class="sello sello-{esc(verif)}">{esc(m.VERIFICACION[verif])}</span>'


class Sitio:
    def __init__(self, cfg: dict, proyectos: list[m.Proyecto], hoy: date, demo: bool = False):
        self.cfg = cfg
        self.proyectos = m.ranking(proyectos)
        self.hoy = hoy
        self.demo = demo
        self.repo = (cfg.get("repo") or "").strip()
        self.version = cfg.get("_version", "1")  # build.py pone un hash de static/ para romper la caché

    # ------------------------------------------------------------ enlaces
    def form_url(self, clave: str, root: str, proyecto: str = "") -> str:
        if not self.repo:
            return f"{root}participar.html#formularios"
        url = f"https://github.com/{quote(self.repo, safe='/')}/issues/new?template={clave}.yml"
        if proyecto:
            url += f"&proyecto={quote(proyecto)}&title={quote('[Avance] ' + proyecto)}"
        return url

    # ------------------------------------------------------------ plantilla común
    def pagina(self, titulo: str, descripcion: str, cuerpo: str, root: str, activo: str) -> str:
        nav = [("index.html", "Ranking", "ranking"), ("index.html#avances", "Avances", "avances"),
               ("participar.html", "Participar", "participar")]
        enlaces = "".join(
            f'<a href="{root}{h}"{" aria-current=\"page\"" if k == activo else ""}>{t}</a>' for h, t, k in nav)
        aviso_demo = ('<div class="aviso-demo">Vista previa con <b>datos de ejemplo</b>: '
                      'estos proyectos no existen.</div>') if self.demo else ""
        pw = esc(self.cfg.get("portwatch", "https://portwatch-vi.xyz/"))
        discord = self.cfg.get("discord") or ""
        enlace_discord = f'<a href="{esc(discord)}" rel="noopener">Discord</a> · ' if discord else ""
        canon = self.cfg.get("url") or ""
        return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>{esc(titulo)}</title>
<meta name="description" content="{esc(descripcion)}">
<meta property="og:title" content="{esc(titulo)}">
<meta property="og:description" content="{esc(descripcion)}">
<meta property="og:locale" content="es_ES">
{f'<link rel="canonical" href="{esc(canon)}">' if canon and activo == "ranking" else ""}
<link rel="icon" href="{root}static/favicon.svg" type="image/svg+xml">
<link rel="alternate" type="application/rss+xml" title="Avances de HispaPort" href="{root}feed.xml">
<link rel="stylesheet" href="{root}static/style.css?v={self.version}">
<script src="{root}static/app.js?v={self.version}" defer></script>
</head>
<body>
<div class="fondo" aria-hidden="true"><i></i><i></i><i></i></div>
{aviso_demo}
<header class="cabecera">
  <a class="marca" href="{root}index.html" aria-label="HispaPort, inicio">
    <img src="{root}static/favicon.svg" alt="" width="34" height="34"><span>Hispa<em>Port</em></span>
  </a>
  <nav class="menu">{enlaces}<a class="externo" href="{pw}" rel="noopener">Ranking mundial ↗</a></nav>
</header>
<main>
{cuerpo}
</main>
<footer class="pie">
  <p><b>HispaPort</b> · El ranking de los ports de GTA VI hechos en España y Latinoamérica.</p>
  <p>{enlace_discord}<a href="{root}feed.xml">RSS</a> · <a href="{root}data/proyectos.json">Datos JSON</a> · Ranking mundial en <a href="{pw}" rel="noopener">PortWatch VI</a></p>
  <p class="legal">Proyecto de la comunidad sin relación con Rockstar Games ni Take-Two Interactive. HispaPort no aloja ni enlaza el juego, archivos filtrados ni descargas. Los datos los publican los propios equipos; los marcados como «Autodeclarado» no se han comprobado.</p>
</footer>
<dialog id="aviso-proximamente" class="aviso-proximamente" aria-labelledby="titulo-proximamente" closedby="any">
  <h2 id="titulo-proximamente">Disponible muy pronto</h2>
  <form method="dialog">
    <button class="boton boton-principal" autofocus>Cerrar</button>
  </form>
</dialog>
</body>
</html>
"""

    # ------------------------------------------------------------ portada
    def portada(self) -> str:
        ps = self.proyectos
        avances = sorted(((p, a) for p in ps for a in p.avances), key=lambda t: (t[1].fecha, t[1].issue or 0),
                         reverse=True)
        paises = Counter(p.pais for p in ps)
        root = ""

        hero = f"""
<section class="hero">
  <p class="antetitulo"><span>España</span><span>Latinoamérica</span><span>GTA VI en PC</span></p>
  <h1>Los ports de GTA VI<br><span class="degradado">hechos en español</span></h1>
  <p class="entradilla">El ranking de los equipos hispanohablantes que intentan llevar GTA VI a PC. Cada equipo publica sus avances y la comunidad sigue su progreso semana a semana.</p>
  <div class="acciones">
    <button class="boton boton-principal" type="button" data-proximamente aria-haspopup="dialog">Registrar mi proyecto</button>
    <button class="boton" type="button" data-proximamente aria-haspopup="dialog">Publicar un avance</button>
  </div>
</section>"""

        if ps:
            filtros = '<button type="button" class="chip" data-filtro="" aria-pressed="true">Todos</button>' + "".join(
                f'<button type="button" class="chip" data-filtro="{esc(c)}" aria-pressed="false">'
                f'{esc(c)} <small>{n}</small></button>' for c, n in paises.most_common())
            filas = "".join(self._tarjeta(i + 1, p) for i, p in enumerate(ps))
            ranking = f"""
<section class="bloque" id="ranking">
  <div class="bloque-cab">
    <h2>Ranking hispano</h2>
    <p>Ordenado por puntuación: etapa alcanzada y, desde «Jugable», cuatro barras. <a href="participar.html#puntuacion">¿Cómo se calcula?</a></p>
  </div>
  <div class="filtros" role="group" aria-label="Filtrar por país">{filtros}</div>
  <ol class="ranking-tarjetas">{filas}</ol>
  <p class="vacio-filtro" hidden>No hay proyectos de ese país todavía.</p>
</section>"""
        else:
            ranking = f"""
<section class="bloque" id="ranking">
  <div class="tarjeta vacio">
    <h2>Aún no hay proyectos</h2>
    <p>¿Estás portando GTA VI desde España o Latinoamérica? Registra tu proyecto y sé el primero del ranking.</p>
    <button class="boton boton-principal" type="button" data-proximamente aria-haspopup="dialog">Registrar mi proyecto</button>
  </div>
</section>"""

        if avances:
            items = "".join(self._avance_li(p, a, root, con_proyecto=True) for p, a in avances[:12])
            bloque_avances = f"""
<section class="bloque" id="avances">
  <div class="bloque-cab"><h2>Últimos avances</h2><p>Lo que han publicado los equipos. También por <a href="feed.xml">RSS</a>.</p></div>
  <ol class="linea">{items}</ol>
</section>"""
        else:
            bloque_avances = ""

        if paises:
            maxn = max(paises.values())
            barras = "".join(
                f'<li><span class="pais-fila">{pais(c)}</span>{barra(round(n * 100 / maxn), "fina")}<b>{n}</b></li>'
                for c, n in paises.most_common())
            bloque_paises = f"""
<section class="bloque dos-col">
  <div class="tarjeta">
    <h2>Por país</h2>
    <ul class="paises">{barras}</ul>
  </div>
  {self._como_funciona(root)}
</section>"""
        else:
            bloque_paises = f'<section class="bloque">{self._como_funciona(root)}</section>'

        cuerpo = hero + self._panel_general(root) + ranking + bloque_avances + bloque_paises + self._antiestafas()
        return self.pagina("HispaPort · Ports de GTA VI hechos en España y Latinoamérica",
                           "Ranking y avances de los ports de GTA VI a PC hechos por equipos de España y Latinoamérica.",
                           cuerpo, root, "ranking")

    # ------------------------------------------------------------ panel de progreso general
    def _serie_lider(self) -> list[tuple[date, int]]:
        """Mejor progreso del ranking cada día (último avance de cada proyecto hasta ese día)."""
        avs = sorted(((a.fecha, p.id, a.progreso) for p in self.proyectos for a in p.avances))
        if not avs:
            return []
        inicio = max(avs[0][0], self.hoy - timedelta(days=120))
        fin = max(self.hoy, avs[-1][0])
        actual: dict[str, int] = {}
        serie, i, dia = [], 0, avs[0][0]
        while dia <= fin:
            while i < len(avs) and avs[i][0] <= dia:
                actual[avs[i][1]] = avs[i][2]
                i += 1
            if dia >= inicio:
                serie.append((dia, max(actual.values(), default=0)))
            dia += timedelta(days=1)
        return serie

    def _grafica_lider(self) -> str:
        serie = self._serie_lider()
        if len(serie) < 2:
            return '<p class="nota">La evolución diaria aparece cuando haya avances en al menos dos días.</p>'
        w, h = 600, 110
        n = len(serie) - 1
        pts = [(i / n * w, h - 6 - v / 100 * (h - 12)) for i, (_, v) in enumerate(serie)]
        linea = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        area = f"0,{h} {linea} {w},{h}"
        return f"""
<svg class="grafica-lider" viewBox="0 0 {w} {h}" preserveAspectRatio="none" role="img"
     aria-label="Progreso del líder día a día: de {serie[0][1]} % a {serie[-1][1]} %">
  <defs>
    <linearGradient id="gl-linea" x1="0" x2="1" y1="0" y2="0"><stop offset="0" stop-color="#8f9bff"/><stop offset="1" stop-color="#e8b84a"/></linearGradient>
    <linearGradient id="gl-area" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#e8b84a" stop-opacity=".22"/><stop offset="1" stop-color="#e8b84a" stop-opacity="0"/></linearGradient>
  </defs>
  <polygon points="{area}" fill="url(#gl-area)"/>
  <polyline points="{linea}" fill="none" stroke="url(#gl-linea)" stroke-width="2.5" vector-effect="non-scaling-stroke" stroke-linejoin="round"/>
</svg>
<p class="grafica-fechas"><span>{esc(fecha_corta(serie[0][0]))}</span><span>hoy · {serie[-1][1]} %</span></p>"""

    def _pista(self, root: str) -> str:
        con = [p for p in self.proyectos if p.avances]
        lider = con[0] if con else None
        # Avatares: los 8 mejores, colocados en su puntuación; si se pisan, suben un nivel.
        niveles: list[int] = []
        avatares = []
        for p in sorted(con[:8], key=lambda p: p.progreso):
            x = max(2, min(98, round(p.progreso)))
            nivel = next((i for i, ult in enumerate(niveles) if x - ult >= 6), len(niveles))
            nivel = min(nivel, 3)
            if nivel == len(niveles):
                niveles.append(x)
            else:
                niveles[nivel] = x
            es_lider = ""
            if p is lider:  # la etiqueta del líder no puede salirse por los bordes
                es_lider = " lider" + (" der" if x >= 80 else " izq" if x <= 20 else "")
            avatares.append(
                f'<a class="avatar x-{x} nivel-{nivel}{es_lider}" href="{root}proyecto/{esc(p.id)}.html" '
                f'title="{esc(p.nombre)} · {pct_txt(p.progreso)} %"><span>{esc(iniciales(p.nombre))}</span></a>')
        alto = f"alto-{min(len(niveles), 4)}"
        etiquetas = []
        for i, (k, nombre, pts, _) in enumerate(m.ETAPAS):
            hecho = " si" if lider and etapa_alcanzada(lider.etapa, k) else ""
            ancho = "peso-50" if k == "jugable" else "peso-10"
            extra = ('<em>Historia · Gráficos · Rendimiento · Estabilidad</em>' if k == "jugable" else "")
            etiquetas.append(f'<span class="{ancho}{" abajo" if i % 2 else ""}{hecho}">'
                             f'<b>{pts} %</b>{esc(nombre)}{extra}</span>')
        return f"""
<div class="pista">
  <div class="pista-avatares {alto}">{"".join(avatares)}</div>
  {barra_pista(lider.progreso if lider else 0)}
  <div class="pista-etiquetas">{"".join(etiquetas)}</div>
  <p class="pista-fin"><b>100 %</b><span>Completo</span></p>
</div>"""

    def _panel_general(self, root: str) -> str:
        con = [p for p in self.proyectos if p.avances]
        lider = con[0] if con else None
        semana = self.hoy - timedelta(days=7)
        n_semana = sum(1 for p in self.proyectos for a in p.avances if a.fecha > semana)
        arrancan = sum(1 for p in con if etapa_alcanzada(p.etapa, "exe"))
        if lider:
            top3 = [p.progreso for p in con[:3]]
            cifra = pct_txt(lider.progreso)
            texto = (f'Líder: <a href="{root}proyecto/{esc(lider.id)}.html"><b>{esc(lider.nombre)}</b></a> '
                     f'{pais(lider.pais)} · ha llegado a «{esc(m.ETAPA_NOMBRE[lider.etapa])}» {sello(lider.verificacion)}')
            tiles = [(m.ETAPA_NOMBRE[lider.etapa], "etapa más avanzada"),
                     (f"{pct_txt(sum(top3) / len(top3))} %", f"media del top {len(top3)}"),
                     (f"{arrancan} / {len(self.proyectos)}", "arrancan el juego"),
                     (str(n_semana), "avances esta semana")]
        else:
            cifra = "0"
            texto = "Todavía no hay líder: el primer equipo que publique un avance aparecerá aquí."
            tiles = [("—", "etapa más avanzada"), ("—", "media del top 3"),
                     (f"0 / {len(self.proyectos)}", "arrancan el juego"), ("0", "avances esta semana")]
        cajas = "".join(f'<div><b>{esc(v)}</b><span>{esc(t)}</span></div>' for v, t in tiles)
        return f"""
<section class="bloque" id="progreso">
  <div class="tarjeta panel-general">
    <p class="panel-titulo">Progreso general · el proyecto hispano más cerca de ser jugable</p>
    <p class="cifra-gigante"><span class="degradado">{cifra}</span><sup>%</sup></p>
    <p class="panel-lider">{texto}</p>
    <div class="panel-cajas">{cajas}</div>
    {self._pista(root)}
    <div class="panel-grafica">
      <p class="panel-sub">Puntuación del líder, día a día</p>
      {self._grafica_lider()}
    </div>
  </div>
</section>"""

    def _barras_html(self, ult: m.Avance | None) -> str:
        """Las cuatro barras (historia, gráficos, rendimiento, estabilidad) con su nivel."""
        if ult:
            filas = ult.barras()
        else:
            filas = [(k, n, 0.0, mx, "Sin datos") for k, n, mx, _ in m.BARRAS]
        cuenta = "" if ult and ult.jugable else " no-cuenta"
        cajas = "".join(
            f'<div class="{k}{cuenta}"><p><b>{esc(n)}</b><span title="{esc(t)}">{esc(t)}</span></p>'
            f'{barra(round(pts * 100 / mx), "mini")}</div>' for k, n, pts, mx, t in filas)
        aviso = ('<p class="nota-barras">Estas barras suman puntos a partir de «Jugable».</p>' if cuenta else "")
        return f'<div class="tp-metricas">{cajas}</div>{aviso}'

    # ------------------------------------------------------------ tarjeta del ranking
    def _tarjeta(self, pos: int, p: m.Proyecto) -> str:
        top = " top" if pos <= 3 and p.progreso > 0 else ""
        ult = p.ultimo
        ficha = f"proyecto/{esc(p.id)}.html"
        puntos = "".join(f'<li class="{"si" if etapa_alcanzada(p.etapa, k) else "no"}">{esc(n)}</li>'
                         for k, n, _, _ in m.ETAPAS)
        funciona = list(ult.funciona) if ult else []
        if ult and not funciona:
            funciona = [f"{m.ETAPA_NOMBRE[ult.etapa]}: " + next(d for k, _, _, d in m.ETAPAS if k == ult.etapa)]
        if ult and ult.fps is not None:
            gpu = ult.hardware.get("gpu")
            funciona.append(f"{fps_txt(ult.fps)} FPS de media" + (f" con {gpu}" if gpu else ""))
        ok = "".join(f"<li>{esc(t)}</li>" for t in funciona) or '<li class="vacio">Todavía nada.</li>'
        ko = "".join(f"<li>{esc(t)}</li>" for t in (ult.bloqueos if ult else [])) or \
            '<li class="vacio">El equipo no ha indicado bloqueos.</li>'
        equipo = ", ".join(p.equipo[:4]) + ("…" if len(p.equipo) > 4 else "")
        ultima = (f'<p class="tp-novedad"><b>Última novedad ({esc(fecha_corta(ult.fecha))}):</b> {esc(ult.nota)}</p>'
                  if ult else "")
        fps_chip = f'<span class="chip-dato">{fps_txt(p.fps)} FPS</span>' if p.fps is not None else ""
        return f"""
<li class="tp{top}" data-pais="{esc(p.pais)}">
  <div class="tp-cab">
    <span class="pos">{pos}</span>
    <span class="avatar-g" aria-hidden="true">{esc(iniciales(p.nombre))}</span>
    <div class="tp-titulo"><a href="{ficha}"><b>{esc(p.nombre)}</b></a><small>{esc(equipo or m.PAISES[p.pais])}</small></div>
    <div class="tp-pct"><b>{pct_txt(p.progreso)}<small>%</small></b><span>{esc(m.ETAPA_NOMBRE[p.etapa])}</span></div>
  </div>
  <div class="tp-chips"><span class="chip-dato">{esc(m.ENFOQUES[p.enfoque])}</span>{pais(p.pais)}{fps_chip}{sello(p.verificacion)}</div>
  <p class="tp-desc">{esc(p.descripcion)}</p>
  {barra_pista(p.progreso, "pequena")}
  <ul class="tp-puntos">{puntos}</ul>
  {self._barras_html(ult)}
  <details class="tp-detalles">
    <summary><span class="ver">Ver detalles</span><span class="ocultar">Ocultar detalles</span></summary>
    <div class="tp-listas">
      <div><h3>Qué funciona</h3><ul class="ok">{ok}</ul></div>
      <div><h3>Qué lo bloquea</h3><ul class="ko">{ko}</ul></div>
    </div>
    {ultima}
  </details>
  <div class="tp-pie">
    <span>{len(p.avances)} {"avance" if len(p.avances) == 1 else "avances"}</span>
    <span>Actualizado {esc(hace(p.actualizado, self.hoy))}</span>
    <a class="boton boton-peq" href="{ficha}">Ver ficha</a>
  </div>
</li>"""

    def _avance_li(self, p: m.Proyecto, a: m.Avance, root: str, con_proyecto: bool) -> str:
        cab = (f'<a href="{root}proyecto/{esc(p.id)}.html"><b>{esc(p.nombre)}</b></a> {pais(p.pais, False)}'
               if con_proyecto else f"<b>{esc(m.ETAPA_NOMBRE[a.etapa])}</b>")
        datos = [f"{pct_txt(a.progreso)} %"]
        if a.fps is not None:
            datos.append(f"{fps_txt(a.fps)} FPS")
        if con_proyecto:
            datos.append(esc(m.ETAPA_NOMBRE[a.etapa]))
        hw = " · ".join(esc(a.hardware[k]) for k in ("cpu", "gpu", "ram") if k in a.hardware)
        nota = esc(a.nota).replace("\n", "<br>")
        return f"""
<li>
  <time datetime="{a.fecha.isoformat()}">{esc(hace(a.fecha, self.hoy))}</time>
  <div class="linea-cab">{cab} <span class="datos">{" · ".join(datos)}</span> {sello(a.verificacion)}</div>
  <p>{nota}</p>
  {f'<p class="hw">Probado en {hw}</p>' if hw else ""}
</li>"""

    def _como_funciona(self, root: str) -> str:
        return f"""
<div class="tarjeta pasos">
  <h2>¿Cómo muestran su progreso?</h2>
  <ol>
    <li><b>Registro.</b> El equipo rellena el formulario «Registrar proyecto» en GitHub.</li>
    <li><b>Avances.</b> Cada vez que consiguen algo, publican un avance: fase, hitos, FPS y equipo de pruebas.</li>
    <li><b>Moderación.</b> Un moderador revisa la evidencia y lo aprueba. La web se actualiza sola en minutos.</li>
  </ol>
  <a class="boton" href="{root}participar.html">Cómo participar</a>
</div>"""

    def _antiestafas(self) -> str:
        return """
<section class="bloque">
  <div class="tarjeta alerta">
    <h2>Cuidado con las estafas</h2>
    <p>Ningún port descarga el juego por ti. Cualquier «instalador de GTA VI para PC», .exe suelto o enlace de descarga que veas por ahí es casi seguro malware. HispaPort nunca enlaza descargas: si alguien te pasa una diciendo que viene de aquí, es mentira.</p>
  </div>
</section>"""

    # ------------------------------------------------------------ ficha de proyecto
    def ficha(self, p: m.Proyecto) -> str:
        root = "../"
        pos = self.proyectos.index(p) + 1
        hitos = "".join(
            f'<li class="{"si" if etapa_alcanzada(p.etapa, k) else "no"}"><span class="check" aria-hidden="true">'
            f'{"✓" if etapa_alcanzada(p.etapa, k) else ""}</span>{esc(n)}<small>{pts} %</small></li>'
            for k, n, pts, _ in m.ETAPAS)
        contacto = []
        if p.x:
            contacto.append(f'<a href="https://x.com/{esc(p.x)}" rel="noopener nofollow">@{esc(p.x)} en X</a>')
        if p.discord:
            contacto.append(f"Discord: <b>{esc(p.discord)}</b>")
        equipo = ", ".join(esc(e) for e in p.equipo) or "—"
        bloqueos = ""
        if p.ultimo and p.ultimo.funciona:
            bloqueos += ('<h2 class="sub-h2">Qué funciona</h2><ul class="lista-ok">'
                         + "".join(f"<li>{esc(b)}</li>" for b in p.ultimo.funciona) + "</ul>")
        if p.ultimo and p.ultimo.bloqueos:
            bloqueos += ('<h2 class="sub-h2">Qué lo bloquea</h2><ul class="lista-ko">'
                        + "".join(f"<li>{esc(b)}</li>" for b in p.ultimo.bloqueos) + "</ul>")
        bitacora = "".join(self._avance_li(p, a, root, con_proyecto=False) for a in reversed(p.avances))
        if not bitacora:
            bitacora = '<li class="sin"><p>Todavía no hay avances publicados.</p></li>'
        cuerpo = f"""
<section class="ficha-cab">
  <a class="volver" href="{root}index.html#ranking">← Ranking</a>
  <p class="antetitulo"><span>#{pos} del ranking</span>{pais(p.pais)}<span>{esc(m.ENFOQUES[p.enfoque])}</span></p>
  <h1>{esc(p.nombre)}</h1>
  <p class="entradilla">{esc(p.descripcion)}</p>
  <div class="ficha-resumen tarjeta">
    <div class="grande"><b>{pct_txt(p.progreso)}<small>%</small></b><span>puntuación</span>{barra_pista(p.progreso, "pequena")}</div>
    <div><b>{fps_txt(p.fps)}</b><span>FPS medios</span></div>
    <div><b><span class="fase etapa-{esc(p.etapa)}">{esc(m.ETAPA_NOMBRE[p.etapa])}</span></b><span>etapa</span></div>
    <div>{sello(p.verificacion)}<span>actualizado {esc(hace(p.actualizado, self.hoy))}</span></div>
  </div>
</section>
<section class="bloque dos-col">
  <div class="tarjeta">
    <h2>Hasta dónde llega</h2>
    <ul class="hitos">{hitos}</ul>
    <h2 class="sub-h2">Pasado Jugable</h2>
    {self._barras_html(p.ultimo)}
    {bloqueos}
  </div>
  <div class="tarjeta">
    <h2>Evolución</h2>
    {self._grafica(p)}
  </div>
</section>
<section class="bloque dos-col ancha-izq">
  <div class="tarjeta">
    <h2>Bitácora</h2>
    <ol class="linea">{bitacora}</ol>
  </div>
  <aside class="tarjeta datos-ficha">
    <h2>Datos</h2>
    <dl>
      <dt>Equipo</dt><dd>{equipo}</dd>
      <dt>País</dt><dd>{esc(m.PAISES[p.pais])}</dd>
      <dt>En HispaPort desde</dt><dd>{esc(fecha_corta(p.alta))}</dd>
      <dt>Avances publicados</dt><dd>{len(p.avances)}</dd>
      <dt>ID del proyecto</dt><dd><code>{esc(p.id)}</code></dd>
      {f'<dt>Contacto</dt><dd>{"<br>".join(contacto)}</dd>' if contacto else ""}
    </dl>
    <button class="boton boton-principal" type="button" data-proximamente aria-haspopup="dialog">¿Eres del equipo? Publica un avance</button>
  </aside>
</section>"""
        return self.pagina(f"{p.nombre} · HispaPort",
                           f"{p.nombre} ({m.PAISES[p.pais]}): {pct_txt(p.progreso)} / 100 en HispaPort.",
                           cuerpo, root, "ficha")

    def _grafica(self, p: m.Proyecto) -> str:
        pts = p.avances
        if len(pts) < 2:
            return '<p class="nota">La gráfica aparece a partir del segundo avance.</p>'
        w, h, pad = 320, 150, 14
        x0, x1 = pts[0].fecha.toordinal(), pts[-1].fecha.toordinal()
        span = max(1, x1 - x0)
        fps_max = max([a.fps or 0 for a in pts] + [30])

        def xy(a: m.Avance, valor: float, maximo: float) -> str:
            x = pad + (a.fecha.toordinal() - x0) / span * (w - 2 * pad)
            y = h - pad - valor / maximo * (h - 2 * pad)
            return f"{x:.1f},{y:.1f}"

        prog = " ".join(xy(a, a.progreso, 100) for a in pts)
        fps = " ".join(xy(a, a.fps, fps_max) for a in pts if a.fps is not None)
        puntos = "".join(f'<circle class="p-prog" cx="{xy(a, a.progreso, 100).split(",")[0]}" '
                         f'cy="{xy(a, a.progreso, 100).split(",")[1]}" r="3"/>' for a in pts)
        return f"""
<svg class="grafica" viewBox="0 0 {w} {h}" role="img" aria-label="Progreso y FPS a lo largo del tiempo">
  <line class="eje" x1="{pad}" y1="{h - pad}" x2="{w - pad}" y2="{h - pad}"/>
  <line class="eje guia" x1="{pad}" y1="{pad}" x2="{w - pad}" y2="{pad}"/>
  <polyline class="l-prog" points="{prog}"/>
  {f'<polyline class="l-fps" points="{fps}"/>' if fps.count(",") >= 2 else ""}
  {puntos}
</svg>
<p class="leyenda"><span class="ley-prog">Puntuación (0-100)</span><span class="ley-fps">FPS (0-{fps_max:g})</span>
<span>{esc(fecha_corta(pts[0].fecha))} → {esc(fecha_corta(pts[-1].fecha))}</span></p>"""

    # ------------------------------------------------------------ participar
    def participar(self) -> str:
        root = ""
        etapas = "".join(f"<tr><td><b>{esc(n)}</b><small>{esc(d)}</small></td><td>{pts}</td></tr>"
                         for _, n, pts, d in m.ETAPAS)
        barras = []
        for k, n, mx, d in m.BARRAS:
            niveles = (" → ".join(m.NIVELES[k].values()) if k in m.NIVELES
                       else f"{m.FPS_REFERENCIA} FPS o más = puntuación completa.")
            barras.append(f'<li><p><b>{esc(n)}</b><span>{pct_txt(mx)} pts</span></p>'
                          f'<p>{esc(d)}</p><p class="niveles-txt">{esc(niveles)}</p></li>')
        sin_repo = "" if self.repo else (
            '<p class="nota">Los formularios se activan cuando la web esté publicada en GitHub.</p>')
        cuerpo = f"""
<section class="ficha-cab">
  <p class="antetitulo"><span>Para equipos</span></p>
  <h1>Enseña tu progreso</h1>
  <p class="entradilla">Si estás portando GTA VI a PC desde España o Latinoamérica, HispaPort es tu escaparate: una ficha con tu progreso, tu bitácora de avances y tu puesto en el ranking hispano.</p>
</section>
<section class="bloque dos-col" id="formularios">
  <div class="tarjeta paso-grande">
    <span class="num">1</span>
    <h2>Registra el proyecto</h2>
    <p>Nombre, país, enfoque técnico y equipo. Necesitas una cuenta de GitHub, que es la que podrá publicar avances (puedes añadir coautores).</p>
    <button class="boton boton-principal" type="button" data-proximamente aria-haspopup="dialog">Registrar proyecto</button>
  </div>
  <div class="tarjeta paso-grande">
    <span class="num">2</span>
    <h2>Publica avances</h2>
    <p>Cada vez que consigas algo: hasta dónde llega, historia, gráficos, estabilidad, FPS y tu equipo de pruebas. Adjunta evidencia para que salga como «Evidencia revisada».</p>
    <button class="boton" type="button" data-proximamente aria-haspopup="dialog">Publicar avance</button>
  </div>
</section>
{sin_repo}
<section class="bloque dos-col">
  <div class="tarjeta" id="puntuacion">
    <h2>Cómo se puntúa (0-100)</h2>
    <div class="tramo"><span class="tramo-num">0–50</span><div>
      <h3>Llegar a jugable: una escalera</h3>
      <p>Cuenta la etapa más alta que alcanza tu último avance.</p>
      <table class="tabla"><thead><tr><th>Etapa</th><th>Puntos</th></tr></thead><tbody>{etapas}</tbody></table>
    </div></div>
    <div class="tramo"><span class="tramo-num">50–100</span><div>
      <h3>Jugar bien: cuatro barras</h3>
      <p>Pasado «Jugable», los últimos 50 puntos salen de cuatro barras en paralelo. Historia, gráficos y estabilidad siguen los niveles escritos.</p>
      <ul class="barras-expl">{"".join(barras)}</ul>
    </div></div>
    <p class="nota">A igual puntuación, va antes quien está mejor verificado, luego quien tiene más FPS y luego quien ha actualizado más recientemente.</p>
  </div>
  <div class="tarjeta">
    <h2>Niveles de verificación</h2>
    <ul class="niveles">
      <li>{sello("verificado")}<p>Un moderador lo ha comprobado en directo o con una prueba que no se puede montar.</p></li>
      <li>{sello("revisado")}<p>El equipo aportó un vídeo o captura propia y la moderación lo ha revisado.</p></li>
      <li>{sello("autodeclarado")}<p>El dato lo da el equipo sin pruebas. Tómalo con cautela.</p></li>
    </ul>
    <h2>Normas</h2>
    <ul class="normas">
      <li>Nada de enlaces de descarga, ejecutables ni archivos del juego. Ni en la web ni en los issues.</li>
      <li>La evidencia es para moderación: la web no la enlaza.</li>
      <li>Datos falsos o inflados = proyecto retirado del ranking.</li>
      <li>Solo los autores registrados pueden publicar avances de su proyecto.</li>
    </ul>
  </div>
</section>"""
        return self.pagina("Participar · HispaPort",
                           "Registra tu port de GTA VI y publica tus avances en el ranking hispano.",
                           cuerpo, root, "participar")

    def no_encontrada(self) -> str:
        cuerpo = """
<section class="ficha-cab"><h1>Aquí no hay nada</h1>
<p class="entradilla">Esta página no existe o el proyecto se ha retirado.</p>
<a class="boton boton-principal" href="index.html">Volver al ranking</a></section>"""
        return self.pagina("Página no encontrada · HispaPort", "Página no encontrada.", cuerpo, "", "")

    # ------------------------------------------------------------ datos y RSS
    def json_publico(self) -> str:
        datos = {
            "generado": self.hoy.isoformat(),
            "proyectos": [
                {"posicion": i + 1, "id": p.id, "nombre": p.nombre, "pais": p.pais, "enfoque": p.enfoque,
                 "etapa": p.etapa, "puntuacion": p.progreso, "fps": p.fps, "verificacion": p.verificacion,
                 "barras": {k: pts for k, _, pts, _, _ in p.ultimo.barras()} if p.ultimo else {},
                 "actualizado": p.actualizado.isoformat(), "avances": len(p.avances)}
                for i, p in enumerate(self.proyectos)
            ],
        }
        return json.dumps(datos, ensure_ascii=False, indent=2) + "\n"

    def rss(self) -> str:
        base = (self.cfg.get("url") or "").rstrip("/") + "/"
        avances = sorted(((p, a) for p in self.proyectos for a in p.avances),
                         key=lambda t: (t[1].fecha, t[1].issue or 0), reverse=True)[:30]
        x = lambda t: html.escape(str(t), quote=False)  # noqa: E731
        items = "".join(
            f"<item><title>{x(p.nombre)}: {x(m.ETAPA_NOMBRE[a.etapa])}, {pct_txt(a.progreso)} / 100"
            f"{f', {fps_txt(a.fps)} FPS' if a.fps is not None else ''}</title>"
            f"<link>{x(base)}proyecto/{x(p.id)}.html</link>"
            f"<guid isPermaLink=\"false\">hispaport-{x(p.id)}-{a.fecha.isoformat()}-{a.issue or 0}</guid>"
            f"<pubDate>{format_datetime(datetime(a.fecha.year, a.fecha.month, a.fecha.day, 12, tzinfo=timezone.utc))}</pubDate>"
            f"<description>{x(a.nota)} ({x(m.VERIFICACION[a.verificacion])})</description></item>"
            for p, a in avances)
        return ('<?xml version="1.0" encoding="utf-8"?>\n<rss version="2.0"><channel>'
                f"<title>HispaPort · Avances</title><link>{x(base)}</link>"
                "<description>Avances de los ports de GTA VI hechos en España y Latinoamérica.</description>"
                f"<language>es</language>{items}</channel></rss>\n")
