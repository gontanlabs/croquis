"""Fase 1 de punta a punta con un piso inventado (sin datos de nadie): escaneo de RoomPlan con errores + láser → modelo
y láminas (spec `docs/specs/fase1.md`).

El piso, en caras interiores (m): SALÓN 5,00 × 5,90; DORMITORIO 3,00 × 4,00 y BAÑO 3,00 × 1,80 a su lado, separados
por tabiques de 10 cm; fachada alrededor. Las paredes del escaneo van de 1 a 4 cm fuera de su sitio.
"""
import json

import numpy as np
import pytest

pytest.importorskip('shapely', reason='la fase 1 necesita shapely (ver requirements-ci.txt)')
ezdxf = pytest.importorskip('ezdxf')

import fase1  # noqa: E402
import ipad  # noqa: E402
import roomplan  # noqa: E402

ALTO = 2.50
# Paredes en planta (x, y): de a a b, y el error del escaneo hacia su normal (m). Tabiques: su eje.
PAREDES = {
    'izq': ((0.0, 0.0), (0.0, 5.90), +0.02),
    'abajo': ((0.0, 0.0), (8.10, 0.0), -0.015),
    'arriba': ((0.0, 5.90), (8.10, 5.90), +0.03),
    'der': ((8.10, 0.0), (8.10, 5.90), -0.04),
    'tab-v': ((5.05, 0.0), (5.05, 5.90), +0.025),
    'tab-h': ((5.05, 4.05), (8.10, 4.05), -0.01),
}
VERDAD = {'SALÓN': (5.00, 5.90), 'DORMITORIO': (3.00, 4.00), 'BAÑO': (3.00, 1.80)}


def _transform(c_plano, u_plano, y):
    """Matriz de RoomPlan (columnas, 16 valores) para un objeto con centro y eje x en planta (mundo: x, y arriba, -z)."""
    u = np.array([u_plano[0], 0.0, -u_plano[1]])
    up = np.array([0.0, 1.0, 0.0])
    z = np.cross(u, up)
    T = np.eye(4)
    T[:3, 0], T[:3, 1], T[:3, 2] = u, up, z
    T[:3, 3] = [c_plano[0], y, -c_plano[1]]
    return T.T.reshape(-1).tolist()


def _sobre(nombre, centro_t, ancho, alto, y, ident, padre):
    a, b, _ = PAREDES[nombre]
    a, b = np.array(a), np.array(b)
    u = (b - a) / np.linalg.norm(b - a)
    c = a + u * centro_t
    return {'identifier': ident, 'parentIdentifier': padre, 'dimensions': [ancho, alto, 0],
            'transform': _transform(c, u, y), 'category': {}}


def escaneo(errores=True):
    walls = []
    for nombre, (a, b, e) in PAREDES.items():
        a, b = np.array(a), np.array(b)
        u = (b - a) / np.linalg.norm(b - a)
        n = np.array([-u[1], u[0]])
        c = (a + b) / 2 + (n * e if errores else 0)
        walls.append({'identifier': nombre, 'parentIdentifier': None, 'category': {'wall': {}},
                      'dimensions': [float(np.linalg.norm(b - a)), ALTO, 0], 'transform': _transform(c, u, ALTO / 2)})
    return {
        'walls': walls,
        'doors': [_sobre('tab-v', 2.0, 0.80, 2.03, 1.015, 'puerta-1', 'tab-v'),
                  _sobre('tab-h', 1.45, 0.70, 2.03, 1.015, 'puerta-2', 'tab-h')],
        'openings': [],
        'windows': [_sobre('izq', 3.0, 1.20, 1.20, 1.50, 'ventana-1', 'izq')],
        'floors': [{'transform': _transform((4.0, 3.0), (1.0, 0.0), 0.0), 'dimensions': [8.1, 5.9, 0]}],
        'sections': [{'label': 'livingRoom', 'center': [2.5, 0.0, -3.0]},
                     {'label': 'bedroom', 'center': [6.6, 0.0, -2.0]},
                     {'label': 'bathroom', 'center': [6.6, 0.0, -5.0]}],
        'objects': [],
    }


def respuestas():
    """Lo que el láser mide en la casa de verdad: las dos luces y la altura de cada estancia, los grosores en las
    puertas y la fachada."""
    pl = roomplan.importar(escaneo())
    res = {}
    for n, (lx, ly) in VERDAD.items():
        res[f'luz-x:{n}'], res[f'luz-y:{n}'], res[f'altura:{n}'] = lx, ly, ALTO
    for i, p in enumerate(pl.puertas):
        res[f'grosor:{i}'] = 0.10
    res['fachada'] = 0.30
    return res


def _medidas(pl):
    return {n: (e.bounds[2] - e.bounds[0], e.bounds[3] - e.bounds[1]) for n, e in pl.estancias.items()}


def test_el_escaneo_inventado_sale_como_el_piso_y_con_sus_errores():
    pl = roomplan.importar(escaneo())
    assert set(pl.estancias) == set(VERDAD)
    m = _medidas(pl)
    assert any(abs(m[n][k] - VERDAD[n][k]) > 0.01 for n in VERDAD for k in (0, 1))     # el escaneo se equivoca


def test_con_el_laser_cada_estancia_cumple():
    pl = fase1.planta(escaneo(), respuestas())
    m = _medidas(pl)
    for n, (lx, ly) in VERDAD.items():
        assert m[n][0] == pytest.approx(lx, abs=0.001), n
        assert m[n][1] == pytest.approx(ly, abs=0.001), n


