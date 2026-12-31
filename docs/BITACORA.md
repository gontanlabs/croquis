# Bitácora — Croquis

Una entrada por sesión, la más reciente arriba.

## 2027-01-01 (madrugada) · Ensayo de la visita y su guía

- **Inicio:** `5d42384`. Buzón de lab `20270101-000837-fb7d8a` («sobra cuota… cierra lo que le falta sin el láser y
  sigue con lo siguiente»). La fase 1 ya estaba hecha salvo la confirmación de Jose; lo siguiente sin él, preparar
  la fase 6 (la recomendada).
- **Ensayo de punta a punta** (script en `%TEMP%/ensayo-visita/ensayo.py`, fuera del repo): la casa del 21-11 entera
  (zip de OpenPlan3D) → `ipad.recibir` → 37 respuestas inventadas (luces del escaneo ±4 cm, alturas, grosores) →
  `panel.sacar_planos` con la plantilla real: 8 láminas, entre 31 y 77 s (el sobremesa iba al 100 % de CPU con otras
  cosas). Miradas una a una. Salió y se arregló (`4df7d4e`): cotas de 1 cm en los alzados (puerta pegada a la
  esquina: tramos de menos de 5 cm fuera, `planos._tramos`); las tres láminas de alzados y las tres de secciones con
  el mismo número (copias numeradas EA.03.1, EA.03.2… si el estudio elige el atributo, `cajetin.campos.numero`,
  opcional en el panel; en la plantilla de VLANC, `NUM`); y las copias, al final de las pestañas (ahora detrás de la
  original).
- **Visto, se queda:** cotas como «4,4» o «3» sin ceros: es el estilo de cota de la plantilla, AutoCAD las escribe
  igual. La mitad de arriba de las láminas de alzados y secciones, vacía: la plantilla pone su rótulo en medio.
- **Guía de la visita:** `docs/VISITA.md`. Para la visita, el iPad llega al sobremesa por Tailscale (Croquis escucha
  en `0.0.0.0` con `--red`); falta abrir el puerto 8765 en el cortafuegos, solo en Tailscale (hoy no hay regla), la
  víspera.
- **Revisor** sobre `5d42384..009254f` (`prototipo` y `tests`): nada que bloquee, cuatro menores. Arreglados en
  `815208d`: el número del cajetín se puede volver a dejar sin elegir en el panel («(ninguno)»); una copia de lámina
  con el nombre en otras mayúsculas (ezdxf no las distingue) va al final en vez de fallar; el docstring de `_tramos`
  dice que un dintel menos de 5 cm por encima del techo no lleva cota; y tests de `laminas` con el número de punta a
  punta y de `panel.revisar` con el número opcional. No aceptado: que el test del orden pase sin la rama de las
  copias (sin ella falla).
- **Siguiente:** nada sin Jose; la fase 6 o la 2 («Pendiente de Jose» 2).

## 2026-12-31 (mañana, 6) · Dos tareas del autónomo, apuntadas

- **`32a8e76b`** (`87aca6c`): `prototipo/auditar_plantilla.py` lista lo que suele fallar en una plantilla DXF al
  sacar planos (fuentes SHX, estilos de impresión, imágenes, WIPEOUT, tablas y capa del cuadro), con su test.
- **`000ab882`** (`1b8299a`): `prototipo/banco/fallos_paso3.py`, reparto de las paredes que fallan a 2 cm según su
  error con signo; conectado a `todo.py --informe` en `0328f57`.
- Buzón vacío. No cambia el «Siguiente paso»: la fase 6 o la 2 siguen pendientes de Jose.

## 2026-12-31 (mañana, 5) · CI en rojo con una tarea del autónomo

- **Buzón** `20261231-085406-c15b68` (el autónomo): juntó `b84e215` («todo.py --informe» con el reparto de paredes
  que fallan) y la CI salió en rojo; lo deshizo (`fed8961`). Causa: su test importa `banco.todo` → `arkit` → `scipy`,
  que no estaba en `requirements-ci.txt`. Arreglo (`0328f57`): `scipy==1.18.1` en la CI y el commit otra vez;
  probado en un entorno limpio con solo las dependencias de la CI (156 tests) y CI de GitHub en verde. Contestado.

## 2026-12-31 (mañana, 4) · Revisión de la plantilla real y plano de situación

- **Inicio:** `c208629`. Lo eligió el chat (lo que faltaba del punto 1 del ROADMAP; sin preguntar nada a Jose).
- **CI:** en verde en `c208629`.
- **Revisor sobre `ee519bb..c208629`**, tres hallazgos; arreglados dos (`277c521`): (1) al copiar una lámina
  («… (2)»), si sus ventanas venían con `id` 0 (láminas no activas guardadas por AutoCAD) se copiaba también la hoja
  de la original como una ventana más; (2) cada lámina de alzados o secciones enseña su ventana entera, no solo la
  franja libre del rótulo: con ventanas de 26 cm y la raya a media altura, la de alzados enseñaba 1,65 m de las
  secciones. Las zonas ocupan ahora todo lo que enseña su ventana. El tercero (la bitácora nombra capas y láminas de
  la plantilla) no se aplica: es la plantilla del propio estudio, descrita en `docs/PLANTILLA.md` desde el 21-11, no
  datos de sus clientes.
- **Plano de situación** (`277c521`, revisor y arreglos `493c61e`): en EA.03 y EA.04 la plantilla trae una planta
  pequeña (otra ventana, a ~1/350) con una marca roja de ejemplo en el papel. Se quita y se dibuja con su estilo una
  por cada vista de la lámina: la línea de cada sección con sus ganchos hacia donde mira; la de cada alzado, 2 mm dentro
  de la estancia, mirando a su pared. Solo se quitan rayas abiertas, finas y largas (no un recuadro ni el norte); las
  ventanas giradas se dejan.
