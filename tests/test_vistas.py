"""Secciones y alzados elegidos solos (`prototipo/vistas.py`, C-007): ninguna medida queda por obtener."""
import pytest

pytest.importorskip('shapely', reason='necesita shapely (ver requirements-ci.txt)')

import fase1  # noqa: E402
import roomplan  # noqa: E402
import test_fase1 as base  # noqa: E402
import vistas  # noqa: E402


def _planta():
    r = base.escaneo()
    return roomplan.importar(r, ajuste=fase1.ajustar(r, base.respuestas()))


def test_nada_queda_por_acotar_en_el_piso():
    pl = _planta()
    secciones, alzados = vistas.elegir(pl)
    assert vistas.pendientes(pl, secciones, alzados) == set()
    assert {s['mirando'] for s in secciones} == {(1, 0), (0, 1)}       # una en cada dirección
    assert [s['titulo'] for s in secciones] == ["Sección A-A'", "Sección B-B'"][:len(secciones)]
    assert any(a['estancia'] == 'BAÑO' for a in alzados)               # alzado de cada baño (C-006)


def test_con_una_sola_seccion_quedan_pendientes():
    pl = _planta()
    secciones, _ = vistas.elegir(pl)
    falta = vistas.pendientes(pl, secciones[:1], [])
    assert falta and falta <= vistas.todo(pl)


def test_el_alzado_cubre_los_huecos_de_su_pared():
    pl = _planta()
    _, alzados = vistas.elegir(pl)
    for a in alzados:
        puertas, ventanas = vistas.huecos_de_pared(pl, *a['pared'])
        assert vistas.cubre_alzado(pl, a['estancia'], a['pared']) == (
            {('altura', a['estancia'])} | {('puerta', i) for i in puertas} | {('ventana', i) for i in ventanas})


def test_ninguna_seccion_va_pegada_a_una_pared():
    pl = _planta()
    for s in vistas.elegir(pl)[0]:
        k = 0 if s['mirando'] == (1, 0) else 1
        c = s['linea'][0][k]
        assert all(abs(p.a[k] - c) >= 0.15 for p in pl.paredes if abs(p.a[k] - p.b[k]) < 1e-6)


def test_repartir_en_filas_y_hojas_sin_montarse():
    import planos
    cajas = [(5.0, 3.0)] * 7
    hojas = planos._repartir(cajas, 19.0, 7.0)
    assert sum(map(len, hojas)) == 7 and len(hojas) == 2
    for hoja in hojas:
        rect = [(x, y, x + cajas[i][0], y + cajas[i][1]) for i, x, y in hoja]
        assert all(x1 <= 19.0 and y1 <= 7.0 for _, _, x1, y1 in rect)
        for k, a in enumerate(rect):
            for b in rect[k + 1:]:
                assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], (a, b)


def test_laminas_con_todas_las_vistas_y_una_copia_si_no_caben(tmp_path):
    import ezdxf
    import planos
    from plantilla_minima import crear
    conf = crear(tmp_path / 'plantilla.dxf')
    r = base.escaneo()
    aj = fase1.ajustar(r, base.respuestas())
    pl = roomplan.importar(r, ajuste=aj)
    secciones, alzados = vistas.elegir(pl)
    alzados = alzados * 6                         # más de los que caben en una lámina a 1/50
    hojas, avisos = [], []
    dxf = planos.laminas(None, tmp_path / 'ea.dxf', {}, secciones, alzados, conf=conf, avisos=avisos, hojas=hojas,
                         crear_planta=lambda d: roomplan.importar(r, d, ajuste=aj))
    doc = ezdxf.readfile(dxf)
    assert not doc.audit().has_errors
    alzado = conf['laminas']['alzado']
    copias = [h for h in hojas if h.startswith(alzado + ' (')]
    assert copias and hojas[:2] == [conf['laminas']['distribucion'], conf['laminas']['cotas']]
    for h in hojas:
        vps = list(doc.layouts.get(h).query('VIEWPORT'))
        assert vps and (h not in copias or vps[0].dxf.id == 1)    # en la copia, primero la ventana del papel
    titulos = [t.text for t in doc.modelspace().query('MTEXT')]
    for v in secciones + alzados:
        assert v['titulo'] in titulos
    assert not [a for a in avisos if isinstance(a, dict)]       # ninguna vista más grande que su lámina


# --- Lo que señaló el revisor (31-12) -------------------------------------------------------------------------------

