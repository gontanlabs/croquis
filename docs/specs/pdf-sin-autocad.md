# Especificación: PDF sin AutoCAD (fase 5 del plan)

- **Fecha y commit de inicio:** 2026-12-31 · `d7ab2a4` (la revisión compara desde aquí: `git diff d7ab2a4..HEAD`).
- **Aprobado por:** jefe del equipo, 2026-12-31, «se construye, con lo imprescindible separado de lo deseable» (norma
  de Jose del 30-12 sobre las recomendadas; `CLAUDE.md` › «Tarea grande»). Leído: ficha, estante (Organizar el trabajo,
  Dar forma y apostar), aprendido; consultas: Shape Up, «Decide When to Stop», pág. 146 («The must-haves are captured
  as tasks on the scope»), y *Essential Scrum*, definición de terminado, pág. 450. Orden:
  1. **Imprescindible:** encaje en el papel (punto 2), plumillas del `.ctb` también en cp1252 (punto 3, con la ruta de
     la configuración) y sus tests; después, la comparación con AutoCAD en la casa del 21-11.
  2. **Si sobra tiempo:** buscar el `.ctb` por el `plot_style_name` de la presentación y las fuentes SHX (punto 4). No
     se pueden probar sin la plantilla real; si no da tiempo, quedan fuera y se apuntan.
  3. **El listón** (95 % de solape con 2 px a 100 ppp, 0,5 mm) se queda; si no se cumple, se mira hoja a hoja por qué y
     no se baja sin decirlo. ezdxf pasa a ser el motor por defecto solo cuando lo cumple; hasta entonces, AutoCAD si
     está instalado, y ezdxf si no.

## Problema

Las láminas en PDF salen hoy de la consola de AutoCAD (`prototipo/imprimir.py`, `accoreconsole.exe`): solo hay
AutoCAD en el portátil y en el sobremesa de Jose, con su licencia. El panel web del estudio (fase 4) tiene que dar los
PDF desde un servidor, y un estudio que no tenga AutoCAD tampoco los podría sacar. Ejemplo: la casa del 21-11 da seis
hojas en unos 40 s de AutoCAD; fuera de estos dos equipos, ninguna.

Prueba rápida del 31-12 (`ezdxf` 1.4.5 con su salida a PDF por PyMuPDF y la tabla de plumillas del estudio,
`C:\Users\jgont\VLANC\FORMATO\20200916_VIVE VLANC.ctb`): la hoja de secciones sale en 0,5 s, con las mismas líneas,
tramas y textos que la de AutoCAD (170 trazos frente a 166). Dos diferencias: el dibujo sale desplazado en el papel
(no respeta el origen ni el área de impresión de la presentación) y los textos del cajetín salen en gris. Además, ezdxf
no lee ese `.ctb` tal cual: su descripción lleva una tilde en cp1252 y ezdxf la lee como UTF-8.

## Apetito

Una sesión. Si a mitad no salen las hojas de la casa del 21-11 encajadas en el papel, se para y se vuelve a dar forma.

## Solución, a grandes rasgos

1. **`imprimir.imprimir(dxf, laminas, motor=...)`:** `'ezdxf'` por defecto; `'autocad'`, el de hoy, se queda para
   comparar. Mismo nombre de fichero por hoja (`<dxf>-<lámina>.pdf`), así `fase1`, `ipad` y `prueba_roomplan` no
   cambian.
2. **Cada hoja, como la imprime AutoCAD:** tamaño de papel, área y origen de impresión de la presentación (lo que
   guarda la plantilla en su LAYOUT: `paper_width`, `plot_origin`, márgenes, ventana o «presentación»), a escala 1:1
   en milímetros. Las ventanas (VIEWPORT) con sus capas congeladas (`_descongelar` las toca).
3. **Plumillas del estudio:** el `.ctb` que diga la configuración (`~/.croquis/estudio.json` › `plumillas`; si no
   hay, la que nombre la presentación en su `plot_style_name`, buscada en la carpeta de la plantilla). Se lee con
   ezdxf; si falla por la codificación, se descomprime y se lee en cp1252. Grosor y color de cada línea, los del
   `.ctb` por su color ACI (`docs/PLUMILLAS.md`).
4. **Textos:** las fuentes de los estilos de la plantilla; si es SHX y no está, la TTF más parecida, con aviso.

## Límites y lo que queda fuera

- Solo presentaciones con ventanas rectangulares (las de la plantilla). Ventanas recortadas por polilínea, fuera.
- Plumillas por nombre (`.stb`), fuera: el estudio usa `.ctb`.
- Sin cambiar el DXF: lo que se imprime es lo que ya se guarda.
- Ni el `.ctb` ni la plantilla del estudio entran en el repo; los tests usan una tabla hecha con
  `ezdxf.addons.acadctb.new_ctb()` y la plantilla mínima.

## Riesgos

- **Fuentes SHX** de la plantilla real (no está en el sobremesa; la mínima usa TTF): se sabrá al imprimir con la
  plantilla real; mientras, aviso y TTF.
- **Capas congeladas por ventana:** si ezdxf no las respeta, se verían capas de otra lámina. Se mira en la primera
  hoja de la casa (la distribución oculta las cotas).
- **Diferencias finas** con AutoCAD (remates de línea, tramas sólidas, texto de cotas): se miden comparando las dos
  imágenes, no a ojo.

## Terminado cuando

- [ ] `python scripts/comprobar.py` en verde y la CI en verde.
- [ ] Test con la plantilla mínima y una tabla de plumillas inventada: una hoja por lámina, del tamaño de su papel
      (A3, 420 × 297 mm ± 1 mm), y una línea de color ACI 7 sale con el grosor y el color de la tabla (leído del PDF
      con PyMuPDF).
- [ ] Test: el `.ctb` con texto en cp1252 se lee.
- [ ] Casa del 21-11, las seis hojas con `motor='ezdxf'` y con `'autocad'`, pasadas a PNG a 100 ppp: el dibujo de
      ezdxf cae sobre el de AutoCAD (lo negro de una, dilatado 2 píxeles, cubre al menos el 95 % de lo negro de la
      otra, en los dos sentidos), y mirado hoja a hoja.
- [ ] Sin AutoCAD instalado (`ACCORECONSOLE` apuntando a nada), `fase1.main --plantilla-minima` saca los PDF.
- [ ] Revisión sin hallazgos de corrección abiertos.
- [ ] Jose lo ha probado y dado por bueno (va con la confirmación en casa de «Pendiente de Jose»).
