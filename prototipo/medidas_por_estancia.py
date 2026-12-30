"""Cuenta de medidas de láser por estancia (paso 4 del diseño) sobre la vivienda inventada de seis estancias.

El método pide, por estancia, sus dos luces (largo y ancho, de pared a pared); con ellas y las escuadras queda
acotada la planta. Se calculan sobre el plano nominal de `prueba_vivienda` y se imprimen en una tabla.

    python medidas_por_estancia.py
"""
from __future__ import annotations

from prueba_vivienda import NOMINAL


def luces(esquinas):
    """Las dos luces (en x y en y) de una estancia rectangular, en metros."""
    xs = [p[0] for p in esquinas.values()]
    ys = [p[1] for p in esquinas.values()]
    return (max(xs) - min(xs), max(ys) - min(ys))


def medidas_por_estancia(nominal=NOMINAL):
    """{estancia: [luz, luz]}: cada luz es una medida de láser que pide el método."""
    return {nombre: list(luces(esq)) for nombre, esq in nominal.items()}


def tabla(medidas):
    filas = [f'{"Estancia":<16}{"Luz 1 (m)":>10}{"Luz 2 (m)":>10}{"Medidas":>9}']
    for nombre, ls in medidas.items():
        filas.append(f'{nombre:<16}{ls[0]:>10.2f}{ls[1]:>10.2f}{len(ls):>9}')
    filas.append(f'{"TOTAL":<16}{"":>20}{sum(len(v) for v in medidas.values()):>9}')
    return '\n'.join(filas)


if __name__ == '__main__':
    print(tabla(medidas_por_estancia()))