- **Comprobado:** las láminas con la plantilla real, mirando los PNG; EA.03 y EA.04 frente a AutoCAD 2026: 98,7 % y
  99,7 % de coincidencia.
- **Sin arreglar, sin caso hoy:** si la marca de ejemplo de una plantilla lleva letras (TEXT) o es un bloque, se
  quedarían; la de la plantilla real es solo una polilínea.

## 2026-12-31 (mañana, 3) · Cuadro de superficies y rótulos con la plantilla real

- **Inicio:** `cd5bc95`. Lo eligió el chat (seguía en el ROADMAP; sin agentes).
- **Cuadro de superficies** (`cfd640f`): en la plantilla real es una tabla de AutoCAD (`ACAD_TABLE`, dibujada por un
  bloque anónimo con los valores de ejemplo). `prototipo/cuadro_tabla.py` la pasa a un bloque normal: título,
  cabeceras y totales tal cual; una fila por estancia (la tabla crece o encoge y su ventana de EA.02 con ella, con el
  borde de abajo fijo); total útil en «SUPERFICIE TOTAL USO VIVIENDA»; formato «29,66 m²», como los rótulos de la
  planta. Capa, color y grosor, los de la tabla (ezdxf no los lee: salían gruesos). Columnas por sus cabeceras (USO,
  PARCIAL…). Tests en `tests/test_cuadro_tabla.py` con una tabla neutra.
- **Rótulos** (`a68d097`): cada lámina trae en el papel un título bajo una raya («PLANTA» abajo; «SECCIÓN A-A'»,
  «ALZADO NORTE» a media altura). Las vistas van en la franja libre más alta de la ventana; en secciones y alzados el
  título pasa a ser el de lo dibujado («SECCIONES», o el de la vista si es una sola, que entonces no se repite debajo).
  Tests en `tests/test_rotulo_plantilla.py`.
- **Comprobado:** las cuatro láminas del piso inventado, mirando los PNG, y frente a lo que imprime AutoCAD 2026:
  98,7–99,9 % de coincidencia.
- **Visto, sin arreglar:** el plano de situación pequeño de EA.03/EA.04 trae las marcas rojas de ejemplo de la
  plantilla. Las columnas «TOTAL» y «SUP. TOTAL CONSTRUIDA» del cuadro quedan en blanco (no hay datos para ellas).

## 2026-12-31 (mañana, 2) · Prueba con la plantilla real del estudio

- **Inicio:** `ee519bb`. La plantilla real (`C:/Users/jgont/VLANC/FORMATO/PLANO BASE A3.dwg`, fuera del repo) pasada a
  DXF con `accoreconsole` de AutoCAD 2026 sobre una copia en `%TEMP%/plantilla-real/` (`_DXFOUT`, versión 2018; desde
  Git Bash, `/i` y `/s` se convierten en rutas: lanzarlo desde Python). Subida por `panel.subir_plantilla` a una
  carpeta de estudio aparte: la revisión marcó en rojo los 23 nombres del ejemplo; con los de la plantilla (capas
  `Viv+…`, `For+Txt planos`, `Alz+05/01/02`, cota `VLANC 50`, texto `TEXTOS VLANC 50`, láminas `EA01 - Distribucion`
  … `EA04-Sección A`, bloque `Cajetin_VLANC_A3`) queda en verde y saca los planos del piso inventado en 7 s.
- **Fallo encontrado y arreglado** (`fb32ccd`): con el PDF sin AutoCAD (el que usa el panel) las láminas salían
  **sin la planta** y con un marco de más: AutoCAD guarda las ventanas de las presentaciones no activas con `id` y
  `status` 0 y ezdxf las daba por apagadas. `imprimir._activar_ventanas` las numera como AutoCAD (la primera es la
  hoja); además, el área «Ventana» (la de esta plantilla, centrada) ya se aplica. Comparado con lo que imprime
  AutoCAD: 98,7–100 % de coincidencia en las cuatro láminas (listón 95 %). Tests nuevos en `tests/test_imprimir.py`.
- **Queda, visto en las láminas** (sale igual con AutoCAD; es del DXF): el cuadro de superficies de EA.02 sigue con
  los valores de ejemplo de la plantilla (no se rellena con `cuadro.capa = Viv+Superf UTIL`) y el rótulo
  «SECCIÓN A-A'» de la plantilla pisa el dibujo en EA.04. Fuentes SHX (ROMANS, Simplex, txt) que no están en el
  sobremesa: ezdxf usa la TTF más parecida.

## 2026-12-31 (mañana) · Panel en la red del estudio, con llave

- **Inicio:** `568a7a2`. Lo eligió el jefe (sin agentes, decisión pequeña): lo que frena la prueba en VLANC sin pedir
  nada a Jose; spec `docs/specs/panel-en-red.md`. Hecho en `f8f2b1b`: con `--red`, lo que no llega de este equipo
  necesita la llave de `~/.croquis/llave.txt` (se crea sola; el enlace con llave y su QR en texto salen en la consola
  al arrancar) y la cookie la recuerda; sin llave, una página en castellano para escribirla. Siempre, con `--red` o
  sin él: 403 a peticiones con `Origin` de otra web y, sin `--red`, a direcciones que no sean `localhost` (el truco
  del dominio que apunta a `127.0.0.1`). Probado con Playwright por la IP del sobremesa: sin llave, falsa, buena,
  panel y descarga del DXF. Tests en `tests/test_panel_en_red.py`.