def _con(puertas=(), ventanas=(), fachada=0.30):
    """El piso de `test_fase1` con más puertas o ventanas: (pared, centro a lo largo, ancho, alto, y del centro)."""
    r = base.escaneo()
    for k, (pared, t, w, h, y) in enumerate(puertas):
        r['doors'].append(base._sobre(pared, t, w, h, y, f'puerta-x{k}', pared))
    for k, (pared, t, w, h, y) in enumerate(ventanas):
        r['windows'].append(base._sobre(pared, t, w, h, y, f'ventana-x{k}', pared))
    res = base.respuestas()
    res['fachada'] = fachada
    pl0 = roomplan.importar(r)
    for i in range(len(pl0.puertas)):
        res.setdefault(f'grosor:{i}', 0.10)
    return roomplan.importar(r, ajuste=fase1.ajustar(r, res))


def _paralelo(linea, a, b):
    import numpy as np
    d = np.subtract(linea[1], linea[0]); e = np.subtract(b, a)
    return abs(d[0] * e[1] - d[1] * e[0]) / (np.linalg.norm(d) * np.linalg.norm(e)) < 0.5


@pytest.mark.parametrize('fachada', [0.30, 0.45])
def test_ninguna_seccion_va_por_dentro_de_un_muro_ni_de_un_hueco(fachada):
    from shapely.geometry import LineString
    # Puertas de balcón en las dos fachadas largas del salón y una ventana en la de abajo
    pl = _con(puertas=[('abajo', 1.2, 0.80, 2.10, 1.05), ('arriba', 2.5, 0.80, 2.10, 1.05)],
              ventanas=[('abajo', 3.5, 1.00, 1.20, 1.50)], fachada=fachada)
    grueso = max(fachada, 0.10) + 0.05
    for s in vistas._candidatas(pl, True) + vistas._candidatas(pl, False):     # todas, no solo las elegidas
        s['titulo'] = s['linea']
        ls = LineString(s['linea'])
        g = ls.intersection(pl.macizo)
        for trozo in (g.geoms if hasattr(g, 'geoms') else [g]):
            assert trozo.length <= grueso, (s['titulo'], trozo.length)       # cruza los muros, no va por dentro
        for pu in pl.puertas:
            if ls.intersection(pu['poligono']).length > 0.01:
                assert not _paralelo(s['linea'], *pu['jambas']), s['titulo']
        for v in pl.ventanas:
            if ls.intersection(v['poligono']).length > 0.01:
                assert not _paralelo(s['linea'], *v['dentro']), s['titulo']


def test_una_seccion_a_lo_largo_de_un_hueco_no_lo_cubre():
    pl = _con(puertas=[('abajo', 1.2, 0.80, 2.10, 1.05)])
    i = len(pl.puertas) - 1
    (_, y0), (_, y1) = pl.puertas[i]["jambas"]
    y = (y0 + y1) / 2 + 0.05                       # por dentro del hueco, a lo largo de la fachada
    assert ('puerta', i) not in vistas.cubre_seccion(pl, [(-1.0, y), (9.0, y)])


def _cotas_verticales(msp):
    """(z0, z1) de cada cota vertical dibujada con base en (0, 0)."""
    out = []
    for d in msp.query('DIMENSION'):
        p1, p2 = d.dxf.defpoint2, d.dxf.defpoint3
        if abs(p1[0] - p2[0]) < 1e-6 and abs(p1[1] - p2[1]) > 1e-6:
            out.append(tuple(sorted((round(p1[1], 3), round(p2[1], 3)))))
    return out


def _dibujar(pl, vista):
    import ezdxf
    import planos
    from plantilla_minima import crear
    import tempfile
    from pathlib import Path
    conf = crear(Path(tempfile.mkdtemp()) / 'plantilla.dxf')
    doc = ezdxf.new(setup=True)
    for capa in {*conf['capas'].values(), *conf['capas_alzado'].values()}:
        if capa not in doc.layers:
            doc.layers.add(capa)
    if conf['estilo_cota'] not in doc.dimstyles:
        doc.dimstyles.new(conf['estilo_cota'])
    msp = doc.modelspace()
    if 'linea' in vista:
        planos.dibujar_seccion(msp, pl, conf, vista['linea'], (0.0, 0.0), vista['mirando'])
    else:
        planos.dibujar_alzado(msp, pl, conf, vista['estancia'], vista['pared'], (0.0, 0.0))
    return _cotas_verticales(msp)


def _extremos(cotas):
    return {z for c in cotas for z in c}


def test_lo_que_cubre_cada_vista_sale_acotado_en_su_dibujo():
    pl = _con(ventanas=[('der', 1.5, 1.00, 1.20, 1.50)])
    secciones, alzados = vistas.elegir(pl)
    for v in secciones + alzados:
        cubre = (vistas.cubre_seccion(pl, v['linea']) if 'linea' in v
                 else vistas.cubre_alzado(pl, v['estancia'], v['pared']))
        cotas = _dibujar(pl, v)
        for k, i in cubre:
            if k == 'puerta':
                assert (0.0, round(pl.puertas[i]['altura'], 3)) in cotas or (
                    round(pl.puertas[i]['altura'], 3) in _extremos(cotas)), (v['titulo'], k, i)
            elif k == 'ventana':
                w = pl.ventanas[i]
                assert {round(w['antepecho'], 3), round(w['dintel'], 3)} <= _extremos(cotas), (v['titulo'], k, i)


