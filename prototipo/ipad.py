"""Escaneos del iPad (OpenPlan3D Capture / RoomPlan) en Croquis: recibir el zip, planta, medidas guiadas y planos.

Medidas que se piden (con el láser apoyado en una pared y apuntando a la de enfrente, sin buscar esquinas):
- en cada estancia, sus dos luces (largo y ancho) y la altura libre;
- en cada puerta entre estancias, el grosor del tabique (con cinta);
- una vez, el grosor de la fachada en una ventana;
- en cada estancia, si tiene huecos, pilares o vigas que el escáner no ve.
"""
from __future__ import annotations

import datetime
import json
import os
import re
import shutil
import threading
import unicodedata
import zipfile
from pathlib import Path

from shapely.geometry import Point

import roomplan


# Quien lee y reescribe `estado.json` (el iPad al contestar, los planos al apartar las sospechosas, el panel con el
# cajetín) lo hace con este cerrojo: si no, una respuesta del iPad podía perderse a mitad de sacar los planos.
CERROJO = threading.RLock()

# Lo del cajetín que el estudio rellena por vivienda en el panel (la fecha es la del día en que salen los planos).
CAJETIN = ('promotor', 'referencia', 'direccion')


def _estado(c: Path) -> dict:
    with CERROJO:                                         # nunca a mitad de que otro lo reescriba
        return json.loads((c / 'estado.json').read_text(encoding='utf-8'))


def _guardar_estado(c: Path, estado: dict) -> None:
    with CERROJO:
        (c / 'estado.json').write_text(json.dumps(estado, ensure_ascii=False, indent=1), encoding='utf-8')


def cajetin(estado: dict) -> dict:
    """Promotor, referencia y dirección del cajetín: los del panel o, si no se han puesto, vacíos y el nombre."""
    caj = estado.get('cajetin') or {}
    return {'promotor': caj.get('promotor', ''), 'referencia': caj.get('referencia', ''),
            'direccion': caj.get('direccion', estado.get('nombre', ''))}


def _slug(t):
    s = unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-') or 'vivienda'


def recibir(datos: Path, zip_: Path, nombre: str):
    ident = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    carpeta = datos / _slug(nombre) / 'ipad' / ident
    carpeta.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_) as z:
        nombres = z.namelist()
        room = None
        if 'manifest.json' in nombres:
            man = json.loads(z.read('manifest.json'))
            for f in man.get('files', []):
                if f.get('role') == 'original-geometry-json':
                    room = z.read(f['archivePath'])
        if room is None:
            raise ValueError('El zip no trae el modelo del escaneo (room.json). Exporta desde OpenPlan3D Capture '
                             'la captura completa.')
        (carpeta / 'room.json').write_bytes(room)
    shutil.move(str(zip_), carpeta / 'escaneo.zip')
    estado = {'nombre': nombre, 'id': f'{_slug(nombre)}/ipad/{ident}', 'respuestas': {}}
    (carpeta / 'estado.json').write_text(json.dumps(estado, ensure_ascii=False, indent=1), encoding='utf-8')
    return vista(datos, estado['id'])


def _carpeta(datos, ident):
    c = (datos / ident).resolve()
    if datos.resolve() not in c.parents:
        raise ValueError('escaneo desconocido')
    return c


def vista(datos: Path, ident: str):
    c = _carpeta(datos, ident)
    estado = _estado(c)
    hechas = estado['respuestas']
    r = roomplan.leer(c / 'room.json')
    pl = roomplan.importar(r, giros=giros(hechas))           # con las paredes torcidas que ya ha contestado
    tareas = _tareas(pl, r)
    ids = {t['id'] for t in tareas}
    # Una pared contestada «Recta» o «No hay pared» ya no sale torcida ni pide su giro: cuenta igual, como hecha
    giros_hechos = [k for k in hechas if k.startswith('giro:') and k not in ids]
    return {
        'id': ident, 'nombre': estado['nombre'],
        'estancias': {n: [list(map(lambda v: round(v, 3), q)) for q in e.exterior.coords] for n, e in pl.estancias.items()},
        'macizo': _poligonos(pl.macizo),
        'puertas': [[list(map(float, q)) for q in p['jambas']] for p in pl.puertas],
        'ventanas': [[list(map(float, q)) for q in v['dentro']] for v in pl.ventanas],
        'tareas': [t for t in tareas if t['id'] not in hechas], 'total': len(ids) + len(giros_hechos),
        'hechas': sum(k in ids for k in hechas) + len(giros_hechos),
    }