- **Revisor** sobre `git diff 568a7a2..HEAD`: ninguna forma de saltarse la llave ni el `Origin`; 2 menores y una
  observación, arreglados en el commit siguiente: una cookie rara de otra web del mismo equipo hacía que
  `SimpleCookie` perdiera la de la llave (ahora se lee a mano), el formulario de la llave perdía el `id` del escaneo
  del iPad (va en campos ocultos) y un `GET /api/datos` creaba carpetas vacías.
- **Sin comprobar:** Safari de un iPad de verdad (cookie por IP).
- **Visto al cerrar:** la plantilla real sí está en el sobremesa (`C:/Users/jgont/VLANC/FORMATO/PLANO BASE A3.dwg`):
  es lo siguiente.

## 2026-12-31 (madrugada, 3) · Panel web del estudio (fase 4)

- **Inicio:** `094c46e`. Spec `docs/specs/panel-web.md`, aprobada por el jefe. Hecho en `ec7ee2e`: `/panel` en el
  servidor local (`prototipo/panel.py`, `prototipo/app/panel.html`). Sube la plantilla DXF y el `.ctb` sin pisar lo
  anterior si no se leen (lo viejo queda como `.anterior`), revisa los nombres de `estudio.json` contra la plantilla
  (desplegables con lo que hay, faltas en rojo), lista los escaneos del iPad con su avance, saca los planos y da DXF,
  PDF y zip. Cerrojo y reintentos al escribir `estudio.json` (en Windows, `os.replace` fallaba con dos peticiones a
  la vez). 18 tests en `tests/test_panel.py`; capturas en `docs/capturas/panel-*.png` (con el piso inventado: el repo
  es público). CI en verde.
- **Fuera, apuntado en el ROADMAP:** el cajetín editable de cada vivienda (punto 4 de la spec).
- **Revisor** (Opus) sobre `git diff 094c46e..HEAD`: ningún recorrido de ruta; 5 hallazgos menores, arreglados en
  `b83005c`: la plantilla se lee entera a memoria (`estudio.abrir_dxf`; abierta mientras ezdxf la analizaba, una subida
  nueva no podía sustituirla en Windows), un temporal por subida, un `estado.json` roto no tumba la lista, las opciones
  con su `value` (el navegador recortaba espacios) y tests que de verdad prueban los recorridos, el tope de 413 y la
  plantilla inflada (22 en `tests/test_panel.py`). Vuelto a probar en el navegador.
- **CI en rojo** con `9d4fdfd` (aviso del buzón `20261231-001706-a41f53`): en Linux (LF) la plantilla inflada no
  llegaba a cuatro trozos de 256 KiB; la prueba usa ahora trozos de 128 KiB (`c62a52b`).
- **Cajetín editable** (inicio `9d4fdfd`, `c62a52b`): promotor, referencia y dirección en la ficha de la vivienda, en
  su `estado.json` (al cambiarlos y al sacar los planos, `/api/cajetin`), y en el cajetín de cada lámina; sin tocar,
  la dirección es el nombre. Toda lectura y escritura de `estado.json`, con el cerrojo de `ipad` (el test de medidas
  y cajetín a la vez lo pilló: el iPad leía a medias lo que otro hilo reescribía). Probado en el navegador con el
  piso inventado: se guarda, se queda al recargar y sale en el DXF. 25 tests en `tests/test_panel.py`.
- **Revisor** (Opus) del cajetín sobre `git diff 9d4fdfd..HEAD`: sin actualizaciones perdidas ni interbloqueos;
  3 menores y 2 detalles, arreglados en `420aaac`: el aviso de «ocupado» lo quitaba otra llamada, una respuesta tardía
  podía grabar el cajetín de una vivienda en otra (ahora va solo el campo cambiado y se mira que siga abierta la
  misma), una luz corregida en el iPad mientras salían los planos se borraba como sospechosa, y errores de entrada que
  daban 500. Vuelto a probar en el navegador.
- **Siguiente:** lo elige el chat con el jefe (ROADMAP › «Siguiente paso»).

## 2026-12-31 (madrugada, 2) · PDF sin AutoCAD (fase 5)

- **Inicio:** `d7ab2a4`. Spec `docs/specs/pdf-sin-autocad.md`, aprobada por el jefe (`27cb55a`). Hecho en `3b16f73`:
  - `imprimir.imprimir(..., motor=)`: ezdxf por defecto (`CROQUIS_MOTOR=autocad` vuelve a la consola). Cada hoja con
    el papel, los márgenes, el origen y la escala de la presentación: ezdxf, sin decirle nada, encaja el dibujo a la
    página (por eso salía desplazado).
  - Plumillas: el `.ctb` de `estudio.json` › `plumillas` o el que nombra la presentación, junto a la plantilla; leído
    también en cp1252. ezdxf solo toma el grosor del `.ctb` si el objeto tiene color propio, y todo lo de Croquis va
    PorCapa: se toma del color ya resuelto, como AutoCAD (sin esto, el `.ctb` no cambiaba ningún grosor).
  - El marco de las ventanas, como lo imprime AutoCAD (ezdxf no lo dibuja); aviso si falta una fuente SHX.
  - `comparar_pdf.py` mide el listón. 9 tests en `tests/test_imprimir.py`; ezdxf y pymupdf, a la CI.
