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
