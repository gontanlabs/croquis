"""«todo.py --paso4»: el paso 4 se pasa a cada casa ya pasada y el informe trae una línea por casa (datos inventados)."""

from banco.todo import informe, lineas_paso4, pasar_paso4


def _todo():
    return {'1': {'variantes': {}}, '2': {'variantes': {}}, '3': {'error': 'x'}}


def test_pasa_paso4_solo_a_casas_pasadas(tmp_path):
    llamadas = []

    def falso(c):
        llamadas.append(c.name)
        if c.name == '2':
            raise ValueError('sin faro')
        return {'1': 2.04}

    todo = _todo()
    pasar_paso4(todo, tmp_path, falso)
    assert llamadas == ['1', '2']
    assert todo['1']['paso4'] == {'1': 2.0}
    assert 'ValueError' in todo['2']['paso4']['error']
    assert 'paso4' not in todo['3']


def test_informe_trae_una_linea_por_casa():
    todo = _todo()
    todo['1']['paso4'] = {'a': 2.0, 'b': 3.5}
    todo['2']['paso4'] = {'error': 'boom'}
    assert len(lineas_paso4(todo).splitlines()) == 2
    texto = informe(todo)
    assert '## Paso 4' in texto
    assert '1: paso 4 peor error 3.5 mm en 2 estancia(s) (dentro de ±5 mm)' in texto
    assert '2: paso 4 falló' in texto


def test_informe_sin_paso4_no_lo_menciona():
    assert 'Paso 4' not in informe(_todo())