- **Casa del 21-11, seis hojas, `fase1 --pdf` con `ACCORECONSOLE` apuntando a nada:** 99,3 % a 100 % de solape con las
  de AutoCAD en los dos sentidos (listón, 95 %), 4,5 s en total frente a unos 20 s. También con el `.ctb` del estudio
  en los dos motores: 99,5 % a 100 %. Mirado hoja a hoja: solo se mueven un píxel algunos títulos (la fuente).
  Los trazos de 0 mm salen en gris claro al pasarlos a imagen: la comparación cuenta como tinta todo lo que no sea
  casi blanco (umbral 240), no el negro solo.
- **Colores, idénticos a AutoCAD; grosores, los del `.ctb`.** AutoCAD saca los suyos algo más finos (su controlador
  de PDF los redondea a 1/600″: 0,80 → 0,72 mm, 0,13 → 0,085 mm); como mucho 0,08 mm. No se imita.
- **Sin comprobar:** la plantilla real del estudio (fuentes SHX, `plot_style_name`), que no está en el sobremesa.
- **CI en rojo** con `3b16f73`: faltaba pillow (ezdxf lo usa para dibujar) y, en Linux, ezdxf guarda la cabecera del
  `.ctb` con enteros de 8 bytes (el zlib empieza en el 72, no en el 60). Arreglado en `5beb5ce`.
- **Revisor** (Opus) sobre `git diff d7ab2a4..HEAD` sin `docs/`: el encaje y el grosor PorCapa/PorBloque, bien.
  Descartado: «el ezdxf de este equipo está modificado» (el `RECORD` cuadra y la CI, con el ezdxf de pip, da verde).
  Arreglado en `8154833`: un `.ctb` por lámina (el de cada presentación), avisos de lo que no se aplica (área que no
  es «Presentación», «Centrar», «Ajustar al papel»; la escala en pulgadas sí), SHX sin extensión, `comparar_pdf` no
  compara papeles distintos; tests de márgenes y desfase, PorBloque, grosor del objeto y `fase1 --pdf` sin AutoCAD
  (15 en total). Las seis hojas, otra vez 99,3–100 %.
- **Siguiente:** panel web del estudio (fase 4), empezando por su spec.

## 2026-12-31 (madrugada) · Revisor de las secciones y alzados (C-007)

- **Inicio:** `4a31361`. Revisor (Opus) sobre `git diff a58cc48..HEAD` sin `docs/`: 3 hallazgos y un hueco de tests,
  todo arreglado en `2c19a62`, cada arreglo con su test que falla sin él:
  - Una sección podía ir a lo largo de una fachada, por dentro del polígono de sus puertas (el margen se medía desde
    el eje, sin grosor): dibujaba dinteles flotando y daba las puertas por acotadas. Ahora se mide con el grosor real
    y los huecos, y un hueco solo cuenta si la línea atraviesa su pared.
  - El alzado no acotaba el dintel que pasa de la altura de la estancia (escaneo frente a láser). Vuelve a salir.
  - Lo que ningún alzado recoge (ventanas en un tabique) se quedaba sin vista y sin aviso. Ahora se corta con más
    secciones, y lo que quede lo dicen `vistas.sin_vista`, la fase 1, el iPad y la prueba de RoomPlan.
  - Tests nuevos que miran el dibujo, no solo el modelo: lo que cubre cada vista sale acotado en su DXF.
- **Visto al mirar el PDF:** con puertas en los dos extremos de una estancia (el pasillo de la casa), su cota de altura
  se montaba con la de una puerta. Ahora va al centro. Y una sección sin título (la de `levantamiento.py`) volvía a
  salir sin rótulo: arreglado.
- **Casa del 21-11** (PDF de AutoCAD mirado en PNG): 3 secciones mejor repartidas (antes, B y C casi pegadas) y 7
  alzados, nada pendiente; seis hojas.
- **Sin comprobar:** `_copiar_presentacion` con una plantilla real que lleve imágenes, WIPEOUT o tablas.
- **Siguiente:** PDF sin AutoCAD (fase 5), empezando por su spec.

## 2026-12-30 (noche, 5) · Secciones y alzados elegidos solos (C-007)

- **Inicio:** `a58cc48`. Spec `docs/specs/secciones-y-alzados.md`, aprobada por el jefe (`f488352`): lo imprescindible
  es la cobertura; copiar láminas, solo si hace falta.
- **Hecho** (`7baa76d`): `prototipo/vistas.py` (`pendientes`, `elegir` por cobertura); la sección acota la altura de
  las puertas que corta (al lado de la estancia más ancha; la de la estancia se pasa a su borde derecho si chocan); el
  alzado, la altura total de la estancia; varias vistas por lámina con su título; si no caben a 1/50, la lámina se
  copia con ezdxf («… (2)»: AutoCAD toma la primera ventana de una presentación por la del papel, así que primero
  `reset_main_viewport`). `fase1`, `ipad` y `prueba_roomplan` imprimen las hojas que devuelve `laminas(hojas=…)`.
  6 tests en `tests/test_vistas.py`.
- **Casa del 21-11** (PDF de AutoCAD mirado en PNG, `prototipo/salida/fase1/giros-*.pdf`): 3 secciones y 6 alzados,
  nada pendiente; alzados en una lámina, secciones en dos. Feo, no roto: una pieza de muro suelta a la derecha de la
  B-B' y una polilínea de fondo rara en el armario (vienen de la geometría, no de esto); «≈0,02» del baño, apretada.
- **Siguiente:** pasada del `revisor` sobre `git diff a58cc48..HEAD` y arreglar lo aceptado.

## 2026-12-30 (noche, 4) · Revisor de las paredes torcidas

