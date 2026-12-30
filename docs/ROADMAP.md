# Roadmap — Croquis

Última actualización: 2026-12-30 (auditoría de lab: el veredicto sale del banco sin esperar a la casa de Jose, y el «Por decidir» técnico, decidido; antes, 2026-12-29).

## Estado

**Objetivo y medida:** lo que quiere Jose, «un sistema o app lo mas sencillo e integrado posible que vender» (C-010),
con planos a ±5 mm (C-004). Va bien si el banco de once casas deja el **95 % de las paredes a 2 cm o menos** en el paso 3
(hoy, 53 % con el sesgo corregido, once casas, 30-12). **Revisión: 10-02-2027** (un ciclo de seis semanas desde el 30-12). Si
para entonces no llega, las cotas pasan al láser (2 medidas por estancia, viable el 24-11) y el equipo (negocio) le
lleva a Jose «seguir, cambiar o cerrar» con los datos. Número y fecha, del jefe del equipo como recomendada (lab, id
20261230-155319-466f41).

2026-11-21: proyecto creado; idea, salidas, precisión y reglas del traspaso a VLANC, decididas (`docs/DECISIONES.md`).
**Prueba A hecha con una estancia inventada** (`prototipo/`, en Python): salón en L con paredes fuera de escuadra; con
las seis paredes y cuatro medidas que pide Croquis, el plano cierra a ±4,4 mm y el error real máximo es de 4,1 mm;
detecta una medida mal tecleada; la lámina EA.02 sale dentro de la plantilla del estudio y AutoCAD la imprime con sus
plumillas (`prototipo/README.md`).
**Vivienda completa** (`prototipo/vivienda.py`, `planos.py`): piso inventado de seis estancias; red de toda la casa
unida por las jambas de las puertas (con la jamba a escuadra, ±3 mm) y las dos caras de cada tabique paralelas (±3 mm);
con la primera vuelta del protocolo cada estancia cierra a ±4,2 mm y la casa entera a ±10,7 mm (error real 11,7 mm):
lo que queda es el grosor de los tabiques sin puerta, que no se puede medir desde dentro. Láminas EA.01 (distribución),
EA.02 (cotas), EA.03 (alzado interior) y EA.04 (sección), impresas con AutoCAD y revisadas.

**Tarde del 2026-11-21:** escaneo de la casa de Jose con el iPad (OpenPlan3D Capture) y del salón con SiteScape
(nube LiDAR); la nube se encaja con la planta y ve techo a 2,48 m, la diagonal falsa y el hueco de arriba a la derecha.
La corrección automática (`detectar.py`, cambios sin guardar en git) **no es fiable** todavía. Jose pidió parar los
parches (C-011): diseño en `docs/DISENO.md`, banco de pruebas con ARKitScenes antes de seguir.
**Noche del 2026-11-21:** banco de pruebas (`prototipo/banco/`) con diez casas de ARKitScenes y el láser Faro de
referencia. El LiDAR del iPad mide de 12 a 22 mm corto hasta 2 m en las diez (sesgo corregible); el paso 3 (cara real de
cada pared) deja entre el 33 y el 78 % de las paredes a 2 cm o menos: **no cumple** todavía.
**30-12, once casas con las mejoras conectadas:** 53 % de las paredes a 2 cm con el sesgo corregido (45 % tal cual);
**no cumple**. Las cotas, del láser (arranque § 7); el escaneo, para la forma y qué medir.

## Lo que se sabe (investigación del 2026-11-21)

