"""Una plantilla de estudio mínima, para probar las láminas sin la del estudio (que vive fuera del repo, en ~/.croquis).

Lo justo que lee `planos.laminas`: las capas y estilos de `estudio.ejemplo.json`, las cuatro presentaciones (A3) con
una ventana cada una y el bloque del cajetín con sus atributos. No se parece a la de ningún estudio.

    from plantilla_minima import crear
    conf = crear(Path('salida/plantilla-minima.dxf'))     # la configuración, con «plantilla» apuntando al DXF
"""
from __future__ import annotations

import json
from pathlib import Path

import ezdxf

EJEMPLO = Path(__file__).resolve().parent / 'estudio.ejemplo.json'


def crear(ruta: Path) -> dict:
    conf = json.loads(EJEMPLO.read_text(encoding='utf-8'))
    conf.pop('_nota', None)
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    doc = ezdxf.new('R2018', setup=True)
    capas = list(conf['capas'].values()) + list(conf['capas_alzado'].values()) + [conf['cuadro']['capa']]
    for c in capas:
        if c not in doc.layers:
            doc.layers.add(c)
    doc.styles.add(conf['estilo_texto'], font='arial.ttf')
    doc.dimstyles.new(conf['estilo_cota'], dxfattribs={'dimtxt': 0.1, 'dimasz': 0.08, 'dimexe': 0.05,
                                                       'dimexo': 0.05, 'dimgap': 0.03, 'dimdec': 2, 'dimtxsty': conf['estilo_texto']})
    caj = conf['cajetin']
    blk = doc.blocks.new(caj['bloque'])
    blk.add_lwpolyline([(0, 0), (18, 0), (18, 4), (0, 4)], close=True)
    for i, etiqueta in enumerate(caj['campos'].values()):
        blk.add_attdef(etiqueta, (0.5, 3.3 - i * 0.7), dxfattribs={'height': 0.3})
    for clave, nombre in conf['laminas'].items():
        lay = doc.layouts.new(nombre)
        # A3 apaisado para «DWG To PDF»; la presentación va en cm (1 unidad = 10 mm), como la de los estudios
        lay.page_setup(size=(420, 297), units='mm', scale=(10, 1), name='ISO_full_bp_A3', device='DWG To PDF.pc3')
        vp = lay.add_viewport(center=(21, 17.5), size=(38, 22), view_center_point=(0, 0), view_height=11)  # sobre el cajetín
        if clave == 'distribucion':          # la distribución, sin cotas (como en la plantilla de un estudio)
            vp.frozen_layers = [conf['capas']['cotas']]
        lay.add_blockref(caj['bloque'], (22, 0.5)).add_auto_attribs({e: '' for e in caj['campos'].values()})
    doc.saveas(ruta)
    conf['plantilla'] = str(ruta)
    return conf
