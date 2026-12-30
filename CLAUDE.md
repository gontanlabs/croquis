# Croquis — ficha del proyecto

Producto para estudios de arquitectura e interiorismo (C-010): el **estado actual de una vivienda** con planos
verídicos y exactos (plantas, alzados y secciones en **DXF y PDF**, en la plantilla de cada estudio). En la visita, una
**app para iPhone Pro o iPad Pro**: escaneo con LiDAR (RoomPlan) y medidas guiadas con láser hasta **±5 mm**; en el
estudio, un **panel web** con la plantilla y los planos. Android, fuera (sin LiDAR ni RoomPlan). Primer cliente: VLANC.

<!-- sistema: inicio · igual en todos los repos de Gontan Labs; se cambia con herramientas/plantilla/linea_sistema.py -->
**Forma parte de un sistema mayor.** Este repo es una pieza del laboratorio Gontan Labs: dos equipos (portátil y
sobremesa, mismas rutas, sincronizados con Syncthing), varias sesiones de Claude a la vez y un panel que las lanza.
Al empezar, la sesión recibe en qué equipo corre: lo que abra (ventanas, navegador, portapapeles) pasa en ese equipo, y
Jose puede estar escribiendo desde otro. Un dueño por repo: no se cambia un repo donde vive otra sesión, y lo que haya
que pedirle va por el buzón (`C:/Users/jgont/lab/herramientas/organizacion/buzon.py`), nunca copiando y pegando. Normas:
`C:\Users\jgont\GontanLabs\CLAUDE.md` › «Varias sesiones a la vez»; mapa de las piezas: `docs/organizacion/SISTEMA.md`
de la raíz. En el ROADMAP, cada fase y tarea lleva su marca: ✅ hecho, 🔄 en marcha, ⏳ por hacer (las lee la pestaña
«Plan» del panel). No se para sin motivo: solo si hace falta Jose; si no, se sigue con el «Siguiente paso».
<!-- sistema: fin -->

**Proyecto para VLANC desarrollado en Gontan Labs** (L-024 del ecosistema, C-002): es una herramienta del estudio, se
desarrolla aquí «al menos en inicio» y se traspasa a VLANC cuando toque. Sus horas cuentan para VLANC (Ampolleta:
«Herramientas internas · Desarrollo»). Reglas comunes en `../../CLAUDE.md`.

**Idioma: SIEMPRE castellano**: respuestas, documentación, commits, textos de la app.

## Para que el traspaso a VLANC sea limpio

- **Nombre neutro:** ni «gontanlabs» ni «vlanc» en el código, en el identificador de la app ni en los textos.
- La app de iPad se compila con Expo (EAS, en la nube, sin Mac); cuenta de desarrollador de Apple cuando haga falta.
- **Sin datos de clientes de VLANC en el repo:** las pruebas, con viviendas propias o medidas inventadas.
- Git con la identidad de Gontan Labs, como todo el laboratorio. Al traspasar se decide si se reescribe la autoría.
- En el portfolio de gontanlabs.com, solo con el visto bueno de VLANC.

## Cómo funciona (idea de partida, ver `docs/ROADMAP.md`)

- **Modelo interno en 3D desde el primer día:** paredes con su altura y grosor, huecos con antepecho y dintel, falsos
  techos y vigas. Plantas, alzados y secciones son vistas de ese modelo; el 3D sale casi solo.
- **Cada medida guarda su origen y su margen** (cámara, cinta, láser tecleado, láser por Bluetooth). Cada usuario mide
  como pueda (C-005).
- **Ajuste de toda la casa**, como el de los topógrafos: las medidas fiables pesan más; paredes que no van a 90°,
  grosores de muro y habitaciones que encajan entre sí por las puertas.
- **La app dice qué medir después** y el plano marca qué cotas cumplen ya los ±5 mm y cuáles son estimadas.

## Cómo se trabaja aquí (piloto del método, L-030 y L-031)

- **Una tarea, una sesión**, abierta en esta carpeta. Al empezar, el commit de inicio va a la bitácora; al terminar,
  el subagente `revisor` revisa `git diff <inicio>..HEAD` en contexto limpio y se arregla solo lo aceptado.
- **Paso a paso:** un paso, `python scripts/comprobar.py`, commit. El pre-commit lanza `--rapido` (1–2 s: tests, ruff,
  compilación, documentos y que no haya datos de clientes en git) y la CI de GitHub, todo más gitleaks. En rojo no se
  guarda ni se da nada por terminado.
- **Tarea grande:** antes de programar, `docs/specs/<tarea>.md` aprobado por Jose.
- Comprobaciones propias: `PROPIAS` en `scripts/comprobar.py`; dependencias de la CI en `requirements-ci.txt`.

## Trampas

- **Los datos del banco no viajan:** `levantamientos/arkitscenes/` está fuera de Syncthing (`.stignore` de la raíz).
  Si faltan en un equipo, `python banco/descargar.py 11` baja otra vez las mismas once casas (más `metadata.csv` y
  `mapping.csv`: `prototipo/banco/README.md`). La copia del autónomo tampoco los tiene.
- **La plantilla y la configuración del estudio viven fuera del repo** (`~/.croquis/estudio.json`): sin ellas no salen
  las láminas completas; los tests no las necesitan.
- **Lo que hace el autónomo queda en su copia** (`C:/GontanLabs-tareas/copias/croquis`, rama `auto/<tarea>`), no en
  este repo: se trae con `git fetch <copia> auto/<tarea>` y `cherry-pick`, y se pasa `comprobar.py` a mano (el
  `cherry-pick` no lanza el pre-commit).
- **Piezas sueltas no son avance:** una función del banco cuenta cuando está conectada a `paso3.py` o `todo.py` y
  ha cambiado el porcentaje medido.

## Documentos

`docs/ROADMAP.md` (estado, plan, por decidir, pendiente de Jose), `docs/DECISIONES.md` (con la frase de Jose),
`docs/BITACORA.md` (una entrada por sesión).
