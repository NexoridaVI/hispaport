# HispaPort

El ranking de los ports de GTA VI a PC hechos por equipos de **España y Latinoamérica**.
Web estática generada con Python 3.12 (solo biblioteca estándar) y publicada en GitHub Pages.

## Cómo muestran su progreso los equipos

1. **Registro**: el equipo abre un issue con la plantilla *Registrar proyecto* (nombre, país, enfoque,
   equipo y coautores de GitHub).
2. **Avances**: cada progreso es un issue con la plantilla *Publicar avance* (fase, qué funciona, FPS,
   hardware de pruebas y evidencia solo para moderación).
3. **Moderación**: un moderador revisa y pone la etiqueta `aprobado` (añade también `verificado` si lo
   ha comprobado en directo). La Action `ingesta.yml` valida el issue, guarda
   `content/proyectos/<id>.json`, contesta y cierra el issue, y vuelve a publicar la web.

Solo los autores registrados en la ficha pueden publicar avances de ese proyecto. Si algo no es válido,
la Action explica el motivo en el issue y le quita `aprobado` para que se pueda corregir.

**Progreso** = suma de los hitos que funcionan en el último avance (los pesos están en
`hispaport/modelo.py` y suman 100). A igual progreso, el orden es: mejor verificación → más FPS → más reciente.

## Uso local

```
python -I build.py --demo        # con proyectos de ejemplo (aviso visible en la web)
python -I build.py               # solo datos reales
python -I -m unittest discover -s tests
python -I tools/plantillas.py    # tras cambiar hispaport/formularios.py
```

Vista previa: configuración `hispaport` de `.claude/launch.json` (puerto 8791).

## Puesta en marcha en GitHub

1. Crear el repositorio y subir `main`.
2. *Settings → Pages → Source*: **GitHub Actions**.
3. Crear las etiquetas `aprobado`, `verificado`, `alta-proyecto` y `avance`.
4. *Settings → Secrets and variables → Actions → Variables*: `HISPAPORT_URL` = URL pública con `/` final.
5. Rellenar `repo`, `url` y `discord` en `content/site.json`.

## Normas de contenido

- La web nunca enlaza descargas, repos de ports, ejecutables ni archivos del juego.
- Los textos de los formularios no admiten enlaces; la evidencia es solo para moderación.
- Sin estilos ni scripts en línea (CSP `'self'`); todo texto de terceros se escapa.
- `content/demo/` solo se usa con `--demo` y cada ficha lleva `"demo": true`.
