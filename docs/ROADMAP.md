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
2. ✅ **Fase 1, sin app propia** (falta solo la confirmación de Jose en su casa): escaneo con OpenPlan3D Capture (gratis; el editor web de openPlan3D es MIT, el código de la app iOS no lo he localizado) y nube LiDAR con SiteScape (solo datos de prueba, C-012) → Croquis importa su `plan.json` →
   medidas guiadas tecleadas (el GLM 40-31 no tiene Bluetooth) con preguntas de huecos y salientes por pared → planos
   EA.01–EA.04 en la plantilla. Primera prueba: el comedor de Jose.
3. ⏳ **Fase 2, app propia de iPad/iPhone** con Expo y expo-roomplan (sin Mac): escaneo y medidas en la misma app;
   láser Bluetooth opcional.
4. ✅ **Panel web** del estudio: subir la plantilla, ver las viviendas, descargar DXF/PDF (`docs/specs/panel-web.md`).
5. ✅ PDF sin AutoCAD (plumillas aplicadas por el programa; `docs/specs/pdf-sin-autocad.md`, 31-12).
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
  traída a `main` el 30-12); si la plantilla lo trae como tabla de AutoCAD, en la tabla (`cuadro_tabla.py`, 31-12,
  probado con la plantilla real).
- ✅ **Secciones y alzados** (C-007, «las suficientes»): elegidos solos desde el 30-12 (`prototipo/vistas.py`): una
  sección longitudinal y una transversal, más las que hagan falta para cortar cada estancia, un alzado de la cocina y
  de cada baño, alzados hasta que toda altura (estancia, puerta, ventana) salga acotada y, si algo no sale en ninguna
  pared, más secciones; lo que aun así quede se avisa. Revisado y arreglado (`2c19a62`). Vigas y escalones, cuando el
  modelo los tenga.
- ✅ **Tecnología:** la de C-010 (Expo y expo-roomplan para la app; Python con shapely y ezdxf para el ajuste y el DXF;
  el PDF, en la fase 5).
- ✅ **Identificador Android:** no aplica, Android quedó fuera (C-010).
- ✅ Plumillas (`docs/PLUMILLAS.md`) y plantilla del estudio (`docs/PLANTILLA.md`): láminas EA.01–EA.05 en A3 a 1/50,
  capas, cajetín. Propuesta de Claude: Croquis escribe dentro de una copia de la plantilla, que cada estudio carga.
- ✅ Al traspasar no se reescribe la autoría (C-016). Si sale en el portfolio, de Jose y con permiso de VLANC, cuando toque.

## Siguiente paso

**Método (piloto, 26-11):** cada tarea en su sesión abierta en esta carpeta, con `python scripts/comprobar.py` antes de
cada commit y el `revisor` al terminar (ver `CLAUDE.md`).

**Dónde está (31-12):** el escaneo no da los ±5 mm (banco de once casas, `docs/DISENO.md` › Resultados; se vuelve a
medir el 10-02-2027): las cotas las da el láser. ✅ Fase 1 de punta a punta (`docs/specs/fase1.md`) terminada salvo la
confirmación en casa: modelo ajustado con el láser, «≈» en lo que no cumple, cuatro láminas en PDF con AutoCAD 2026
del sobremesa. ✅ Cotas y nombres que no se pisan (`9a5e349`, revisor y arreglos `96ef92c`). ✅ Paredes torcidas: el iPad
pregunta si van en diagonal, rectas o no existen (`10328d3`, revisor y arreglos `8bf4006`). ✅ Secciones y
alzados elegidos solos (C-007, `7baa76d`, revisor y arreglos `2c19a62`). ✅ PDF sin AutoCAD (`3b16f73`,
revisor y arreglos `8154833`). ✅ Panel web del estudio (fase 4, `ec7ee2e`, revisor y arreglos `b83005c`); su cajetín editable (`c62a52b`, revisor y arreglos `420aaac`). ✅ Panel en la red del estudio, con llave
(`docs/specs/panel-en-red.md`, `f8f2b1b`, revisor y arreglos en el commit siguiente). ✅ Plantilla real del estudio
(`C:/Users/jgont/VLANC/FORMATO/PLANO BASE A3.dwg`, fuera del repo; DXF y configuración de prueba en
`%TEMP%/plantilla-real/`): PDF sin AutoCAD (`fb32ccd`), cuadro de superficies en su tabla (`cfd640f`), rótulos
(`a68d097`), plano de situación con las vistas dibujadas (`277c521`); revisor y arreglos `277c521` y `493c61e`.
✅ Ensayo de la visita de punta a punta con la casa del 21-11 y la plantilla real, y sus arreglos (`4df7d4e`, revisor y arreglos `815208d`); guía
del día: `docs/VISITA.md`.

**Siguiente:**
1. ⏳ La fase 6 (probarlo en VLANC) o la 2 (app propia): las dos piden a Jose («Pendiente de Jose» 2).

La prueba en casa queda como confirmación («Pendiente de Jose»); su kit, `prototipo/prueba_casa.py hoja` y
`veredicto` (bitácora del 25-11). Método del banco (C-013): `python banco/todo.py` desde `prototipo/`.

## Pendiente de Jose

1. ⏳ **Confirmar en su casa** (desde 26-11; cuesta unos 30 minutos con su Bosch GLM 40-31; desde el 30-12 no frena nada): salón
   y comedor con el láser y la hoja de `prueba_casa.py hoja`, y sus tiempos de levantamiento para la cuenta de si
   compensa. La vía sin Jose ya está en marcha: el veredicto sale del banco; esto solo lo confirma. Lo junta lab con lo
   demás de Jose. Con ella, mirar el panel web del estudio (`python prototipo/servidor.py` y `/panel`).
2. ⏳ **Fase 6 o fase 2** (desde 31-12): lo que queda sin él está hecho. Recomendada: probarlo en la próxima visita de
   VLANC con lo que ya hay (escaneo con OpenPlan3D Capture, láser tecleado, láminas en la plantilla del estudio), sin
   gastar; la app propia (fase 2, cuenta de desarrollador de Apple, 99 €/año, C-012), después. Espera su respuesta:
   es su visita y, la otra, dinero. Para la visita, ensayada y con su guía (`docs/VISITA.md`, 1-1): el iPad con
   OpenPlan3D Capture y la app de Tailscale con su cuenta; lo demás lo prepara el chat la víspera.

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
