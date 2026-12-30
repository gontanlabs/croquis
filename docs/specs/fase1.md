# Especificación: fase 1 de punta a punta (escaneo + láser → láminas)

- **Fecha y commit de inicio:** 2026-12-30 · `ec1835d` (la revisión compara desde aquí: `git diff ec1835d..HEAD`).
- **Aprobado por:** jefe del equipo, 2026-12-30, «se construye: el problema viene con su ejemplo, el apetito es fijo y lo
  que queda fuera está dicho; dos recortes para que un agujero no se coma la sesión» (norma de Jose del 30-12 sobre las
  recomendadas; `CLAUDE.md` › «Tarea grande»). Leído: ficha, estante (Dar forma y apostar, Organizar el trabajo),
  aprendido; consulta: Shape Up, «Risks and Rabbit Holes», pág. 48 («all it takes is one hole in the concept to derail
  that»). Recortes:
  1. **La plantilla mínima, con tope de una hora.** Si generarla (presentaciones, ventanas, bloque del cajetín) se
     alarga, el test de las láminas se queda en `dibujar_planta` sobre un DXF en blanco y `laminas()` con plantilla pasa
     a la confirmación; el ajuste y el «≈» no se recortan, que son el valor de la tarea.
  2. **Sin medidas, lo de hoy.** Con `respuestas` vacías, el modelo es el escaneo tal cual y todas las cotas salen «≈»:
     un test lo fija, para que la casa del 21-11 no cambie sin motivo.
  «Jose lo ha probado» no frena el cierre: es la confirmación de «Pendiente de Jose».

## Problema

El banco (30-12) dice que el escaneo no da las cotas: el 53 % de las paredes a 2 cm, lejos del 95 %. Las cotas tienen
que salir del láser (arranque § 7). Hoy Croquis ya pide esas medidas (`ipad._tareas`: dos luces, altura, grosor de
tabique en cada puerta, fachada) y el servidor las guarda en `estado.json`, pero **`ipad.planos` no las usa**: dibuja
las láminas con el escaneo tal cual, y todas las cotas salen como si fueran buenas (`dibujar_planta` no marca «≈»
cuando la planta viene de RoomPlan). Ejemplo: el comedor del 21-11 sale con el largo del iPad, 18 cm fuera.

## Apetito

Una sesión (unas 4 horas de trabajo). Si se pasa, se para y se vuelve a dar forma.

## Solución, a grandes rasgos

1. **Ajuste por ejes con las medidas del láser** (`prototipo/fase1.py`, `ajustar(r, respuestas)`). Tras
   `roomplan.importar`, las paredes ya están a escuadra: cada pared vertical tiene su x y cada horizontal su y. Las
   paredes alineadas (a menos de `ALINEADAS`) son una sola incógnita. Por cada eje, mínimos cuadrados lineales:
   - lo que dice el escaneo, cada línea en su sitio, con σ = 3 cm (banco);
   - cada luz del láser, entre las dos líneas que corta su segmento, descontando medio tabique o nada en fachada
     (la misma convención que `_Planta`), con σ = 2 mm (GLM 40-31 tecleado, ±1,5 mm de ficha más el apoyo);
   - el grosor de tabique medido con cinta en una puerta sustituye al `TABIQUE` de 10 cm en esa pared.
   La covarianza da el margen de cada línea. Las paredes que no están a escuadra se quedan como las da el escaneo,
   con su margen de escaneo, salvo que el iPad diga que son rectas o que no existen (añadido el 30-12: `giro:<id>`,
   `roomplan._enderezar`; la recta que une dos tramos paralelos entra con el salto entre ellos como duda).
2. **El modelo con lo ajustado**: `roomplan.importar` acepta `ajuste=` (las coordenadas nuevas de cada línea y los
   grosores) y construye la `_Planta` con ellas; la altura medida sustituye a la del escaneo en su estancia.
3. **Cada cota dice si cumple**: la planta expone `margen(a, b)` (95 %, de la covarianza); `dibujar_planta` escribe
   «≈» delante de las cotas con margen de más de 5 mm (C-015), como ya hace con las viviendas medidas a mano.
4. **Conectado**: `ipad.planos` pasa `estado['respuestas']` por `fase1.ajustar` antes de `laminas()`. Y
   `python fase1.py <room.json> <respuestas.json> <salida.dxf>` hace lo mismo desde la consola (con `--pdf`, además
   los PDF de EA.01–EA.04 con `imprimir.py` si hay AutoCAD en el equipo).
5. **Test** (`tests/test_fase1.py`, sin datos de nadie): un piso inventado de tres estancias (salón 5,00 × 4,00,
   dormitorio 3,00 × 4,00, baño 2,00 × 1,80; tabique con puerta y fachada con ventana) escrito como un `room.json` de
   RoomPlan con errores de escaneo de 1 a 4 cm en las paredes, y las medidas del láser de la verdad. Una plantilla
   mínima generada en el test (cuatro presentaciones con su ventana, las capas de `estudio.ejemplo.json` y el bloque
   del cajetín) en `tmp_path`, para no depender de la plantilla del estudio.

## Límites y lo que queda fuera

- Fuera: paredes en diagonal de verdad (se quedan como el escaneo, marcadas «≈»); huecos y pilares con la nube
  (`roomplan.py nube=`, no fiable); elegir secciones y alzados solos (C-007, sigue `prueba_roomplan.elegir`); el PDF
  sin AutoCAD (fase 5); la app (fase 2).
- La plantilla real del estudio no está en el sobremesa: la prueba con ella y la casa del 21-11, como confirmación
  cuando esté (y la prueba en casa de Jose, en «Pendiente de Jose»).

## Riesgos

- **Una luz que corta una línea equivocada** (la del armario, un saliente): se verá en el test con el baño pegado al
  dormitorio; se elige la línea más cercana a la que da el escaneo, y si la luz no cuadra a más de 3σ, sale en
  `sospechosas` («vuelve a medirla»), como en `vivienda.py`.
- **Tabiques de grosor desconocido**: si no se mide, 10 cm con σ = 2 cm, y la cota de la estancia de al lado lo lleva
  en su margen (saldrá «≈»); no se esconde.

## Terminado cuando

- [x] `python scripts/comprobar.py` en verde y la CI en verde.
- [x] En el test, cada luz del modelo ajustado queda a ±1 mm de la del láser y cada pared con las dos luces medidas a
      ±5 mm de la verdad; las cotas de las paredes sin medir llevan «≈» y las medidas no.
- [x] En el test, `laminas()` con la plantilla mínima saca un DXF con las cuatro láminas (distribución, cotas, alzado
      y sección), que `ezdxf` abre y audita sin errores, y el cuadro de superficies con las áreas del modelo ajustado.
- [x] `ipad.planos` usa las respuestas guardadas (test con un `estado.json` inventado).
- [x] Con la casa del 21-11 y unas medidas inventadas, `fase1.py` saca el DXF sin errores en el sobremesa (sin
      plantilla real, con la mínima): comprobación a mano, apuntada en la bitácora.
- [x] Revisión del `revisor` sin hallazgos de corrección abiertos.
- [ ] Jose lo ha probado y dado por bueno: queda como la confirmación en su casa («Pendiente de Jose»).