- **Inicio:** `b1bd7c2`. Revisor sobre `git diff f9b492a..HEAD` (sin `docs/`): 3 hallazgos menores, los tres
  arreglados (`8bf4006`), cada uno con un test que falla sin el arreglo:
  - «No hay pared» entre dos tramos paralelos a menos de 0,6 m: `_puentes` volvía a poner la misma diagonal, sin id, y
    el iPad dejaba de preguntar. Ahora los puentes no van por donde había una pared quitada.
  - Una diagonal hecha de dos tramos seguidos de RoomPlan no se preguntaba (solo las de un tramo). Ahora sí, con el id
    del primero.
  - El contador del iPad pasaba del total («11 de 10») al contestar «Recta» o «No hay pared».
- **Sin arreglar, anotado:** con «Saltar» se pueden medir luces antes de contestar un giro; si «No hay pared» junta
  estancias, esas luces pueden quedar en otra (lo normal, en `sospechosas`; sin comprobar). Sin test: `dimzin` del
  estilo, el aviso «sin sitio para el nombre» y el último recurso de la cota junto a la hoja de la puerta.
- **Siguiente:** C-007, secciones y alzados elegidos solos.

## 2026-12-30 (noche, 3) · Revisor de las cotas y paredes torcidas

- **Inicio:** `f9b492a`.
- **Revisor** sobre `09356ae..HEAD`: 7 hallazgos, todos aceptados y arreglados (`96ef92c`): las llamadas de cotas y
  nombres cuentan como ocupadas; las líneas de referencia nuevas (con `dimexe`) no pisan textos; un nombre sin sitio se
  avisa; decimales y ceros del estilo (`dimdec`, `dimzin`); fuera `_horario`; tests de línea ajena, estancia en L y cota
  con llamada. Además, al mirar el PDF: una cota que no cabe sin tocar el giro de una puerta prueba antes la llamada
  («≈0,53» del dormitorio 2 ya no pisa la hoja). Sin comprobar: dónde pone AutoCAD el texto movido con `dimtad` ≠ 0 si
  regenera la cota (ezdxf lo centra en el punto); la plantilla real del estudio no está en este equipo.
- **Paredes torcidas** (`10328d3`, `docs/DISENO.md` › Giro): la puerta del salón de la casa del 21-11 está en un tramo
  torcido 16° (y hay un saliente de 0,26 m a 43°), con confianza alta en RoomPlan; la nube del salón no basta para
  saber si es de verdad. Ahora el iPad pregunta lo primero, por cada pared torcida, «En diagonal», «Recta» o «No hay
  pared» (esta, solo sin huecos). «Recta» une los dos tramos paralelos en una pared (la media por largo) y el ajuste se
  fía de su posición según el salto entre ellos; si no, gira sobre el extremo que toca. La orientación de la casa ya no
  la tuercen las paredes torcidas (~0,2° en la del 21-11). 5 tests. Probado en el PDF con «Recta» y «No hay pared»
  (`prototipo/salida/fase1/giros-*.pdf`): pasillo recto, puerta en su sitio, sin cotas en diagonal.
- **Siguiente:** pasada del `revisor` sobre `git diff f9b492a..HEAD`; después, C-007.

## 2026-12-30 (noche, 2) · Cotas y nombres que no se pisan

- **Inicio:** `09356ae`.
- **Hecho** (`9a5e349`): en la planta, cada texto de cota busca sitio libre (en medio, corrido por la línea, con otra
  separación o fuera de las líneas de referencia) sin pisar otros textos, líneas de cota, líneas de referencia ni arcos
  de puertas; la pared de enfrente con la misma cota no se repite. Si no cabe junto a su línea, va al lado con línea
  de llamada (la 0,94 de la cocina y la 0,85 del pasillo de la casa del 21-11). Los nombres, después, en lo libre;
  si no caben, solo el nombre o a 0,8 del tamaño (menos no se lee impreso) y, si ni así, fuera con llamada.
- **Fallo de fondo encontrado al mirar el PDF:** los anchos de texto se calculaban un 40 % cortos (en AutoCAD el alto
  de un TrueType es el de las mayúsculas); ahora con las proporciones de Arial.
- La lámina de distribución de la plantilla mínima, sin cotas (capa congelada en su ventana).
- Búsquedas vectorizadas con shapely 2: el dibujo pasa de 4 s a 0,3 s. `tests/test_cotas_sin_pisarse.py` (3 tests:
  ningún texto pisa otro ni una pared, una cota por pareja de paredes iguales, nombre con llamada si no cabe).
- **Casa del 21-11, revisada en el PNG del PDF:** ningún texto montado; todas las cotas dibujadas.
- **Queda feo, no roto:** «ARMARIO» no cabe en el armario (lo llenan sus cotas y el giro de la puerta) y va al salón
  con llamada que cruza la pared; el pasillo trae dos tramos en diagonal en la puerta del salón (≈0,86 y ≈0,91), que
  vienen de la geometría del escaneo, no de las cotas. Los nombres se colocan pensando en las cotas también en la
  lámina de distribución, donde no se ven.
- **Siguiente:** pasada del `revisor` sobre `git diff 09356ae..HEAD`; después, los tramos en diagonal del pasillo y
  C-007 (secciones y alzados elegidos solos).

## 2026-12-30 (noche) · Spec de la fase 1 de punta a punta

- **Inicio:** `ec1835d`.
- **Tarea del autónomo juntada:** `7fb8c952` (`a4428a2`): criterio de aceptación de la casa entera en `docs/DISENO.md`
  y en el informe de la prueba, de ±5 mm en toda la casa a ±5 mm por estancia (C-015).