def _cotas(pl):
    """[(estancia, largo, margen)] de cada lado que lleva cota en la planta."""
    from planos import COTA_MINIMA
    out = []
    for n, e in pl.estancias.items():
        pts = list(e.exterior.coords)[:-1]
        for a, b in zip(pts, pts[1:] + pts[:1]):
            largo = float(np.hypot(b[0] - a[0], b[1] - a[1]))
            if largo >= COTA_MINIMA:
                out.append((n, largo, pl.margen(a, b)))
    return out


def test_las_cotas_medidas_cumplen_y_las_otras_llevan_casi():
    from planos import CUMPLE, _texto_cota
    pl = fase1.planta(escaneo(), respuestas())
    cotas = _cotas(pl)
    assert cotas
    for n, largo, m in cotas:
        assert m is not None and m <= CUMPLE, (n, largo, m)
    # Sin la luz-x del dormitorio ni la del baño (que comparte sus dos paredes), sus cotas en x ya no son buenas
    res = respuestas(); del res['luz-x:DORMITORIO'], res['luz-x:BAÑO']
    pl = fase1.planta(escaneo(), res)
    e = pl.estancias['DORMITORIO']
    x0, y0, x1, y1 = e.bounds
    assert _texto_cota(pl, (x0, y0), (x1, y0)) == '≈<>'
    assert _texto_cota(pl, (x0, y0), (x0, y1)) == '<>'


def test_sin_medidas_el_modelo_es_el_escaneo_y_todo_lleva_casi():
    from planos import COTA_MINIMA, _texto_cota
    r = escaneo()
    m0, m1 = _medidas(roomplan.importar(r)), _medidas(fase1.planta(r, {}))
    for n in m0:
        assert m1[n] == pytest.approx(m0[n], abs=1e-9)
    pl = fase1.planta(r, {})
    for n, e in pl.estancias.items():
        pts = list(e.exterior.coords)[:-1]
        assert all(_texto_cota(pl, a, b) == '≈<>' for a, b in zip(pts, pts[1:] + pts[:1])
                   if np.hypot(b[0] - a[0], b[1] - a[1]) >= COTA_MINIMA)
    # Y una planta sin ajuste (las llamadas de antes) tampoco da ninguna cota por buena
    pl = roomplan.importar(r)
    assert pl.margen((0, 0), (1, 0)) is None


def test_una_luz_que_no_cuadra_se_avisa():
    res = respuestas(); res['luz-x:SALÓN'] = 5.40
    aj = fase1.ajustar(escaneo(), res)
    assert [s['id'] for s in aj['sospechosas']] == ['luz-x:SALÓN']


def test_dos_luces_que_se_contradicen_se_avisan():
    # Salón, dormitorio y baño comparten las paredes de arriba y abajo: con el tabique medido, 3 cm de más en el baño
    # no caben (el escaneo no lo nota: está dentro de sus 13 cm)
    res = respuestas(); res['luz-y:BAÑO'] = 1.83
    aj = fase1.ajustar(escaneo(), res)
    assert 'luz-y:BAÑO' in [s['id'] for s in aj['sospechosas']]
    assert all('modelo' in s for s in aj['sospechosas'])
    assert not fase1.ajustar(escaneo(), respuestas())['sospechosas']


def test_laminas_con_la_plantilla_minima(tmp_path):
    from plantilla_minima import crear
    conf = crear(tmp_path / 'plantilla.dxf')
    dxf, aj = fase1.laminas(escaneo(), respuestas(), tmp_path / 'estado-actual.dxf', conf=conf)
    doc = ezdxf.readfile(dxf)
    auditor = doc.audit()
    assert not auditor.has_errors, [str(e) for e in auditor.errors]
    for nombre in conf['laminas'].values():
        assert nombre in doc.layouts.names()
    msp = doc.modelspace()
    capas = conf['capas']
    assert len(msp.query(f'LINE[layer=="{capas["muro"]}"]')) > 0
    assert len(msp.query('DIMENSION')) > 0
    textos = [t.text for t in msp.query(f'MTEXT[layer=="{conf["cuadro"]["capa"]}"]')]
    assert 'TOTAL' in textos
    total = sum(lx * ly for lx, ly in VERDAD.values())
    assert any(t.replace(' m²', '') == f'{total:.2f}'.replace('.', ',') for t in textos), textos
    # Las cotas del modelo ajustado se dan por buenas: ninguna lleva «≈»
    assert not any('≈' in (d.dxf.text or '') for d in msp.query('DIMENSION'))


def test_ipad_planos_usa_las_respuestas_guardadas(tmp_path, monkeypatch):
    from plantilla_minima import crear
    conf = crear(tmp_path / 'plantilla.dxf')
    c = tmp_path / 'datos' / 'piso' / 'ipad' / '1'
    c.mkdir(parents=True)
    (c / 'room.json').write_text(json.dumps(escaneo()), encoding='utf-8')
    (c / 'estado.json').write_text(json.dumps({'nombre': 'Piso inventado', 'respuestas': respuestas()}),
                                   encoding='utf-8')
    hechos = {}

    def laminas(viv, salida, caj, seccion, alzado, conf=None, crear_planta=None):
        hechos['planta'] = crear_planta((0.0, 0.0))
        return salida
    import planos
    monkeypatch.setattr(planos, 'laminas', laminas)
    monkeypatch.setattr('estudio.leer_config', lambda *a: conf)
    monkeypatch.setattr('imprimir.imprimir', lambda dxf, nombres: [])
    ipad.planos(tmp_path / 'datos', 'piso/ipad/1')
    m = _medidas(hechos['planta'])
    for n, (lx, ly) in VERDAD.items():
        assert m[n][0] == pytest.approx(lx, abs=0.001), n