def _poligonos(g):
    gs = list(g.geoms) if hasattr(g, 'geoms') else [g]
    return [[[round(x, 3), round(y, 3)] for x, y in p.exterior.coords] for p in gs if not p.is_empty]


def giros(respuestas):
    """Las respuestas `giro:<id de la pared>` del iPad, para `roomplan.importar(giros=…)`."""
    return {k.split(':', 1)[1]: v for k, v in (respuestas or {}).items() if k.startswith('giro:')}


def _tareas(pl, r=None):
    t = []
    # Primero, las paredes torcidas (el escaneo hace diagonales falsas): la respuesta cambia las luces que se piden
    con_hueco = {d.get('parentIdentifier') for k in ('doors', 'openings', 'windows') for d in (r or {}).get(k, [])}
    for p in pl.paredes:
        ids = [i for i in p.ids if i]
        if not roomplan.torcida(p) or not ids:           # las de RoomPlan (no los puentes, que no tienen id)
            continue
        m = Point(*((p.a + p.b) / 2))
        est = min(pl.estancias, key=lambda n: pl.estancias[n].distance(m)) if pl.estancias else None
        opciones = [roomplan.DIAGONAL, roomplan.RECTA] + ([] if con_hueco & set(ids) else [roomplan.NO_HAY])
        t.append({'id': f'giro:{ids[0]}', 'estancia': est, 'tipo': 'opcion', 'segmento': [list(p.a), list(p.b)],
                  'texto': f'Esta pared sale torcida en el escaneo ({p.largo:.2f} m). ¿Cómo es?'.replace('.', ',', 1),
                  'ayuda': 'Mírala: el escáner a veces tuerce una pared recta, sobre todo junto a una puerta.',
                  'opciones': opciones})
    for n, e in sorted(pl.estancias.items(), key=lambda kv: -kv[1].area):
        if n.startswith('ARMARIO'):
            continue
        lx, ly = roomplan.luz(e, 0), roomplan.luz(e, 1)       # el mismo segmento que usa el ajuste (fase1)
        if lx:
            t.append({'id': f'luz-x:{n}', 'estancia': n, 'tipo': 'numero', 'segmento': [[lx[0], lx[2]], [lx[1], lx[2]]],
                      'texto': f'{n.capitalize()}: luz de pared a pared en esta dirección',
                      'ayuda': f'El escáner dice {lx[1] - lx[0]:.2f} m. Apoya el láser en una pared, por donde no haya muebles, y apunta a la de enfrente.'.replace('.', ',', 1)})
        if ly:
            t.append({'id': f'luz-y:{n}', 'estancia': n, 'tipo': 'numero', 'segmento': [[ly[2], ly[0]], [ly[2], ly[1]]],
                      'texto': f'{n.capitalize()}: luz de pared a pared en esta otra dirección',
                      'ayuda': f'El escáner dice {ly[1] - ly[0]:.2f} m.'.replace('.', ',', 1)})
        t.append({'id': f'altura:{n}', 'estancia': n, 'tipo': 'numero', 'segmento': None,
                  'texto': f'{n.capitalize()}: altura libre (suelo a techo)',
                  'ayuda': f'El escáner dice {pl.viv.datos["estancias"][n]["altura"]:.2f} m. Si hay falso techo o viga, la altura más baja.'.replace('.', ',', 1)})
        t.append({'id': f'huecos:{n}', 'estancia': n, 'tipo': 'opcion', 'segmento': None,
                  'texto': f'{n.capitalize()}: ¿tiene huecos, pilares o vigas?', 'opciones': ['No', 'Sí']})
    for i, p in enumerate(pl.puertas):
        if p.get('grosor', 0) < 0.2:
            t.append({'id': f'grosor:{i}', 'estancia': p['estancia'], 'tipo': 'numero', 'segmento': [list(p['jambas'][0]), list(p['jambas'][1])],
                      'texto': 'Grosor del tabique en esta puerta', 'ayuda': 'Con cinta, de cara a cara de la pared, en la jamba.'})
    if pl.ventanas:
        v = pl.ventanas[0]
        t.append({'id': 'fachada', 'estancia': v['estancia'], 'tipo': 'numero', 'segmento': [list(v['dentro'][0]), list(v['dentro'][1])],
                  'texto': 'Grosor de la fachada en esta ventana', 'ayuda': 'Con cinta, de la cara interior a la exterior.'})
    for tt in t:
        if tt.get('segmento'):
            tt['segmento'] = [[float(a), float(b)] for a, b in tt['segmento']]
    return t


