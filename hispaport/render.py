"""HTML de HispaPort. Todo texto de terceros pasa por esc(). Sin estilos ni scripts en línea
(la CSP solo permite 'self'), así que las barras y gráficas son SVG con atributos."""
from __future__ import annotations

import html
import json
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
</body>
</html>
"""

    # ------------------------------------------------------------ portada
    def portada(self) -> str:
        ps = self.proyectos
        con_avance = [p for p in ps if p.avances]
        semana = self.hoy - timedelta(days=7)
        avances = sorted(((p, a) for p in ps for a in p.avances), key=lambda t: (t[1].fecha, t[1].issue or 0),
                         reverse=True)
        n_semana = sum(1 for _, a in avances if a.fecha > semana)
        paises = Counter(p.pais for p in ps)
        mejor_fps = max((p.fps for p in con_avance if p.fps is not None), default=None)
        root = ""

        hero = f"""
<section class="hero">
  <p class="antetitulo"><span>España</span><span>Latinoamérica</span><span>GTA VI en PC</span></p>
  <h1>Los ports de GTA VI<br><span class="degradado">hechos en español</span></h1>
  <p class="entradilla">El ranking de los equipos hispanohablantes que intentan llevar GTA VI a PC. Cada equipo publica sus avances y la comunidad sigue su progreso semana a semana.</p>
  <div class="cifras">
    <div><b>{len(ps)}</b><span>proyectos</span></div>
    <div><b>{len(paises)}</b><span>países</span></div>
    <div><b>{n_semana}</b><span>avances esta semana</span></div>
    <div><b>{fps_txt(mejor_fps)}</b><span>mejor FPS</span></div>
  </div>
  <div class="acciones">
    <a class="boton boton-principal" href="{self.form_url('alta-proyecto', root)}" rel="noopener">Registrar mi proyecto</a>
    <a class="boton" href="{self.form_url('avance', root)}" rel="noopener">Publicar un avance</a>
  </div>
</section>"""

        if ps:
            filtros = '<button type="button" class="chip" data-filtro="" aria-pressed="true">Todos</button>' + "".join(
                f'<button type="button" class="chip" data-filtro="{esc(c)}" aria-pressed="false">'
                f'{esc(c)} <small>{n}</small></button>' for c, n in paises.most_common())
            filas = "".join(self._fila(i + 1, p) for i, p in enumerate(ps))
            ranking = f"""
<section class="bloque" id="ranking">
  <div class="bloque-cab">
    <h2>Ranking hispano</h2>
    <p>Ordenado por progreso real (hitos conseguidos). <a href="participar.html#puntuacion">¿Cómo se calcula?</a></p>
  </div>
  <div class="filtros" role="group" aria-label="Filtrar por país">{filtros}</div>
  <ol class="ranking">{filas}</ol>
  <p class="vacio-filtro" hidden>No hay proyectos de ese país todavía.</p>
</section>"""
        else:
            ranking = f"""
