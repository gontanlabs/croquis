# Especificación: panel web del estudio (fase 4 del plan)

- **Fecha y commit de inicio:** 2026-12-30 · `094c46e` (la revisión compara desde aquí: `git diff 094c46e..HEAD`).
- **Aprobado por:** jefe del equipo, 2026-12-30, «se construye ya: es barato y se deshace solo; lo que da el valor es
  la revisión de la plantilla» (norma de Jose del 30-12 sobre las recomendadas; `CLAUDE.md` › «Tarea grande»). Leído:
  ficha, estante (Dar forma y apostar, Producto y resultados), aprendido; consulta: Shape Up, «Map The Scopes»,
  pág. 126 («Mark nice-to-haves with ~»). Sin usuario de un estudio delante, pero construir es una sesión y
  reversible (estante: «empieza ya si probar es barato y reversible»). Orden:
  1. **Imprescindible, primero:** `panel.py` con la lectura y revisión de la plantilla y la subida que no pisa lo
     anterior, con sus tests; es lo que hoy obliga a hacerlo a mano en cada equipo.
  2. **Imprescindible, después:** lista de viviendas, sacar planos y descargas (piezas que ya existen, solo se
     conectan); la página, al final, y la prueba real con el navegador.
  3. **~ Si sobra tiempo:** el cajetín editable (punto 4) y el zip con todo. Si no da tiempo, quedan fuera y se
     apuntan en el ROADMAP.

## Problema

Hoy, para que un estudio saque sus planos, alguien tiene que copiar a mano su plantilla y su `.ctb` en
`~/.croquis/`, escribir `estudio.json` con los nombres exactos de sus capas, estilos, presentaciones y cajetín, y
abrir las carpetas de `levantamientos/` para encontrar los PDF. Si un nombre no coincide con la plantilla, no se sabe
hasta que falla `planos.laminas` con un `KeyError` o sale una lámina sin cotas. Ejemplo: en este sobremesa no hay
`~/.croquis/` y ningún escaneo del iPad puede dar planos; en VLANC habría que hacerlo a mano en cada equipo.

Desde el 30-12 los PDF salen sin AutoCAD, así que el servidor ya puede dar DXF y PDF solo.

## Apetito

Una sesión. Si a mitad no se sube la plantilla mínima por el panel y salen de ella los planos de un escaneo, se para
y se vuelve a dar forma.

## Solución, a grandes rasgos

Una página nueva del servidor que ya hay (`prototipo/servidor.py`, `/panel`), con su lógica en `prototipo/panel.py`
(probada sin navegador). Tres partes:

1. **El estudio** (imprescindible): subir la plantilla (`.dxf`) y las plumillas (`.ctb`). El panel lee de la
   plantilla sus capas, estilos de cota y de texto, presentaciones y bloques con atributos, y enseña cada nombre de
   `estudio.json` con un desplegable que solo ofrece lo que existe en ella; lo que falta sale en rojo («la capa
   «Muros» no está en la plantilla»). Al guardar se escriben `plantilla.dxf`, `plumillas.ctb` y `estudio.json` en la
   carpeta del estudio (`~/.croquis/`; en una sola función para que mañana sea una por estudio), y lo anterior se
   guarda como `.anterior`. Un `.dxf` que ezdxf no abre o un `.ctb` que no se lee no sustituye a nada.
   Si no hay `estudio.json`, se parte de `estudio.ejemplo.json`.
2. **Las viviendas** (imprescindible): la lista de escaneos del iPad (`levantamientos/<vivienda>/ipad/<id>/`) con su
   nombre, fecha, medidas hechas de las pedidas y si ya tiene planos (y de cuándo). Al abrir una: su planta (el SVG
   que ya dibuja `ipad.html`, con los datos de `ipad.vista`), las medidas sospechosas, el botón «Sacar los planos»
   (`ipad.planos`) y las descargas.
3. **Descargas** (imprescindible): el DXF y cada PDF (~ y un zip con todo). Solo ficheros de dentro de `levantamientos/`
   (la comprobación que ya hace `/planos/`).
4. **Si sobra tiempo:** el cajetín de cada vivienda (promotor, referencia, dirección) editable antes de sacar los
   planos, en `estado.json`.

## Límites y lo que queda fuera

- Un estudio por servidor; cuentas, usuarios y contraseñas, fuera (el servidor sigue en `127.0.0.1`, o en la red de
  casa con `--red`). Publicarlo en internet sale fuera y cuesta dinero: es de Jose, en otra tarea.
- Plantillas en DXF: un DWG pide un conversor (ODA File Converter u otro); el estudio la guarda como DXF desde
  AutoCAD. Se dice en la página.
- Ni la plantilla ni el `.ctb` del estudio entran en el repo; los tests usan la plantilla mínima
  (`plantilla_minima.crear`) y una tabla hecha con `ezdxf.addons.acadctb.new_ctb()`.
- Sin tocar las láminas ni el ajuste: lo que se descarga es lo que ya sale de `ipad.planos`.
- La app de captura del iPad (`ipad.html`) no cambia.

## Riesgos

- **Plantillas grandes** (la de VLANC puede pasar de 10 MB): la subida va a disco a trozos, como el zip del escaneo,
  con un tope de 100 MB; se prueba con una plantilla mínima inflada.
- **Nombres con tildes y espacios** en capas y presentaciones («Estado actual - Distribución»): el test usa uno.
- **Sacar los planos tarda** (unos 5 s por casa): el botón avisa mientras y no se pulsa dos veces.

## Terminado cuando

Fuera, apuntado en el ROADMAP: el cajetín editable (punto 4). El zip con todo sí se hizo.


- [x] `python scripts/comprobar.py` en verde y la CI en verde (`ec7ee2e`, `b83005c`).
- [x] Test: subir la plantilla mínima y una tabla de plumillas por la API deja `estudio.json` apuntando a ellas y la
      revisión de la plantilla sin faltas; con una capa renombrada en la plantilla, la falta sale con su nombre.
- [x] Test: un `.dxf` roto o un `.ctb` roto devuelven un error en castellano y la configuración anterior sigue igual.
- [x] Test: la lista de viviendas, con un escaneo de prueba en una carpeta temporal, da su nombre, sus medidas
      hechas de las pedidas y, tras sacar los planos, su DXF y sus PDF; una descarga con `..` en la ruta da 404.
- [x] Prueba real: servidor en marcha en el sobremesa; desde el navegador, subir la plantilla mínima, sacar los
      planos de `mi-casa` y descargar el DXF y un PDF (y el zip, si se hace), y que abran. Captura en `docs/capturas/`
      (`panel-*.png`, con el piso inventado: el repo es público).
- [x] Revisión sin hallazgos de corrección abiertos (revisor: 5 menores, arreglados en `b83005c`).
- [ ] Jose lo ha probado y dado por bueno (va con la confirmación en casa de «Pendiente de Jose»).