- **Hecho:** `docs/specs/fase1.md`. Lo que falta para la fase 1 no es dibujar (ya lo hace `ipad.planos`), sino que
  las medidas del láser que Croquis pide se usen: hoy se guardan y no se aplican, y las cotas del escaneo salen sin
  «≈». La spec: ajuste por ejes (escaneo σ 3 cm, luces del láser σ 2 mm), margen de cada cota, «≈» si pasa de 5 mm,
  conectado a `ipad.planos` y a `fase1.py`, con un piso inventado y una plantilla mínima en el test.
- **Aprobada por el jefe del equipo** con dos recortes: la plantilla mínima con tope de una hora, y sin medidas el
  modelo queda como hoy (test que lo fija).
- **Programada** (`5724ce9`): `fase1.py` (ajuste por ejes, margen de cada cota, aviso de luces que no cuadran),
  `roomplan.importar(ajuste=…)`, «≈» en `dibujar_planta`, `ipad.planos` con las respuestas guardadas,
  `plantilla_minima.py` y `tests/test_fase1.py` (8 tests, piso inventado). Arreglo de paso: las esquinas de las
  estancias de un escaneo salían redondeadas 2 cm y sus cotas medían 4 cm de menos.
- **Casa del 21-11 con medidas inventadas** (`prototipo/salida/fase1/`, fuera de git): DXF sin errores de auditoría,
  60 cotas (26 con «≈», las de paredes sin medir) y cada estancia con las luces del láser. PDF sin probar: el
  sobremesa tiene AutoCAD 2026 y `imprimir.py` busca el 2027; la plantilla mínima no lleva configuración de página.
- **Revisor (`git diff ec1835d..HEAD`), cuatro hallazgos aceptados y arreglados** (`e62e821`): una luz que no cuadra
  con el escaneo (o una errata, «5000») o que contradice a las demás seguía mandando en el ajuste y su cota salía
  buena: ahora sale del ajuste (en una contradicción, todas las implicadas), sus cotas llevan «≈» e `ipad.planos`
  devuelve las sospechosas; la luz va de pared a pared por dentro (`roomplan.luz`, también en una L) y el iPad pide
  ese segmento; las estancias conservan el nombre del escaneo tras el ajuste; «≈» también en alzados y secciones
  (huecos, antepechos, dinteles y alturas sin medir). 11 tests.
- **Casa del 21-11 otra vez**, con las medidas inventadas sobre el segmento nuevo: DXF sin errores, 60 cotas (38 con
  «≈»: ahora cuentan también las de alzado y sección); un aviso, la luz x del pasillo, que no acaba en paredes a
  escuadra.
- **Segunda pasada del `revisor`** (`git diff ef9ae32..HEAD`): nada que bloquee, cuatro menores, arreglados
  (`c69db10`): el iPad avisa de las luces que no cuadran y las vuelve a pedir (`ipad.planos` las quita de las
  respuestas y las guarda aparte); `roomplan.luz` no cuenta los tramos que van por el borde; una cara nueva tras el
  ajuste no se queda el nombre de otra. 13 tests. Sin test todavía: la rama de la luz que no acaba en paredes a
  escuadra (la del pasillo del 21-11 la ejercita a mano).
- **Fase 1 terminada** salvo la confirmación de Jose en su casa (spec, todas las casillas menos esa).
- **PDF con AutoCAD 2026 en el sobremesa** (`9e8da53`): las cuatro láminas de la casa del 21-11 salen en A3
  (`prototipo/salida/fase1/estado-actual-estado-actual-*.pdf`, fuera de git), revisadas una a una. Fallo de verdad
  encontrado al mirarlas: con DIMRND = 0 en el estilo de cota, ezdxf redondeaba cada cota al metro («4» por «4,19»);
  arreglado en `planos.laminas`, con test. La plantilla mínima, con página A3 y la separación del texto de cota en
  metros.
- **Siguiente:** que las cotas no se pisen donde se amontonan (pasillo y armario de la casa del 21-11: textos encima
  de otros y del nombre de la estancia); después, secciones y alzados elegidos solos (C-007).

## 2026-12-30 · Auditoría de lab: el veredicto, al banco

- **Inicio:** `5f6620d`. Encargo de lab por el buzón (id 20261230-123958-85a19f; auditoría
  `C:\Users\jgont\lab\docs\auditoria\2026-12-30-productos.md`, sección «Croquis»).
- **Entre el 22-12 y hoy (autónomo, 14 commits):** tests de la vivienda, de `prueba_casa` y del paso 4 (medidas de
  láser por estancia); en el banco, `sesgo.py`, `continuidad.py`, `elegir_cara.py` e `informe_casas.py`, sueltas.
  Tareas, con su commit: `3d9882fc` (`7f6a3c4`, README del banco), `fd6f979b` (`921ecfe`, Procesos abiertos),
  `79b19d23` (`8afb270`, test de `prueba_casa`), `b68f8914` (`3997086`, test de la vivienda), `1763594b` (`a4201a5`,
  `sesgo.py`), `9db671ba` (`81327e8`, `continuidad.py`), `049a1d5d` (`c013639`, medidas por estancia), `2f899c9a`
  (`0c1e626`, test del sesgo) y `ed3bf8d9` (`2a690f1`, `elegir_cara.py`).
- **cro 1, hecho:** el veredicto ya no espera a la casa de Jose: sale del banco. La prueba en casa pasa a «Pendiente de
  Jose» como confirmación, con su fecha (desde el 26-11).
- **cro 2, en marcha:** las cuatro piezas, conectadas al paso 3 como opciones (`f8c0c4f`); `todo.py` mide cuatro
  variantes (tal cual, con sesgo corregido, sin reflejos y las dos) y `--informe` da la tabla por casas. Test nuevo
  con un espejo inventado: sin la opción, la cara se va 30 cm al reflejo; con ella, se queda en la pared. Los datos del
  banco no estaban en el sobremesa: bajando otra vez las once casas.
