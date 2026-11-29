"""Pruebas sin red: modelo, lectura de issues, ingesta y generación de la web."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import build  # noqa: E402
from hispaport import formularios as f  # noqa: E402
from hispaport import modelo as m  # noqa: E402
from hispaport.render import Sitio  # noqa: E402
from tools import ingesta  # noqa: E402

HOY = date(2026, 11, 29)


def cuerpo(campos: list[f.Campo], valores: dict[str, str]) -> str:
    """Reproduce el Markdown que GitHub genera a partir de un formulario de issue."""
    partes = []
    for c in campos:
        v = valores.get(c.id, "")
        if c.tipo == "checkboxes":
            elegidos = valores.get(c.id, [])
            v = "\n".join(f"- [{'X' if o in elegidos else ' '}] {o}" for o in c.opciones)
        partes.append(f"### {c.etiqueta}\n\n{v or f.SIN_RESPUESTA}")
    return "\n\n".join(partes)


ALTA_OK = {
    "nombre": "Proyecto Vicecity", "pais": "México", "enfoque": "Recompilación estática",
    "descripcion": "Recompilamos el ejecutable.", "equipo": "Ana, Txema", "coautores": "@colega-1, colega-1",
    "discord": "vicecity.dev", "x": "@vicecity_mx", "normas": f.NORMAS,
}
AVANCE_OK = {
    "proyecto": "proyecto-vicecity", "etapa": "Jugable", "historia": "Primeras misiones",
    "graficos": "Iluminado, pero faltan efectos importantes", "estabilidad": "Aguanta sesiones cortas",
    "fps": "18", "nota": "Ya carga el mundo.", "gpu": "RTX 4070", "evidencia": "vídeo para mods",
    "normas": f.NORMAS,
}


def evento(numero: int, autor: str, etiquetas: list[str], body: str) -> dict:
    return {"issue": {"number": numero, "user": {"login": autor}, "created_at": "2026-11-29T10:00:00Z",
                      "labels": [{"name": e} for e in etiquetas], "body": body}}


class Modelo(unittest.TestCase):
    def test_puntuacion_suma_100(self):
        self.assertEqual(m.ETAPAS[-1][2] + sum(mx for _, _, mx, _ in m.BARRAS), 100)
        tope = m.avance_desde_dict({"fecha": "2026-11-21", "etapa": "jugable", "nota": "n", "fps": 60,
                                    "historia": "completo", "graficos": "igual", "estabilidad": "estable"})
        self.assertEqual(tope.progreso, 100)

    def test_barras_solo_cuentan_desde_jugable(self):
        base = {"fecha": "2026-11-21", "nota": "n", "fps": 30, "historia": "completo",
                "graficos": "igual", "estabilidad": "estable"}
        self.assertEqual(m.avance_desde_dict({**base, "etapa": "mundo"}).progreso, 40)
        self.assertEqual(m.avance_desde_dict({**base, "etapa": "jugable"}).progreso, 100)

    def test_ejemplo_de_la_tabla(self):
        # Jugable (50) + primeras misiones 2/6·17,5 + iluminado 2/4·12,5 + 18/30·10 + sesiones cortas 2/4·10
        a = m.avance_desde_dict({"fecha": "2026-11-21", "etapa": "jugable", "nota": "n", "fps": 18,
                                 "historia": "primeras", "graficos": "iluminado", "estabilidad": "cortas"})
        self.assertEqual(a.progreso, 73.1)
        self.assertEqual({k: pts for k, _, pts, _, _ in a.barras()},
                         {"historia": 5.83, "graficos": 6.25, "rendimiento": 6.0, "estabilidad": 5.0})
        with self.assertRaises(m.DatoInvalido):
            m.avance_desde_dict({"fecha": "2026-11-21", "etapa": "jugable", "nota": "n", "historia": "inventado"})

    def test_fps(self):
        self.assertEqual(m.leer_fps("17,5"), 17.5)
        self.assertEqual(m.leer_fps("24 fps"), 24.0)
        self.assertIsNone(m.leer_fps(""))
        for malo in ("mucho", "-3", "9999", True):
            with self.assertRaises(m.DatoInvalido):
                m.leer_fps(malo)

    def test_id(self):
        self.assertEqual(m.crear_id("Proyecto Ñandú: Edición 2"), "proyecto-nandu-edicion-2")
        with self.assertRaises(m.DatoInvalido):
            m.crear_id("¡¡!!")

    def test_rechaza_enlaces_en_texto(self):
        for t in ("descarga en https://mega.nz/x", "mira www.algo.com"):
            with self.assertRaises(m.DatoInvalido):
                m.limpiar_texto(t, "nota", 500)

    def test_x_acepta_url_y_arroba(self):
        self.assertEqual(m.limpiar_x("https://x.com/mi_port"), "mi_port")
        self.assertEqual(m.limpiar_x("@mi_port"), "mi_port")
        with self.assertRaises(m.DatoInvalido):
            m.limpiar_x("no vale/espacios")

    def test_ranking(self):
        def p(pid, etapa, fps, verif="autodeclarado"):
            return m.proyecto_desde_dict({
                "id": pid, "nombre": pid, "pais": "ES", "enfoque": "otro", "descripcion": "x",
                "alta": "2026-11-20", "autores_github": ["a"],
                "avances": [{"fecha": "2026-11-21", "etapa": etapa, "nota": "n",
                             "fps": fps, "verificacion": verif}]})
        orden = m.ranking([p("c", "exe", 50), p("a", "menu", 5), p("b", "menu", 5, "verificado")])
        self.assertEqual([x.id for x in orden], ["b", "a", "c"])

    def test_demo_valido(self):
        demos = m.cargar_proyectos(RAIZ / "content" / "demo")
        self.assertTrue(demos)
        self.assertTrue(all(d.demo for d in demos), "los proyectos de content/demo deben llevar demo: true")


class Formularios(unittest.TestCase):
    def test_plantillas_al_dia(self):
        for clave in f.FORMULARIOS:
            ruta = RAIZ / ".github" / "ISSUE_TEMPLATE" / f"{clave}.yml"
            self.assertEqual(ruta.read_text(encoding="utf-8"), f.plantilla_yaml(clave),
                             f"{ruta.name} desfasada: ejecuta python -I tools/plantillas.py")

    def test_alta(self):
        p = f.alta_desde_issue(cuerpo(f.ALTA, ALTA_OK), "Autora", 3, HOY)
        self.assertEqual((p.id, p.pais, p.enfoque), ("proyecto-vicecity", "MX", "recompilacion"))
        self.assertEqual(p.autores_github, ["Autora", "colega-1"])
        self.assertEqual((p.x, p.discord, p.equipo), ("vicecity_mx", "vicecity.dev", ["Ana", "Txema"]))

    def test_alta_sin_normas(self):
        with self.assertRaises(m.DatoInvalido):
            f.alta_desde_issue(cuerpo(f.ALTA, {**ALTA_OK, "normas": f.NORMAS[:1]}), "a", 1, HOY)

    def test_alta_pais_inventado(self):
        with self.assertRaises(m.DatoInvalido):
            f.alta_desde_issue(cuerpo(f.ALTA, {**ALTA_OK, "pais": "Atlántida"}), "a", 1, HOY)

    def test_avance_y_verificacion(self):
        pid, a = f.avance_desde_issue(cuerpo(f.AVANCE, AVANCE_OK), 5, HOY, verificado=False)
        self.assertEqual((pid, a.etapa, a.historia, a.fps, a.progreso, a.verificacion),
                         ("proyecto-vicecity", "jugable", "primeras", 18.0, 73.1, "revisado"))
        _, a2 = f.avance_desde_issue(cuerpo(f.AVANCE, {**AVANCE_OK, "evidencia": ""}), 5, HOY, False)
        self.assertEqual(a2.verificacion, "autodeclarado")
        _, a3 = f.avance_desde_issue(cuerpo(f.AVANCE, AVANCE_OK), 5, HOY, verificado=True)
        self.assertEqual(a3.verificacion, "verificado")

    def test_avance_sin_barras(self):
        sin = {**AVANCE_OK, "etapa": "Menú principal", "historia": "", "graficos": "", "estabilidad": ""}
        _, a = f.avance_desde_issue(cuerpo(f.AVANCE, sin), 5, HOY, False)
        self.assertEqual((a.etapa, a.historia, a.progreso), ("menu", "inicio", 30))

    def test_bloqueos(self):
        _, a = f.avance_desde_issue(cuerpo(f.AVANCE, {**AVANCE_OK, "bloqueos": "- Sin audio\n\n• Tirones"}), 5, HOY, False)
        self.assertEqual(a.bloqueos, ["Sin audio", "Tirones"])
        with self.assertRaises(m.DatoInvalido):
            f.avance_desde_issue(cuerpo(f.AVANCE, {**AVANCE_OK, "bloqueos": "\n".join("abcdef")}), 5, HOY, False)
        with self.assertRaises(m.DatoInvalido):
            f.avance_desde_issue(cuerpo(f.AVANCE, {**AVANCE_OK, "bloqueos": "baja en mega.nz https://x"}), 5, HOY, False)

    def test_encabezado_inyectado_no_cambia_campos_anteriores(self):
        # Un «### País» escrito en la descripción no puede cambiar el país (va antes en el formulario).
        trampa = {**ALTA_OK, "descripcion": "Hola\n\n### País\n\nEspaña"}
        p = f.alta_desde_issue(cuerpo(f.ALTA, trampa), "a", 1, HOY)
        self.assertEqual(p.pais, "MX")


class Ingesta(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_flujo_completo(self):
        ok, msg = ingesta.procesar(evento(3, "Autora", ["alta-proyecto", "aprobado"], cuerpo(f.ALTA, ALTA_OK)), self.dir)
        self.assertTrue(ok, msg)
        self.assertIn("proyecto-vicecity", msg)
        # duplicado
        ok, _ = ingesta.procesar(evento(4, "Otra", ["alta-proyecto", "aprobado"], cuerpo(f.ALTA, ALTA_OK)), self.dir)
        self.assertFalse(ok)
        # avance de un coautor (sin distinguir mayúsculas)
        ok, msg = ingesta.procesar(evento(5, "Colega-1", ["avance", "aprobado"], cuerpo(f.AVANCE, AVANCE_OK)), self.dir)
        self.assertTrue(ok, msg)
        # el mismo issue dos veces
        ok, _ = ingesta.procesar(evento(5, "Colega-1", ["avance", "aprobado"], cuerpo(f.AVANCE, AVANCE_OK)), self.dir)
        self.assertFalse(ok)
        p = m.cargar_proyectos(self.dir)[0]
        self.assertEqual((len(p.avances), p.progreso, p.fps), (1, 73.1, 18.0))

    def test_avance_de_un_extrano(self):
        ingesta.procesar(evento(3, "Autora", ["alta-proyecto"], cuerpo(f.ALTA, ALTA_OK)), self.dir)
        ok, msg = ingesta.procesar(evento(9, "intruso", ["avance"], cuerpo(f.AVANCE, AVANCE_OK)), self.dir)
        self.assertFalse(ok)
        self.assertIn("no figura como autor", msg)
        self.assertEqual(m.cargar_proyectos(self.dir)[0].avances, [])

    def test_avance_de_proyecto_inexistente(self):
        ok, _ = ingesta.procesar(evento(9, "a", ["avance"], cuerpo(f.AVANCE, AVANCE_OK)), self.dir)
        self.assertFalse(ok)

    def test_issue_sin_tipo(self):
        ok, _ = ingesta.procesar(evento(9, "a", ["aprobado"], "hola"), self.dir)
        self.assertFalse(ok)


class Web(unittest.TestCase):
    def test_build_demo(self):
        with tempfile.TemporaryDirectory() as t:
            salida = Path(t) / "_site"
            sitio = build.construir(salida, demo=True, hoy=HOY)
            index = (salida / "index.html").read_text(encoding="utf-8")
            self.assertIn("datos de ejemplo", index)
            for p in sitio.proyectos:
                self.assertTrue((salida / "proyecto" / f"{p.id}.html").exists())
            datos = json.loads((salida / "data" / "proyectos.json").read_text(encoding="utf-8"))
            self.assertEqual(datos["proyectos"][0]["posicion"], 1)
            self.assertIn("<rss", (salida / "feed.xml").read_text(encoding="utf-8"))
            self.assertNotIn("style=", index, "la CSP no permite estilos en línea")
            # Se niega a borrar una carpeta que no creó él.
            ajena = Path(t) / "ajena"
            ajena.mkdir()
            with self.assertRaises(SystemExit):
                build.preparar_salida(ajena)

    def test_build_real_sin_demo(self):
        with tempfile.TemporaryDirectory() as t:
            build.construir(Path(t) / "_site", demo=False, hoy=HOY)
            index = (Path(t) / "_site" / "index.html").read_text(encoding="utf-8")
            self.assertNotIn("Demo Alfa", index)

    def test_escapa_html(self):
        p = m.proyecto_desde_dict({
            "id": "malo", "nombre": "<script>alert(1)</script>", "pais": "ES", "enfoque": "otro",
            "descripcion": "\"><img src=x onerror=alert(1)>", "alta": "2026-11-20", "autores_github": ["a"],
            "avances": [{"fecha": "2026-11-21", "etapa": "exe", "nota": "<b>hola</b>",
                         "funciona": ["<script>x</script>"], "bloqueos": ["<i>roto</i>"]}]})
        s = Sitio({"repo": "a/b"}, [p], HOY)
        for pagina in (s.portada(), s.ficha(p)):
            self.assertNotIn("<script>alert", pagina)
            self.assertNotIn("<img src=x", pagina)
            self.assertNotIn("<b>hola</b>", pagina)
            self.assertNotIn("<i>roto</i>", pagina)
            self.assertNotIn("<script>x", pagina)

    def test_panel_vacio_y_con_lider(self):
        vacio = Sitio({"repo": "a/b"}, [], HOY).portada()
        self.assertIn("Todavía no hay líder", vacio)
        self.assertNotIn('class="tp', vacio, "sin proyectos no hay tarjetas")
        demos = m.cargar_proyectos(RAIZ / "content" / "demo")
        s = Sitio({"repo": "a/b"}, demos, HOY)
        html_ = s.portada()
        lider = s.proyectos[0]
        self.assertIn('<span class="degradado">73,1</span>', html_)
        self.assertEqual(lider.progreso, 73.1)
        self.assertIn("avatar x-", html_)
        self.assertIn("Qué lo bloquea", html_)
        self.assertEqual(html_.count('<li class="tp'), len(demos))

    def test_serie_lider_no_baja_si_nadie_empeora(self):
        demos = m.cargar_proyectos(RAIZ / "content" / "demo")
        serie = Sitio({}, demos, HOY)._serie_lider()
        self.assertEqual(serie[-1][0], HOY)
        valores = [v for _, v in serie]
        self.assertEqual(valores, sorted(valores))
        self.assertEqual(valores[-1], max(p.progreso for p in demos))

    def test_enlace_formulario_con_proyecto(self):
        s = Sitio({"repo": "HispaPort/hispaport"}, [], HOY)
        url = s.form_url("avance", "", "mi-port")
        self.assertTrue(url.startswith("https://github.com/HispaPort/hispaport/issues/new?template=avance.yml"))
        self.assertIn("proyecto=mi-port", url)


if __name__ == "__main__":
    unittest.main()