def test_el_alzado_acota_el_dintel_que_pasa_del_techo():
    # Ventana del escaneo con el dintel a 2,58 en una estancia que el láser mide de 2,50
    pl = _con(ventanas=[('der', 1.5, 1.00, 1.68, 1.74)])
    i = len(pl.ventanas) - 1
    w = pl.ventanas[i]
    assert w['dintel'] > pl.viv.datos['estancias'][w['estancia']]['altura']
    pared = next(ab for ab in vistas._lados(pl.estancias[w['estancia']]) if i in vistas.huecos_de_pared(pl, *ab)[1])
    a = {'estancia': w['estancia'], 'pared': pared}
    assert round(w['dintel'], 3) in _extremos(_dibujar(pl, a))


def test_las_ventanas_de_un_tabique_no_se_quedan_sin_vista():
    # Dos ventanas entre el dormitorio y el baño (un tendedero cerrado, por ejemplo), lejos una de otra: ningún alzado
    # las recoge y una sola sección no corta las dos
    pl = _con(ventanas=[('tab-h', 0.5, 0.40, 0.60, 1.80), ('tab-h', 2.6, 0.40, 0.60, 1.80)])
    secciones, alzados = vistas.elegir(pl)
    assert vistas.pendientes(pl, secciones, alzados) == set()


def test_lo_que_queda_sin_vista_se_dice_en_palabras():
    pl = _planta()
    secciones, alzados = vistas.elegir(pl)
    assert vistas.sin_vista(pl, secciones, alzados) == []
    textos = vistas.sin_vista(pl, secciones[:1], [])
    assert textos and all(t.startswith(('altura de ', 'puerta ', 'ventana ')) for t in textos)


def test_una_seccion_sin_titulo_lleva_su_rotulo(tmp_path):
    import ezdxf
    import planos
    from plantilla_minima import crear
    conf = crear(tmp_path / 'plantilla.dxf')
    r = base.escaneo()
    aj = fase1.ajustar(r, base.respuestas())
    pl = roomplan.importar(r, ajuste=aj)
    secciones, alzados = vistas.elegir(pl)
    s = {k: v for k, v in secciones[0].items() if k not in ('titulo', 'letra')}
    a = {k: v for k, v in alzados[0].items() if k != 'titulo'}
    dxf = planos.laminas(None, tmp_path / 'ea.dxf', {}, s, a, conf=conf,
                         crear_planta=lambda d: roomplan.importar(r, d, ajuste=aj))
    textos = [t.text for t in ezdxf.readfile(dxf).modelspace().query('MTEXT')]
    assert "Sección A-A'" in textos and 'Alzado interior' in textos


def test_las_cotas_de_una_seccion_no_se_montan_con_puertas_en_los_dos_extremos():
    # El dormitorio, cortado a lo largo por x = 6,55: puerta de balcón abajo y la del baño arriba
    pl = _con(puertas=[('abajo', 6.55, 0.80, 2.10, 1.05)])
    import ezdxf
    import planos
    from plantilla_minima import crear
    import tempfile
    from pathlib import Path
    conf = crear(Path(tempfile.mkdtemp()) / 'plantilla.dxf')
    doc = ezdxf.new(setup=True)
    for capa in {*conf['capas'].values(), *conf['capas_alzado'].values()}:
        if capa not in doc.layers:
            doc.layers.add(capa)
    msp = doc.modelspace()
    linea = [(6.55, -1.2), (6.55, 7.1)]
    assert {('puerta', 1), ('puerta', len(pl.puertas) - 1)} <= vistas.cubre_seccion(pl, linea)
    # Mirando hacia -x, las cotas de las dos puertas van por dentro del dormitorio, en sus dos extremos
    planos.dibujar_seccion(msp, pl, conf, linea, (0.0, 0.0), (-1, 0))
    lineas = []                                # (x de la línea de cota, z0, z1) de cada cota vertical
    for d in msp.query('DIMENSION'):
        p1, p2 = d.dxf.defpoint2, d.dxf.defpoint3
        if abs(p1[0] - p2[0]) < 1e-6:
            lineas.append((d.dxf.defpoint[0], *sorted((p1[1], p2[1]))))
    for k, (x, a, b) in enumerate(lineas):
        for x_, a_, b_ in lineas[k + 1:]:
            assert abs(x - x_) >= 0.15 or b <= a_ + 1e-6 or b_ <= a + 1e-6, ((x, a, b), (x_, a_, b_))