- **cro 3, hecho:** el «Por decidir» técnico, decidido (números internos, secciones, tecnología, identificador); de
  Jose solo queda qué precisión se promete, que se le sube con la cifra del banco (lo junta lab).
- **cro 4, hecho en parte:** esta entrada; `CLAUDE.md` con la ruta del buzón en lab y una sección «Trampas». `docs/ARRANQUE.md`
  retroactivo, aprobado por el jefe del equipo (añadió la prueba de si compensa al estudio).
- **cro 5 y tarea `0a6a0fc6`:** el cuadro de superficies estaba hecho en la copia del autónomo y solo fallaba el
  criterio («… y python scripts/comprobar.py», con la «y» como argumento). Traído a `main` (`17ff3df`) con el test y
  `comprobar.py` en verde. El criterio es del motor: se le dice a lab. Lab la cerró y su motor ya cambia la «y» por
  «&&» desde el 29-12 (id 20261230-125656-606f67).
- **Norma de Jose del 30-12, recomendadas aplicadas** (buzón de lab, id 20261230-133254-c95cc9): C-015 (precisión
  prometida: ±5 mm por estancia, puertas y grosores; la casa con su margen) y C-016 (no se reescribe la autoría al
  traspasar), con el visto del jefe del equipo. A Jose solo le queda lo que pide su mano: medir en su casa.
- **Banco:** once casas bajadas; `todo.py` espera el turno pesado del sobremesa (lo tenía un render de Unreal).
- **Auditoría de productos, P7 y P4** (buzón de lab, id 20261230-155319-466f41): en «Estado», «Objetivo y medida»
  (95 % de paredes a 2 cm en el banco; revisión el 10-02-2027, del jefe del equipo como recomendada); «Pendiente de
  Jose», con su fecha y lo que cuesta, y sin el punto ya hecho del 24-11. Aviso «plantilla» del tablón: `ARRANQUE.md`
  › 3 con «Se comprueba con:» y la entrada «listón» en `PROPIAS`. Pendiente con «desde 26-11» (`cf17e81`, forma que
  lee el panel).
- **Turno pesado** (buzón de lab, id 20261230-163623-1218d4): el banco se para al cerrar la casa 42445429 (5 de 11)
  para soltar el turno a tres renders y se relanza a la cola; `lanzar_banco.py` declara 3 GB (pico real 2,9) y añade al
  registro. `todo.py` se salta las casas ya hechas.
- Parado a las 16:52 con 5 de 11 (aviso del banco, id 20261230-165230-52960d: código 1 por la parada) y relanzado
  (pid 20816), en cola. Contestado a lab.
- Aviso del turno pesado (id 20261230-173459-993f8e): Contenido esperaba detrás. `todo.py --una` y el lanzador hace
  una casa por turno, soltándolo entre casas; avisado Contenido por el buzón.
- **Banco terminado, 21:33** (aviso del banco, id 20261230-213328-b31d3f; fin de espera del panel): once casas, cuatro
  variantes. Paredes a 2 cm: 45 % tal cual, **53 % con el sesgo corregido**, 43 % sin reflejos, 50 % las dos. No cumple
  el 95 %; mandan los errores grandes (p90 de más de 10 cm en siete casas). En `docs/DISENO.md` › Resultados y en el
  ROADMAP; las cotas, del láser (arranque § 7). Cifra mandada a lab.
- Sesgo corregido, por defecto en `paso3.probar` (las variantes de `todo.py`, explícitas).
- **Dónde falla el paso 3** (`docs/DISENO.md`): seis paredes cortas cogen otra superficie siempre; sin ellas, 63 %.
  Por largo: 71 % a 2 cm de 2,5 a 4 m, 35 % por debajo de 1,5 m. Se para de afinar (apetito); revisión el 10-02-2027.
- **Siguiente:** fase 1 de punta a punta sin Jose (`plan.json` del 21-11 + medidas inventadas → láminas), con su spec.

## 2026-12-22 · Conexiones entre chats (buzón)

- **Hecho:** `docs/CONEXIONES.md` (L-060, encargos de la raíz y de lab): no ofrece nada a otros chats (la copia de
  seguridad de la raíz copia `levantamientos/`; si se mueve, se le avisa); usa plantilla, ganchos, buzón y tablón,
  horas, Biblioteca y equipo. Comprobado con `tablon.py mapa`. Aviso de la mudanza a `productos/croquis` leído.
- **Siguiente:** sin cambios: la prueba en casa de Jose y su veredicto.

## 2026-11-26 (noche) · Piloto del método: comprobaciones, CI y equipo

- **Inicio:** `81a269a`. Montaje hecho desde una sesión de la raíz del laboratorio (no cuenta para las medidas del piloto; las tareas de Croquis, desde aquí, en sesiones abiertas en esta carpeta).
- **Hecho:** orden aparte (7 imports y 2 variables sin usar, `8ebfb4a`); `scripts/comprobar.py` de la plantilla con lo propio de Croquis (tests, ruff con reglas de errores reales, compilación, documentos y ningún dato de levantamientos en git); el pre-commit lo lanza (1,3 s) y la CI de GitHub, más gitleaks. El test pasa a `tests/` con pytest. Comprobado que bloquea: un fichero de `levantamientos/` añadido a la fuerza y un test roto, los dos rechazados.
- **Equipo:** subagentes de usuario `revisor` (solo lectura) y `verificador` (Haiku; un hook le impide tocar tests existentes, banco de 13 casos en verde).
- **Revisión:** el `revisor` encontró 4 fallos graves reales (rutas con tildes que se colaban en git, `~/.croquis` que no se vigilaba, huecos del hook, rojos falsos al compilar) y 4 menores; arreglados (`15b54a0`, `fe5eb30`) y confirmados en una segunda revisión. CI en verde en los tres commits.
- **Jose:** no llega a medir antes del viernes 27 («es de noche ya y no va a dar tiempo para mañana»).
- **Siguiente:** la prueba en casa de Jose y su veredicto, ya con el método: sesión abierta en esta carpeta, una tarea por sesión, `revisor` al terminar.

