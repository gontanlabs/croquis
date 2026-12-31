"""Imprime láminas de un DXF a PDF, una hoja por presentación, con su papel y las plumillas del estudio.

Dos motores (`docs/specs/pdf-sin-autocad.md`):
- `'ezdxf'`: lo hace el programa (ezdxf y PyMuPDF), sin AutoCAD: papel, márgenes, origen y escala de la presentación, y
  grosor y color de cada línea según el `.ctb` del estudio (`~/.croquis/estudio.json` › `plumillas`, o el que nombre la
  presentación, buscado junto a la plantilla).
- `'autocad'`: la consola de AutoCAD (sin abrir AutoCAD), con la configuración de página de cada lámina (impresora
  «DWG To PDF»).
Sin decir motor, ezdxf (cumple el listón de la spec en las seis hojas de la casa del 21-11, 31-12); `CROQUIS_MOTOR=autocad`
lo cambia sin tocar a quien llama. AutoCAD saca los grosores algo más finos que el `.ctb` (su controlador de PDF los
redondea a 1/600″: 0,80 → 0,72 mm); ezdxf, los de la tabla.

    python imprimir.py salida/vivienda.dxf "EA01 - Distribucion" "EA02 - Cotas" ...
    python imprimir.py --motor ezdxf salida/vivienda.dxf "EA01 - Distribucion"
"""
from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path


class _SinAvisosDeCopia(logging.Filter):
    """ezdxf copia en memoria lo que dibuja por las ventanas y avisa de cada campo (FIELD) del cajetín que no copia
    («copy process ignored …»): cientos de líneas por lámina con la plantilla real, y el PDF sale igual."""
    def filter(self, registro: logging.LogRecord) -> bool:
        return not registro.getMessage().startswith('copy process ignored')


logging.getLogger('ezdxf').addFilter(_SinAvisosDeCopia())


def _accore() -> Path:
    """La consola de AutoCAD: la de `ACCORECONSOLE` o la del AutoCAD más nuevo instalado (2027 en el portátil, 2026 en
    el sobremesa)."""
    if os.environ.get('ACCORECONSOLE'):
        return Path(os.environ['ACCORECONSOLE'])
    hay = sorted(Path(r'C:\Program Files\Autodesk').glob('AutoCAD 20*/accoreconsole.exe'))
    return hay[-1] if hay else Path(r'C:\Program Files\Autodesk\AutoCAD 2027\accoreconsole.exe')


ACCORE = _accore()


def _nombre_pdf(dxf: Path, carpeta: Path, lam: str) -> Path:
    corto = re.sub(r'[^A-Za-z0-9]+', '-', lam).strip('-').lower()
    return carpeta / f'{dxf.stem}-{corto}.pdf'