- **Android no tiene LiDAR.** La profundidad de ARCore sale de la imagen: en la única prueba con cifras encontrada, error
  medio de 23–30 cm frente a LiDAR ([arXiv 2204.01693](https://arxiv.org/pdf/2204.01693)). Para medir, Google
  recomienda «Raw Depth», más precisa pero con huecos
  ([Google](https://developers.google.com/ar/develop/java/depth/raw-depth)). ARCore no trae una API que devuelva la
  habitación como modelo ([GitHub](https://github.com/google-ar/arcore-android-sdk/issues/1772)).
- **Ni el iPhone con LiDAR llega:** RoomPlan ronda los 15 cm según un desarrollador
  ([foro de Apple](https://developer.apple.com/forums/thread/712500)); falla en alturas si no se ve el techo y en
  ventanas juntas ([TU Delft, 2026](https://3d.bk.tudelft.nl/ken/files/26_giorgos.pdf)).
- **Conclusión:** la cámara da la forma (paredes, huecos, cómo se unen las habitaciones); los ±5 mm salen de las medidas.
- **Alternativa real: magicplan**, en Android, con láser por Bluetooth (Leica DISTO, Bosch GLM «C», Stabila…:
  [PrecisionLink](https://magicplan.app/blog/magicplan-launches-precisionlink)).
- **El láser de Jose, Bosch GLM 40-31** (0601075000): en su ficha oficial no aparece Bluetooth, y en Bosch los que
  conectan llevan «C» en el nombre. Sus medidas se teclean.

## Plan (C-010: producto con app para iPhone/iPad Pro y panel web)

1. ✅ Investigación de captura (`docs/INVESTIGACION-CAPTURA.md`): el móvil Android sin LiDAR no basta; el iPad Pro con
   RoomPlan sí (comedor: −5 mm de ancho; los 18 cm del largo eran un hueco que RoomPlan simplifica). Los aparatos que
   miden desde el medio de la habitación (escáneres, P2P, Matterport) y su cuenta: `docs/INVESTIGACION-MEDIDORES.md`.
2. 🔄 **Fase 1, sin app propia:** escaneo con OpenPlan3D Capture (gratis; el editor web de openPlan3D es MIT, el código de la app iOS no lo he localizado) y nube LiDAR con SiteScape (solo datos de prueba, C-012) → Croquis importa su `plan.json` →
   medidas guiadas tecleadas (el GLM 40-31 no tiene Bluetooth) con preguntas de huecos y salientes por pared → planos
   EA.01–EA.04 en la plantilla. Primera prueba: el comedor de Jose.
3. ⏳ **Fase 2, app propia de iPad/iPhone** con Expo y expo-roomplan (sin Mac): escaneo y medidas en la misma app;
   láser Bluetooth opcional.
4. ⏳ **Panel web** del estudio: subir la plantilla, ver las viviendas, descargar DXF/PDF.
5. ⏳ PDF sin AutoCAD (plumillas aplicadas por el programa).
6. ⏳ Probarlo en VLANC (primer cliente) y preparar la venta (suscripción por estudio).

Lo hecho antes (prototipo en Python, `prototipo/`): ajuste de toda la casa, láminas en la plantilla del estudio,
servidor y app web de pruebas en Android (descartada como captura).

## Por decidir

✅ **Precisión que se promete (C-015, 30-12):** ±5 mm en cada estancia, sus puertas y grosores; la casa entera con su
margen (±1 cm entre estancias separadas por un tabique sin puerta). Aplicada la recomendada por la norma de Jose del 30-12.

Técnico, decidido por el chat (30-12, «Claude, ingeniero jefe»):

- ✅ **Números de aceptación del diseño** (`docs/DISENO.md`): se quedan como están (paso 3, 2 cm o menos en el 95 % de
  las paredes; huecos y pilares, el 95 %). Son el listón interno de cada paso; Jose aprobó el método (C-013).
- ✅ **Cuadro de superficies:** Croquis lo rellena con las áreas reales de cada estancia (`prototipo/cuadro.py`,
  `planos.rellenar_cuadro`) si el estudio pone `cuadro.capa` en su configuración (tarea `0a6a0fc6` del autónomo,
  traída a `main` el 30-12). Falta probarlo con la plantilla real, que vive fuera del repo y no está en el sobremesa.
- 🔄 **Secciones y alzados** (C-007, «las suficientes»): una sección longitudinal y una transversal de la vivienda, más
  una por cada cambio de altura de techo, falso techo o viga, y un alzado interior por cada pared con huecos o
  salientes. Hoy se eligen a mano; se automatiza en la fase 1.
- ✅ **Tecnología:** la de C-010 (Expo y expo-roomplan para la app; Python con shapely y ezdxf para el ajuste y el DXF;
  el PDF, en la fase 5).
- ✅ **Identificador Android:** no aplica, Android quedó fuera (C-010).
- ✅ Plumillas (`docs/PLUMILLAS.md`) y plantilla del estudio (`docs/PLANTILLA.md`): láminas EA.01–EA.05 en A3 a 1/50,
  capas, cajetín. Propuesta de Claude: Croquis escribe dentro de una copia de la plantilla, que cada estudio carga.
- ✅ Al traspasar no se reescribe la autoría (C-016). Si sale en el portfolio, de Jose y con permiso de VLANC, cuando toque.

## Siguiente paso

**Método (piloto, 26-11):** cada tarea en su sesión abierta en esta carpeta, con `python scripts/comprobar.py` antes de cada commit y el `revisor` al terminar (ver `CLAUDE.md`).

**Veredicto del banco, once casas (30-12, `docs/DISENO.md` › Resultados):** el paso 3 no cumple ni con las mejoras:
el 53 % de las paredes a 2 cm con el sesgo corregido (45 % tal cual; 95 % pedido). Como decía el arranque (§ 7), las
cotas las da el láser (2 medidas por estancia, p95 8 mm el 24-11) y el escaneo queda para la forma, los huecos y qué
medir. **Dónde falla:** el error se reparte (paredes de 2,5 a 4 m, 71 % a 2 cm; de menos de 1,5 m, 35 %), y seis
paredes cortas cogen otra superficie siempre; afinar más el paso 3 no acerca los ±5 mm: se para aquí y se vuelve a
medir en la revisión del 10-02-2027 (`docs/DISENO.md` › «Dónde falla»).
**Siguiente: fase 1 de punta a punta sin Jose** (Plan › 2): del `plan.json` del escaneo del 21-11 y unas medidas de
láser inventadas, el modelo de la vivienda y las láminas EA.01–EA.04 en la plantilla, con un test. Spec escrita y
aprobada por el jefe del equipo (30-12, `docs/specs/fase1.md`): las medidas del láser, aplicadas al modelo con un ajuste
por ejes, y «≈» en las cotas que no cumplen. Programada y en verde (`5724ce9`); revisada dos veces y arreglada (`c69db10`, 13 tests;
con la casa del 21-11 sale el DXF). ✅ Terminada salvo la confirmación en casa.
**PDF con AutoCAD (30-12):** las cuatro láminas salen en A3 con el AutoCAD 2026 del sobremesa (`9e8da53`), con
las cotas ya con sus decimales.
**Siguiente:** que las cotas no se pisen donde se amontonan (pasillo y armario de la casa del 21-11); después,
secciones y alzados elegidos solos (C-007). La prueba en casa queda como confirmación («Pendiente de Jose»).

**Antes (26-11), veredicto de viabilidad y lista de compra:** ya no llega antes del Black Friday (Jose, 26-11, 17:15: «es de noche ya y no va a dar tiempo para mañana»); si se compra el láser, en tienda con devolución y se prueba dentro del plazo. **Kit de la prueba listo (25-11):** `prototipo/prueba_casa.py hoja` genera `prototipo/salida/prueba-casa/hoja.html` con el plano del escaneo del 21-11 (38 paredes numeradas en 7 estancias; no hace falta escanear otra vez); Jose mide cada pared y las dos luces de cada estancia con el láser, apunta «12: 3,412» y `prueba_casa.py veredicto` da, por estancia, el error del perímetro solo con el iPad y con las 2 medidas de láser. Hecho el 24-11 con el banco: viable si las cotas las da el láser (2 por estancia, p95 8 mm; ver `docs/INVESTIGACION-CAPTURA.md`). La prueba en casa de Jose pasa a confirmación, en «Pendiente de Jose».

Método del banco (Jose, C-013: «si tienes un metodo vamos con el»): `python banco/todo.py` y `--informe` desde
`prototipo/`; `--una` hace una casa por turno pesado.

## Pendiente de Jose

1. ⏳ **Confirmar en su casa** (desde 26-11; cuesta unos 30 minutos con su Bosch GLM 40-31; desde el 30-12 no frena nada): salón
   y comedor con el láser y la hoja de `prueba_casa.py hoja`, y sus tiempos de levantamiento para la cuenta de si
   compensa. La vía sin Jose ya está en marcha: el veredicto sale del banco; esto solo lo confirma. Lo junta lab con lo
   demás de Jose.

## Procesos abiertos

**Hecho desde el 22-11** (git y `docs/BITACORA.md`): viabilidad del perímetro con el banco y láseres Bluetooth (24-11);
kit de la prueba en casa y tiempos del estudio (25-11); piloto del método con comprobaciones, pre-commit y CI (26-11);
investigación de medidores (26-11); gitleaks en la comprobación y marcas ✅ 🔄 ⏳ (30-11 a 3-12); `docs/CONEXIONES.md`
(22-12); `prototipo/banco/README.md` con cómo reanudar tras cortes (28-12).

**Sigue parado:**

- ✅ **Banco de ARKitScenes, en el sobremesa (30-12):** once casas pasadas con las cuatro variantes (resumen en
  `levantamientos/arkitscenes/resumen.json`; lanzador `lanzar_banco.py`, una casa por turno pesado). Las diez casas del
  22-11 se quedaron en el portátil, fuera de Syncthing. Cómo reanudar: `prototipo/banco/README.md`.
- **Código a medias, guardado como `wip`** (`fceb2c2`): `prototipo/banco/`, `detectar.py` (`caras_de_pared`),
  `alinear.py` (`alinear_a_planta`) y `roomplan.py` (opción `nube=`, **no fiable**: no usar todavía).
- Datos del banco en `levantamientos/arkitscenes/` (unos 5,5 GB, fuera del repo): se pueden borrar y volver a bajar.
- Servidor local de Croquis: parado. El móvil de pruebas quedó con adb por wifi (`adb tcpip`); se quita solo al
  reiniciarlo.
