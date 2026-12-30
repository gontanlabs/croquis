# Arranque de Croquis (retroactivo, 30-12)

**Aprobado por:** jefe del equipo, 2026-12-30, «cumple los seis puntos; añadida la prueba de si compensa al estudio, que faltaba».

_Leído: ficha, estante (Organizar el trabajo; Dar forma y apostar), aprendido; consultas: `preguntar` «criterio de
aceptación y primera prueba barata» (Lean Startup, pág. 173; PMBOK, 5.5.2.1), cita comprobada. Hecho por: Claude con el
método del jefe del equipo._

Croquis nació el 21-11, antes de la plantilla. Esta página no cambia nada de lo decidido: lo junta en un sitio (auditoría
de lab del 30-12, cro 4 y P6). Las decisiones, con la frase de Jose, siguen en `docs/DECISIONES.md`.

## 1. Objetivo

El estado actual de una vivienda en planos verídicos y exactos, en la plantilla de cada estudio. Jose (C-010): «un
sistema o app lo mas sencillo e integrado posible que vender». Precisión del plano, ±5 mm (C-004), y «lo mas
automatico y sencillo posible» para quien mide (C-014).
Resultado que daría por bueno: un piso medido en una visita, con plantas, alzados interiores y secciones en DXF y PDF,
dentro de la plantilla de VLANC, con las cotas que cumplen los ±5 mm marcadas.

## 2. Qué entrega y a quién

A estudios de arquitectura e interiorismo; primer cliente, VLANC (C-002, C-010). Una app de iPhone o iPad Pro (escaneo
con LiDAR y medidas guiadas) y un panel web donde el estudio sube su plantilla y descarga los planos. Mientras dure
C-009, para uso de Jose.

## 3. Listón

- Cada paso del diseño pasa su número en el banco de pruebas antes del siguiente (`docs/DISENO.md`, C-013): paso 3,
  caras de pared a 2 cm o menos en el 95 % de las paredes; huecos y pilares, el 95 %.
- El plano final, ±5 mm en las cotas que dan las medidas (C-004); qué se promete en la casa entera, por decidir con Jose
  con la cifra del banco (ROADMAP › «Por decidir»).
- Láminas en la plantilla del estudio que AutoCAD imprime con sus plumillas, revisadas una a una (bitácora del 21-11).
- No se enseña fuera nada que no pase el banco; en el portfolio, solo con permiso de VLANC.

**Se comprueba con:** `python scripts/comprobar.py`, entrada «listón» de `PROPIAS` (vivienda inventada a ±5 mm por
estancia, cuadro de superficies contra el polígono y cara de pared sin reflejos). El 95 % del paso 3, con
`python banco/todo.py --informe` desde `prototipo/`: no cabe en `PROPIAS` porque necesita los 5,5 GB del banco, fuera
del repo; se pasa a mano y la cifra va al ROADMAP. Las láminas, revisadas una a una en AutoCAD (lo juzga el crítico
contra la plantilla del estudio).

## 4. Qué necesita

| Qué | ¿Lo hay? | Quién lo consigue |
|---|---|---|
| Libros y capítulos leídos | No hacen falta para lo técnico; para la venta, sí (posicionamiento, C-010) | La Biblioteca, cuando toque vender |
| Herramientas y datos | Banco ARKitScenes (público, no comercial); iPad de Jose; plantilla del estudio fuera del repo | El chat; la plantilla, el estudio |
| Papeles del equipo | Ingeniería (ajuste, banco), cliente (qué precisión pide un estudio) | El chat, con el skill `equipo` |

## 5. Cómo lo hace un profesional

Como un topógrafo: forma rápida (escaneo), medidas fiables donde importan (láser), ajuste de toda la red con pesos y
comprobación con una referencia. Fases: banco con referencia (pasa sus números) → fase 1 sin app propia (escaneo de
otra app y medidas tecleadas) → app propia → panel web → piloto en VLANC → venta (ROADMAP › «Plan»).

## 6. Quién decide qué

- **Jose:** qué se promete al cliente (precisión, formatos), precio y venta, el traspaso a VLANC y lo que sale fuera.
- **Equipo:** cómo se vende y qué pide un estudio (cliente, negocio).
- **Claude:** lo técnico (algoritmos, librerías, orden, pruebas, números internos del banco).

## 7. Lo menos seguro

Que el escaneo dé la cara real de cada pared (paso 3): el 22-11 salía entre el 33 y el 78 % a 2 cm. La prueba que va a
por ello es el banco con las once casas y las mejoras conectadas (sesgo y reflejos, 30-12). Si no llega, se dice antes
de seguir, y las cotas las da el láser (2 medidas por estancia, viable el 24-11).

Lo segundo menos seguro: que compense al estudio frente a medir con cinta y láser como hoy (la «hipótesis del valor»
de *El método Lean Startup*, pág. 173). Su prueba barata, los tiempos de un levantamiento real de Jose con y sin
Croquis («Pendiente de Jose», confirmación en su casa).