## 2026-11-25 · Kit de la prueba en casa y tiempos reales del estudio

- **Hecho:** `prototipo/prueba_casa.py`: plano del escaneo del 21-11 con 38 paredes numeradas en 7 estancias y hoja de medidas (`prototipo/salida/prueba-casa/hoja.html`); `veredicto` compara el perímetro de cada estancia con el láser, solo iPad y iPad + 2 medidas. Probado con medidas inventadas (fichero renombrado como `medidas-PRUEBA-inventada.txt`). Tiempos del estudio en `docs/INVESTIGACION-CAPTURA.md`: 8 h en obra (dos personas, 4 h) + 30 h de dibujo, 1,5 levantamientos al mes; cuenta provisional, ~45 h ahorradas al mes si la prueba confirma la precisión.
- **Ecosistema:** Croquis será el piloto del nuevo método de trabajo desde el 28-11 (L-030).
- **Siguiente:** Jose mide mañana (26-11) con luz («mañana mido, hoy ya es de noche»); veredicto antes del viernes 27.

## 2026-11-23 / 2026-11-24 · C-014 y viabilidad para el Black Friday

- **Decisión:** C-014 («lo más automático y sencillo posible», frase del 21-11 que faltaba).
- **Viabilidad** (`docs/INVESTIGACION-CAPTURA.md`): con el banco (43 paredes de 10 casas), el perímetro de una estancia queda bajo 10 cm en el 24 % de los casos con solo LiDAR, el 62 % con una medida de láser y el 100 % con dos (p95 8 mm). Viable si las cotas las da el láser.
- **Equipo:** el iPad es de Jose; para el estudio, el más barato con LiDAR es un iPhone 13 Pro reacondicionado (~290–390 €). Láser con Bluetooth: Leica D1 o Bosch AdvancedDistance 50C (~110 €), legibles desde una web con el navegador Bluefy; comprar solo si bajan de ~100 €. Quest 3 del estudio: posible pero menos precisa; sin probar.
- **Pendiente de Jose:** la prueba en su casa (salón y comedor, cada pared con láser) y sus tiempos de levantamiento para saber si compensa.

## 2026-11-21 (tarde y noche) · Del escaneo del iPad al banco de pruebas

- **Hecho:** escaneo de la casa de Jose con el iPad (OpenPlan3D Capture) y del salón con SiteScape; la nube LiDAR se
  encaja con la planta. Los parches para corregir la planta salieron poco fiables y Jose pidió parar (C-011): diseño
  en `docs/DISENO.md` y banco de pruebas con ARKitScenes (iPad Pro con LiDAR y láser Faro de referencia).
- **Resultados:** el LiDAR del iPad mide unos 2 cm corto en todas las casas probadas (corregible); el paso 3 aún no
  cumple (entre el 42 y el 78 % de las paredes a 2 cm o menos). Detalle en `docs/DISENO.md` › Resultados del banco.
- **Decisiones:** C-011 (herramienta para cualquier casa), C-012 (fase sin pagar; SiteScape solo para datos de prueba;
  Stray Scanner descartada).
- **Limpieza:** unos 17,6 GB de pruebas descartadas de Croquis, a la Papelera (Jose: «tambien ves limpiando archivos
  pesados inutiles cuando puedas»).
- **Ampliado a diez casas** antes de cerrar: sesgo del sensor confirmado en todas; paso 3 entre el 33 y el 78 % de
  paredes a 2 cm o menos. Decisión C-013 (combinar RoomPlan y la nube LiDAR; método del banco aprobado).
- **Cierre (2026-11-22):** código del banco guardado como `wip`; banco parado con diez de once casas.
- **Siguiente paso:** mirar las paredes que fallan casa por casa; corregir el sesgo y el caso de cristales y espejos;
  volver a medir.

## 2026-11-21 · Nace el proyecto

- **Sesión:** abierta en `C:\Users\jgont\GontanLabs` con `/abrir-lab` («tengo un proyecto nuevo en mente»).
  Conversación: `~/.claude/projects/c--Users-jgont-GontanLabs/97dee3df-7fb6-426d-9325-e9c483634e5f.jsonl`.
- **Hecho:** investigación de partida (ARCore, RoomPlan, magicplan, el Bosch GLM 40-31; en `docs/ROADMAP.md`); carpeta,
  `git init`, `CLAUDE.md`, `README.md` y documentos; fila en `LAB.md`; regla de Ampolleta.
- **Decisiones:** C-001 a C-005.
- **Más tarde, el mismo día:** plumillas y plantilla del estudio leídas (AutoCAD 2027 por consola); repo en GitHub;
  prueba A con una estancia inventada; vivienda completa con un piso inventado (red de toda la casa, láminas EA.01–EA.04
  impresas con AutoCAD y revisadas una a una: muros, puertas, ventanas, cotas, sección en el sentido correcto, nombres
  sin pisar nada). Decisiones C-006 a C-008.
- **Siguiente paso:** las medidas de la casa de Jose (las está tomando) → `levantar.py` → láminas.