def responder(datos: Path, pedido):
    c = _carpeta(datos, pedido['id'])
    with CERROJO:
        estado = _estado(c)
        estado['respuestas'][pedido['tarea']] = pedido['valor']
        _guardar_estado(c, estado)
    return vista(datos, pedido['id'])


def planos(datos: Path, ident: str, conf: dict | None = None):
    """Planos de un escaneo. `conf`: la configuración del estudio (si no, `~/.croquis/estudio.json`)."""
    import estudio
    import imprimir
    import planos as _planos
    from fase1 import ajustar
    from vistas import elegir, sin_vista
    c = _carpeta(datos, ident)
    estado = _estado(c)
    r = roomplan.leer(c / 'room.json')
    aj = ajustar(r, estado.get('respuestas', {}))          # las medidas del láser, al modelo (fase 1)
    pl = roomplan.importar(r, ajuste=aj)
    seccion, alzado = elegir(pl)
    caj = {'fecha': datetime.date.today().strftime('%d/%m/%Y'), **cajetin(estado)}
    conf = conf or estudio.leer_config()
    hojas = []
    dxf = _planos.laminas(None, c / 'estado-actual.dxf', caj, seccion, alzado, conf=conf,
                          crear_planta=lambda d: roomplan.importar(r, d, ajuste=aj), hojas=hojas)
    ctb = os.path.expanduser(conf.get('plumillas') or '')
    pdfs = imprimir.imprimir(dxf, hojas, **({'plumillas': ctb} if ctb and Path(ctb).is_file() else {}))
    base = c.relative_to(datos.resolve()).as_posix()
    # Las luces que no cuadran no han entrado en el ajuste (sus cotas llevan «≈»): se quitan de las respuestas para
    # que el iPad las vuelva a pedir, y se guardan aparte. Las que no acaban en paredes a escuadra no se repiten: medir
    # otra vez no cambiaría nada
    otra_vez = [s_ for s_ in aj['sospechosas'] if not s_.get('sin_cara')]
    if otra_vez:
        usadas = estado.get('respuestas', {})
        with CERROJO:                     # releído: lo contestado mientras salían los planos se queda
            estado = _estado(c)
            # una medida corregida en el iPad mientras tanto ya no es la que no cuadraba: se queda la nueva
            otra_vez = [s_ for s_ in otra_vez if estado['respuestas'].get(s_['id']) == usadas.get(s_['id'])]
            for s_ in otra_vez:
                estado['respuestas'].pop(s_['id'], None)
            estado.setdefault('sospechosas', []).extend(otra_vez)
            _guardar_estado(c, estado)
    return {'pdfs': [f'/planos/{base}/{p.name}' for p in pdfs], 'sospechosas': aj['sospechosas'],
            'sin_vista': sin_vista(pl, seccion, alzado),
            'vista': vista(datos, ident)}
