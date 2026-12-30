# Especificación: secciones y alzados elegidos solos (C-007, C-006)

- **Fecha y commit de inicio:** 2026-12-30 · `a58cc48` (la revisión compara desde aquí: `git diff a58cc48..HEAD`).
- **Aprobado por:** jefe del equipo, 2026-12-30, «se construye, por orden de valor: la cobertura es lo imprescindible;
  copiar láminas, solo si la casa del 21-11 no cabe» (norma de Jose del 30-12 sobre las recomendadas; `CLAUDE.md` ›
  «Tarea grande»). Leído: ficha, estante (Dar forma y apostar, Organizar el trabajo), aprendido; consulta: Shape Up,
  «Decide When to Stop», pág. 146 («The must-haves are captured as tasks on the scope») y «Risks and Rabbit Holes»,
  pág. 48. Orden:
  1. **Imprescindible:** `pendientes`, `elegir` por cobertura y la cota de altura de la puerta en la sección (puntos 1
     y 2), con sus tests. Es lo que pide C-007.
  2. **Después:** varias vistas en la lámina de siempre (punto 3) y el PDF mirado.
  3. **Si hace falta:** copiar la presentación (punto 4) solo si en la casa del 21-11 o en el piso de `test_fase1` no
     caben; si caben, va a la confirmación con un aviso «no cabe» en `fase1.main` para casas más grandes. Es el
     agujero más probable (ezdxf y AutoCAD), y no debe comerse lo de arriba.

## Problema

Jose pidió secciones «las suficientes para que se entienda todo y no se queden medidas por obtener» (C-007) y alzados
interiores siempre (C-006). Hoy `prueba_roomplan.elegir` saca **una** sección (la línea que corta más estancias y
ventanas) y **un** alzado (la pared con ventana más larga del salón). En la casa del 21-11, con el láser y las paredes
torcidas contestadas: la sección corta 5 de las 8 estancias, 1 de las 7 puertas y 3 de las 5 ventanas. El salón y los
dormitorios no tienen su altura acotada en ninguna vista salvo el alzado del salón, y 6 puertas no tienen la suya en
ningún sitio. El estudio tendría que volver a la casa a medirlas.

## Apetito

Una sesión. Si a mitad no está la elección con su test, se para y se vuelve a dar forma.

## Solución, a grandes rasgos

1. **«Ninguna medida por obtener», comprobable.** Cada cosa con altura tiene que salir acotada en alguna vista: la
   altura de cada estancia (sección que la corta o alzado suyo), el antepecho y el dintel de cada ventana (sección que
   la corta o alzado de su pared) y la altura de cada puerta (alzado de su pared o sección que la corta; la sección pasa
   a acotar también la altura de la puerta que corta, que hoy solo dibuja). Una función `pendientes(pl, vistas)` dice
   lo que no sale en ninguna; el test exige que quede vacía.
2. **Elegir, por cobertura.** `elegir(pl)` devuelve listas: primero una sección longitudinal y una transversal (las
   dos con la mejor línea de hoy, una en cada dirección), después más secciones mientras alguna estancia siga sin
   cortar (la línea que corta más estancias pendientes), con tope de 4. Alzados: uno por cocina y por cada baño o aseo
   (la pared con más huecos, la más larga si empatan), después la pared que cubre más puertas y ventanas pendientes,
   hasta que no quede nada. Una puerta se cubre desde cualquiera de sus dos lados.
3. **Varias vistas por lámina.** A 1/50 la ventana de la lámina (38 × 22 cm en la plantilla mínima) deja unos 19 × 11 m
   de modelo: caben dos o tres secciones una sobre otra y varios alzados en filas. Se colocan en el modelo dentro del
   encuadre de su lámina, cada una con su título debajo («Sección A-A'», «Sección B-B'», «Alzado interior cocina 1»), y
   la planta marca cada línea de sección con su letra.
4. **Si no caben, otra lámina.** Se copia la presentación (EA.03 → EA.03.2) con su ventana, rótulo y cajetín, y se
   imprime con las demás.

## Límites y lo que queda fuera

- Alzados exteriores (C-006: solo unifamiliares; Croquis no sabe aún si lo es).
- Vigas y escalones: el modelo no los tiene todavía (`huecos:<estancia>` solo dice sí o no); el aviso «lo que ninguna
  sección explica» (`docs/PLANTILLA.md`) queda para cuando estén.
- Las secciones van rectas y a escuadra con la casa; nada de secciones quebradas.
- La colocación de cotas dentro de secciones y alzados no se rehace (la que no se pisa es la de la planta).

## Riesgos

- **Copiar una presentación con ezdxf** (ventana, capas congeladas, configuración de impresión, bloque del cajetín con
  atributos): puede salir mal en AutoCAD aunque el DXF se lea. Se prueba lo primero, con el PDF de AutoCAD 2026 del
  sobremesa. **Recorte:** si en una hora no imprime bien, las vistas que no caben se encogen a 1/75 en la misma lámina
  con un aviso, y la copia de láminas pasa a la confirmación.
- **Demasiados alzados en una casa grande:** el tope lo pone la cobertura (solo se añade una pared si cubre algo
  pendiente), no un número; se mide en la casa del 21-11 y en el piso de `test_fase1`.

## Terminado cuando

- [x] `python scripts/comprobar.py` en verde y la CI en verde.
- [x] En la casa del 21-11 y en el piso de `test_fase1`, `pendientes` vacío: cada estancia, puerta y ventana con sus
      alturas acotadas en alguna vista (test en el piso, con más puertas y ventanas; la casa, a mano el 31-12: sus
      datos están fuera de git). Y lo que cubre cada vista sale de verdad en su dibujo (test).
- [x] Al menos una sección en cada dirección; ninguna vista se monta sobre otra en el modelo (test).
- [x] PDF de la casa del 21-11 mirado en PNG: todas las vistas dentro de su lámina, con su título, y las letras de las
      secciones en la planta (31-12: 3 secciones y 7 alzados en seis hojas).
- [x] Revisión sin hallazgos de corrección abiertos (revisor del 30-12, arreglado en `2c19a62`).
- [ ] Jose lo ha probado y dado por bueno (va con la confirmación en casa de «Pendiente de Jose»).
