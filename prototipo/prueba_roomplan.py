"""Láminas EA.01–EA.04 de un escaneo de RoomPlan (OpenPlan3D Capture), con la plantilla del estudio.

    python prueba_roomplan.py <room.json> <salida.dxf> [nombre]
"""
import datetime
import sys


import roomplan
from imprimir import imprimir
from planos import laminas
from vistas import elegir, sin_vista


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    r = roomplan.leer(sys.argv[1])
    pl0 = roomplan.importar(r)
    seccion, alzado = elegir(pl0)
    for t in sin_vista(pl0, seccion, alzado):
        print(f'¡Ojo! {t}: no sale acotada en ninguna sección ni alzado.')
    caj = {'fecha': datetime.date.today().strftime('%d/%m/%Y'), 'promotor': '', 'referencia': '',
           'direccion': sys.argv[3] if len(sys.argv) > 3 else 'Escaneo con iPad'}
    hojas = []
    dxf = laminas(None, sys.argv[2], caj, seccion, alzado, crear_planta=lambda d: roomplan.importar(r, d), hojas=hojas)
    for p in imprimir(dxf, hojas):
        print(p)