def imprimir(dxf, laminas, carpeta=None, motor=None, plumillas=None) -> list[Path]:
    """Un PDF por lámina, `<dxf>-<lámina>.pdf`, en `carpeta` (la del DXF si no se dice); devuelve los que salen.
    `plumillas`: el `.ctb` (solo motor ezdxf); si no se da, el de la configuración del estudio."""
    motor = motor or os.environ.get('CROQUIS_MOTOR') or 'ezdxf'
    dxf = Path(dxf).resolve()
    carpeta = Path(carpeta or dxf.parent).resolve()
    carpeta.mkdir(parents=True, exist_ok=True)   # AutoCAD se queda esperando si la carpeta no existe
    if motor == 'ezdxf':
        return _imprimir_ezdxf(dxf, laminas, carpeta, plumillas)
    if motor != 'autocad':
        raise ValueError(f'motor desconocido: {motor}')
    pdfs = []
    lineas = ['FILEDIA', '0']
    for lam in laminas:
        pdf = _nombre_pdf(dxf, carpeta, lam)
        pdf.unlink(missing_ok=True)
        pdfs.append(pdf)
        ruta = str(pdf).replace('\\', '/')
        lineas += [f'(setvar "CTAB" "{lam}")',
                   f'(command "_-PLOT" "_N" "" "" "DWG To PDF.pc3" "{ruta}" "_N" "_Y")']
    lineas.append('(command "_.QUIT" "_Y")')
    with tempfile.TemporaryDirectory() as tmp:
        scr = Path(tmp) / 'imprimir.scr'
        scr.write_text('\r\n'.join(lineas) + '\r\n', encoding='cp1252', newline='')
        subprocess.run([str(ACCORE), '/i', str(dxf), '/s', str(scr), '/l', 'es-ES'], cwd=tmp,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
        # AutoCAD deja un informe de error al salir de la consola: no se guarda
        shutil.rmtree(Path(tmp) / 'ErrorReports', ignore_errors=True)
    return [p for p in pdfs if p.exists()]


def cuerpo_ctb(crudo: bytes) -> bytes:
    """El texto, aún en bytes, de un `.ctb`: tras 48 bytes de cabecera van tres enteros (comprobación y longitudes) y el
    zlib. AutoCAD los guarda de 4 bytes (el zlib empieza en el 60); ezdxf, de 8 si corre en Linux (en el 72)."""
    for inicio in (60, 72):
        try:
            return zlib.decompress(crudo[inicio:]).rstrip(b'\0')
        except zlib.error:
            continue
    raise ValueError('no es un .ctb comprimido')


def leer_ctb(ruta):
    """La tabla de plumillas (`.ctb`) de AutoCAD. ezdxf la lee como UTF-8; las del estudio llevan tildes en cp1252
    (la descripción), así que si falla se descomprime y se lee en cp1252."""
    from ezdxf.addons import acadctb
    try:
        return acadctb.load(str(ruta))
    except (UnicodeDecodeError, ValueError, zlib.error):
        texto = cuerpo_ctb(Path(ruta).read_bytes()).decode('cp1252')
        tabla = acadctb.ColorDependentPlotStyles()
        tabla.parse(texto)
        return tabla


def _ruta_plumillas(lay, plumillas) -> Path | None:
    """El `.ctb` de una lámina: el que se pasa; si no, el de `~/.croquis/estudio.json` › `plumillas`; si no, el que
    nombra la propia presentación (como AutoCAD), buscado en la carpeta de la plantilla del estudio."""
    if plumillas:
        return Path(plumillas)                    # la que se pide: si no está, que falle
    try:
        import estudio
        conf = estudio.leer_config(estudio.CONFIG) if estudio.CONFIG.exists() else {}
    except (OSError, ValueError, KeyError):
        conf = {}
    if conf.get('plumillas'):
        ruta = Path(os.path.expanduser(conf['plumillas']))
        if ruta.exists():
            return ruta
        print(f'¡Ojo! No está el .ctb de la configuración ({ruta}).', file=sys.stderr)
    nombre = lay.dxf_layout.dxf.get('current_style_sheet', '')
    if conf.get('plantilla') and nombre.lower().endswith('.ctb'):
        ruta = Path(conf['plantilla']).parent / nombre
        if ruta.exists():
            return ruta
    return None


def _escala_mm(lam: str, d) -> float:
    """Milímetros de papel por unidad de la presentación, y aviso de lo que AutoCAD haría distinto y aquí no se
    aplica. Áreas de impresión: «Presentación» (5) y «Ventana» (4, centrada o no); las demás, la presentación entera."""
    if d.plot_type not in (4, 5):
        print(f'¡Ojo! {lam}: el área de impresión no es «Presentación» ni «Ventana» (tipo {d.plot_type}); se imprime '
              'la presentación entera.', file=sys.stderr)
    if d.get('standard_scale_type', 16) == 0:
        print(f'¡Ojo! {lam}: «Ajustar al papel» no se aplica; se imprime a la escala guardada.', file=sys.stderr)
    mm = d.scale_numerator / d.scale_denominator if d.scale_numerator and d.scale_denominator else 1.0
    return mm * 25.4 if d.plot_paper_units == 0 else mm      # 0: pulgadas de papel por unidad


def _activar_ventanas(lay) -> None:
    """Numera las ventanas de la presentación como AutoCAD al activarla, solo en memoria. En el DXF, las ventanas de
    las presentaciones que no están activas van con `id` y `status` 0 (así las guarda AutoCAD: plantilla real del
    estudio, 31-12), y ezdxf las da por apagadas: no dibuja lo que se ve por ellas ni sabe cuál es la de la propia hoja.
    La de la hoja es la de `id` 1 o, si no hay, la primera (la que AutoCAD crea con la presentación); las demás se
    encienden por orden, salvo las apagadas a propósito. `status` -1 (encendida pero fuera de la pantalla de AutoCAD)
    también se imprime."""
    from ezdxf.lldxf.const import VSF_TURN_VIEWPORT_OFF
    vps = list(lay.query('VIEWPORT'))
    if not vps:
        return
    hoja = next((vp for vp in vps if vp.dxf.get('id', 0) == 1), vps[0])
    hoja.dxf.id, hoja.dxf.status = 1, 1
    orden = 2
    for vp in vps:
        if vp is hoja:
            continue
        if vp.dxf.get('id', 0) in (0, 1):
            vp.dxf.id = orden
        vp.dxf.status = 0 if vp.dxf.get('flags', 0) & VSF_TURN_VIEWPORT_OFF else orden
        orden += 1


def _marcos_de_ventana(lay) -> None:
    """AutoCAD imprime el borde de cada ventana (salvo que su capa no se imprima o esté apagada); ezdxf no lo dibuja.
    Se añade a la presentación como un rectángulo en la capa y el color de la ventana, solo en memoria: el DXF no se guarda."""
    for vp in lay.query('VIEWPORT'):
        if vp.dxf.get('id', 0) == 1 or vp.dxf.width <= 0 or vp.dxf.height <= 0:
            continue                       # la ventana de la propia hoja, no se dibuja
        cx, cy = vp.dxf.center.x, vp.dxf.center.y
        w, h = vp.dxf.width / 2, vp.dxf.height / 2
        if vp.dxf.layer not in lay.doc.layers:
            lay.doc.layers.add(vp.dxf.layer)   # AutoCAD la da por creada (color 7, se imprime); ezdxf la pinta en blanco
        # AutoCAD lo imprime con el trazo más fino (0 mm), no con el grosor por defecto de la capa
        atributos = {'layer': vp.dxf.layer, 'color': vp.dxf.get('color', 256), 'lineweight': 0}
        lay.add_lwpolyline([(cx - w, cy - h), (cx + w, cy - h), (cx + w, cy + h), (cx - w, cy + h)], close=True,
                           dxfattribs=atributos)


def _avisar_fuentes(doc) -> None:
    """Las fuentes SHX de los estilos de texto que no están en este equipo: ezdxf las cambia por la TTF más parecida."""
    from ezdxf.fonts import fonts
    faltan = sorted({st.dxf.font for st in doc.styles if st.dxf.font and fonts.is_shx_font_name(st.dxf.font)
                     and not fonts.font_manager.has_font(st.dxf.font)})
    if faltan:
        print(f'¡Ojo! Fuentes SHX que no están en este equipo: {", ".join(faltan)}; se imprimen con la TTF más '
              'parecida.', file=sys.stderr)


def _contexto(doc, tabla):
    """El contexto de dibujo de ezdxf con una corrección: ezdxf toma el grosor del `.ctb` solo si el objeto tiene color
    propio, y AutoCAD lo toma del color ya resuelto (el de la capa en «PorCapa», el del bloque en «PorBloque»). Todo lo
    de Croquis va «PorCapa», así que sin esto el `.ctb` no cambiaría ningún grosor. El color sí lo resuelve bien.
    export_mode: las capas marcadas «no imprimir» no salen, como en AutoCAD."""
    from ezdxf.addons import acadctb
    from ezdxf.addons.drawing import RenderContext

    class Contexto(RenderContext):
        def resolve_lineweight(self, entity, *, resolved_layer=None) -> float:
            aci = self.resolve_pen(entity, resolved_layer=resolved_layer)
            if 0 < aci < 256 and self.plot_styles[aci].lineweight != acadctb.OBJECT_LINEWEIGHT:
                return max(0.01, self.plot_styles.get_lineweight(aci))
            return super().resolve_lineweight(entity, resolved_layer=resolved_layer)

    return Contexto(doc, ctb=tabla, export_mode=True) if tabla else RenderContext(doc, export_mode=True)


def _imprimir_ezdxf(dxf: Path, laminas, carpeta: Path, plumillas) -> list[Path]:
    """Cada hoja como la imprime AutoCAD con «Presentación» como área: el papel de la presentación, el origen del
    papel en la esquina del área imprimible (márgenes más desfase de origen) y la escala de la presentación
    (`scale_numerator` mm por `scale_denominator` unidades), sin encajar el dibujo a la página."""
    import ezdxf
    from ezdxf.addons.drawing import Frontend, config, layout, pymupdf
    from ezdxf.math import BoundingBox2d

    doc = ezdxf.readfile(dxf)
    _avisar_fuentes(doc)
    tablas = {}
    cfg = config.Configuration(background_policy=config.BackgroundPolicy.WHITE,
                               color_policy=config.ColorPolicy.COLOR,
                               lineweight_policy=config.LineweightPolicy.ABSOLUTE)
    pdfs = []
    for lam in laminas:
        lay = doc.layouts.get(lam)
        d = lay.dxf_layout.dxf
        if d.plot_rotation:
            raise NotImplementedError(f'{lam}: hoja girada ({d.plot_rotation * 90}°), aún no se imprime sin AutoCAD')
        ruta_ctb = _ruta_plumillas(lay, plumillas)
        if ruta_ctb is None:
            print(f'¡Ojo! {lam}: sin plumillas del estudio (falta «plumillas» en la configuración); se imprime con el '
                  'grosor y el color de cada objeto.', file=sys.stderr)
        elif ruta_ctb not in tablas:
            tablas[ruta_ctb] = leer_ctb(ruta_ctb)
        tabla = tablas.get(ruta_ctb)
        mm = _escala_mm(lam, d)
        ancho = d.paper_width - d.left_margin - d.right_margin
        alto = d.paper_height - d.bottom_margin - d.top_margin
        x0, y0 = -d.plot_origin_x_offset / mm, -d.plot_origin_y_offset / mm
        if d.plot_type == 4:                      # «Ventana»: su esquina al origen, o centrada en lo imprimible
            # (lo que queda fuera de la ventana pero dentro del papel también sale; AutoCAD lo recorta)
            wx1, wx2 = sorted((d.plot_window_x1, d.plot_window_x2))
            wy1, wy2 = sorted((d.plot_window_y1, d.plot_window_y2))
            if d.plot_layout_flags & 4:
                x0, y0 = wx1 - (ancho / mm - (wx2 - wx1)) / 2, wy1 - (alto / mm - (wy2 - wy1)) / 2
            else:
                x0, y0 = wx1 + x0, wy1 + y0
        caja = BoundingBox2d([(x0, y0), (x0 + ancho / mm, y0 + alto / mm)])
        pagina = layout.Page(d.paper_width, d.paper_height, layout.Units.mm,
                             margins=layout.Margins(top=d.top_margin, right=d.right_margin,
                                                    bottom=d.bottom_margin, left=d.left_margin))
        ajustes = layout.Settings(fit_page=False, scale=mm, crop_at_margins=True, min_stroke_width=0)
        _activar_ventanas(lay)
        _marcos_de_ventana(lay)
        fondo = pymupdf.PyMuPdfBackend()
        Frontend(_contexto(doc, tabla), fondo, config=cfg).draw_layout(lay)
        pdf = _nombre_pdf(dxf, carpeta, lam)
        pdf.write_bytes(fondo.get_pdf_bytes(pagina, settings=ajustes, render_box=caja))
        pdfs.append(pdf)
    return pdfs


if __name__ == '__main__':
    args = sys.argv[1:]
    motor = None
    if args[:1] == ['--motor']:
        motor, args = args[1], args[2:]
    for p in imprimir(args[0], args[1:], motor=motor):
        print(p)