<section class="bloque" id="ranking">
  <div class="tarjeta vacio">
    <h2>Aún no hay proyectos</h2>
    <p>¿Estás portando GTA VI desde España o Latinoamérica? Registra tu proyecto y sé el primero del ranking.</p>
    <a class="boton boton-principal" href="{self.form_url('alta-proyecto', root)}" rel="noopener">Registrar mi proyecto</a>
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

        cuerpo = hero + ranking + bloque_avances + bloque_paises + self._antiestafas()
        return self.pagina("HispaPort · Ports de GTA VI hechos en España y Latinoamérica",
                           "Ranking y avances de los ports de GTA VI a PC hechos por equipos de España y Latinoamérica.",
                           cuerpo, root, "ranking")

    def _fila(self, pos: int, p: m.Proyecto) -> str:
        top = " top" if pos <= 3 and p.progreso > 0 else ""
        return f"""
<li class="fila{top}" data-pais="{esc(p.pais)}">
  <span class="pos">{pos}</span>
  <a class="fila-nombre" href="proyecto/{esc(p.id)}.html"><b>{esc(p.nombre)}</b><small>{esc(m.ENFOQUES[p.enfoque])}</small></a>
  <span class="fila-progreso">{barra(p.progreso)}<b>{p.progreso}<small> %</small></b></span>
  <span class="fila-fps"><b>{fps_txt(p.fps)}</b><small>FPS</small></span>
  <span class="fila-meta">
    <span class="fila-pais">{pais(p.pais)}</span>
    <span class="fila-fase"><span class="fase fase-{esc(p.fase)}">{esc(m.FASES[p.fase])}</span></span>
    <span class="fila-verif">{sello(p.verificacion)}<small>{esc(hace(p.actualizado, self.hoy))}</small></span>
  </span>
</li>"""

    def _avance_li(self, p: m.Proyecto, a: m.Avance, root: str, con_proyecto: bool) -> str:
        cab = (f'<a href="{root}proyecto/{esc(p.id)}.html"><b>{esc(p.nombre)}</b></a> {pais(p.pais, False)}'
               if con_proyecto else f"<b>{esc(m.FASES[a.fase])}</b>")
        datos = [f"{a.progreso} %"]
        if a.fps is not None:
            datos.append(f"{fps_txt(a.fps)} FPS")
        if con_proyecto:
            datos.append(esc(m.FASES[a.fase]))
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
        conseguidos = set(p.ultimo.hitos) if p.ultimo else set()
        hitos = "".join(
            f'<li class="{"si" if k in conseguidos else "no"}"><span class="check" aria-hidden="true">'
            f'{"✓" if k in conseguidos else ""}</span>{esc(t)}<small>+{peso}</small></li>'
            for k, t, peso in m.HITOS)
        contacto = []
        if p.x:
            contacto.append(f'<a href="https://x.com/{esc(p.x)}" rel="noopener nofollow">@{esc(p.x)} en X</a>')
        if p.discord:
            contacto.append(f"Discord: <b>{esc(p.discord)}</b>")
        equipo = ", ".join(esc(e) for e in p.equipo) or "—"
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
    <div class="grande"><b>{p.progreso}<small>%</small></b><span>progreso</span>{barra(p.progreso)}</div>
    <div><b>{fps_txt(p.fps)}</b><span>FPS medios</span></div>
    <div><b><span class="fase fase-{esc(p.fase)}">{esc(m.FASES[p.fase])}</span></b><span>fase</span></div>
    <div>{sello(p.verificacion)}<span>actualizado {esc(hace(p.actualizado, self.hoy))}</span></div>
  </div>
</section>
<section class="bloque dos-col">
  <div class="tarjeta">
    <h2>Qué funciona</h2>
    <ul class="hitos">{hitos}</ul>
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
    <a class="boton boton-principal" href="{esc(self.form_url('avance', root, p.id))}" rel="noopener">¿Eres del equipo? Publica un avance</a>
  </aside>
</section>"""
        return self.pagina(f"{p.nombre} · HispaPort",
                           f"{p.nombre} ({m.PAISES[p.pais]}): {p.progreso} % de progreso en HispaPort.",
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
<p class="leyenda"><span class="ley-prog">Progreso (0-100 %)</span><span class="ley-fps">FPS (0-{fps_max:g})</span>
<span>{esc(fecha_corta(pts[0].fecha))} → {esc(fecha_corta(pts[-1].fecha))}</span></p>"""

    # ------------------------------------------------------------ participar
    def participar(self) -> str:
        root = ""
        puntos = "".join(f"<tr><td>{esc(t)}</td><td>+{peso}</td></tr>" for _, t, peso in m.HITOS)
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
    <a class="boton boton-principal" href="{self.form_url('alta-proyecto', root)}" rel="noopener">Registrar proyecto</a>
  </div>
  <div class="tarjeta paso-grande">
    <span class="num">2</span>
    <h2>Publica avances</h2>
    <p>Cada vez que consigas algo: marca qué funciona, la fase, los FPS y tu equipo de pruebas. Adjunta evidencia para que salga como «Evidencia revisada».</p>
    <a class="boton" href="{self.form_url('avance', root)}" rel="noopener">Publicar avance</a>
  </div>
</section>
{sin_repo}
<section class="bloque dos-col">
  <div class="tarjeta" id="puntuacion">
    <h2>Cómo se calcula el progreso</h2>
    <p>Es la suma de los hitos que funcionan en tu último avance. Nada de porcentajes inventados: o funciona o no.</p>
    <table class="tabla"><thead><tr><th>Hito</th><th>Puntos</th></tr></thead><tbody>{puntos}</tbody>
    <tfoot><tr><td>Total</td><td>100</td></tr></tfoot></table>
    <p class="nota">A igual progreso, va antes quien está mejor verificado, luego quien tiene más FPS y luego quien ha actualizado más recientemente.</p>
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
                 "fase": p.fase, "progreso": p.progreso, "fps": p.fps, "verificacion": p.verificacion,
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
            f"<item><title>{x(p.nombre)}: {x(m.FASES[a.fase])}, {a.progreso} %"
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
