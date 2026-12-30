"""Servidor local de la app de Croquis (solo en este PC: 127.0.0.1; con --red, también en el wifi de casa).

El panel del estudio (plantilla, plumillas, viviendas y planos), en http://localhost:8765/panel.

El móvil llega por el cable USB con `adb reverse tcp:8765 tcp:8765` y abre http://localhost:8765 (la cámara en
realidad aumentada exige una dirección segura, y localhost lo es). Cada respuesta se guarda en
`../levantamientos/<nombre>/datos.json`, para que no se pierda nada.

    python servidor.py
"""
from __future__ import annotations

import json
import os
import re
import sys
import traceback
import unicodedata
import uuid
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

import levantamiento as lev
import panel

TROZO = 8 << 20                    # las subidas del panel van a disco de este tamaño en este

AQUI = Path(__file__).parent
APP = AQUI / 'app'
DATOS = AQUI.parent / 'levantamientos'
PUERTO = 8765


def carpeta(nombre: str) -> Path:
    s = unicodedata.normalize('NFKD', nombre).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'[^a-z0-9]+', '-', s).strip('-') or 'vivienda'
    c = DATOS / s
    c.mkdir(parents=True, exist_ok=True)
    return c


def guardar(datos):
    c = carpeta(datos.get('nombre', 'vivienda'))
    (c / 'datos.json').write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding='utf-8')
    return c


def _escaneo_a_disco(manejador, url):
    import ipad
    q = {k: v[0] for k, v in parse_qs(url.query).items()}
    resto = int(manejador.headers.get('Content-Length', 0))
    tmp = DATOS / '_subida.zip'
    with tmp.open('wb') as f:
        while resto > 0:
            trozo = manejador.rfile.read(min(resto, 8 << 20))
            if not trozo:
                break
            f.write(trozo)
            resto -= len(trozo)
    try:
        return manejador._json(ipad.recibir(DATOS, tmp, q.get('nombre', 'vivienda')))
    except Exception as e:
        traceback.print_exc()
        return manejador._json({'error': f'{type(e).__name__}: {e}'}, 500)


class Manejador(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(APP), **k)

    def log_message(self, fmt, *args):
        sys.stderr.write('%s\n' % (fmt % args))

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def _json(self, obj, codigo=200):
        cuerpo = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(codigo)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _fichero(self, cuerpo: bytes, tipo: str, descarga: str | None = None):
        self.send_response(200)
        self.send_header('Content-Type', tipo)
        self.send_header('Content-Length', str(len(cuerpo)))
        if descarga:                                       # se descarga con su nombre (el PDF se abre en el navegador)
            self.send_header('Content-Disposition', "attachment; filename*=UTF-8''" + quote(descarga))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _subida(self, destino: Path) -> Path | None:
        """El cuerpo de la petición, a disco a trozos; None si pasa del tope del panel (y no se lee)."""
        resto = int(self.headers.get('Content-Length', 0))
        grande = resto > panel.TOPE
        if not grande:
            destino.parent.mkdir(parents=True, exist_ok=True)
        with (open(os.devnull, 'wb') if grande else destino.open('wb')) as f:   # lo grande se lee y se tira
            while resto > 0:
                trozo = self.rfile.read(min(resto, TROZO))
                if not trozo:
                    break
                f.write(trozo)
                resto -= len(trozo)
        return None if grande else destino

    def _escaneo(self, url):
        return _escaneo_a_disco(self, url)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == '/api/datos':
            nombre = parse_qs(url.query).get('nombre', ['vivienda'])[0]
            f = carpeta(nombre) / 'datos.json'
            return self._json(json.loads(f.read_text(encoding='utf-8')) if f.exists() else None)
        if url.path == '/subir':
            self.send_response(302); self.send_header('Location', '/subir.html'); self.end_headers(); return
        if url.path == '/i':                   # dirección corta: el último escaneo del iPad
            ultimos = sorted(DATOS.glob('*/ipad/*/estado.json'), key=lambda f: f.stat().st_mtime)
            destino = '/ipad.html' + (f'?id={ultimos[-1].parent.relative_to(DATOS).as_posix()}' if ultimos else '')
            self.send_response(302)
            self.send_header('Location', destino)
            self.end_headers()
            return
        if url.path == '/api/ipad':            # un escaneo del iPad ya subido (para retomarlo)
            import ipad
            ident = parse_qs(url.query).get('id', [''])[0]
            try:
                return self._json(ipad.vista(DATOS, ident))
            except Exception as e:
                return self._json({'error': f'{type(e).__name__}: {e}'}, 404)
        if url.path == '/api/levantamientos':
            return self._json(sorted(p.parent.name for p in DATOS.glob('*/datos.json')))
        if url.path.startswith('/planos/'):
            partes = unquote(url.path).split('/', 3)
            f = (DATOS / partes[2] / partes[3]) if len(partes) == 4 else DATOS   # puede llevar subcarpetas (iPad)
            tipo = {'.pdf': 'application/pdf', '.dxf': 'application/dxf'}.get(f.suffix.lower())
            if tipo and f.is_file() and DATOS.resolve() in f.resolve().parents:
                return self._fichero(f.read_bytes(), tipo, f.name if tipo == 'application/dxf' else None)
            return self._json({'error': 'no existe'}, 404)
        if url.path == '/panel':
            self.send_response(302); self.send_header('Location', '/panel.html'); self.end_headers(); return
        if url.path in ('/api/estudio', '/api/viviendas'):
            try:
                return self._json(panel.estado() if url.path == '/api/estudio' else panel.viviendas(DATOS))
            except Exception as e:
                traceback.print_exc()
                return self._json({'error': f'{type(e).__name__}: {e}'}, 500)
        if url.path in ('/api/vivienda', '/api/zip'):
            ident = parse_qs(url.query).get('id', [''])[0]
            try:
                if url.path == '/api/zip':
                    nombre, cuerpo = panel.zip_vivienda(DATOS, ident)
                    return self._fichero(cuerpo, 'application/zip', nombre)
                return self._json(panel.vivienda(DATOS, ident))
            except (panel.ErrorPanel, ValueError, FileNotFoundError) as e:
                return self._json({'error': str(e)}, 404)
        return super().do_GET()

    def do_POST(self):
        url = urlparse(self.path)
        if url.path == '/api/fichero':        # cualquier fichero desde el iPad (p. ej. la nube de puntos de un escaneo LiDAR)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            nombre = re.sub(r'[^A-Za-z0-9_.-]+', '_', q.get('nombre', 'fichero'))[:120] or 'fichero'
            c = DATOS / 'subidas'
            c.mkdir(parents=True, exist_ok=True)
            destino = c / nombre
            resto = int(self.headers.get('Content-Length', 0))
            with destino.open('wb') as f:
                while resto > 0:
                    trozo = self.rfile.read(min(resto, 8 << 20))
                    if not trozo:
                        break
                    f.write(trozo)
                    resto -= len(trozo)
            print('SUBIDO:', destino, destino.stat().st_size, flush=True)
            return self._json({'ok': True, 'fichero': nombre, 'bytes': destino.stat().st_size})
        if url.path in ('/api/estudio/plantilla', '/api/estudio/plumillas'):
            import estudio
            tmp = self._subida(estudio.CONFIG.parent / f'_subida{Path(url.path).name}-{uuid.uuid4().hex}')
            if tmp is None:
                return self._json({'error': f'El fichero pasa de {panel.TOPE >> 20} MB.'}, 413)
            try:
                subir = panel.subir_plantilla if url.path.endswith('plantilla') else panel.subir_plumillas
                return self._json(subir(tmp))
            except panel.ErrorPanel as e:
                return self._json({'error': str(e)}, 400)
            except Exception as e:
                traceback.print_exc()
                return self._json({'error': f'{type(e).__name__}: {e}'}, 500)
        if url.path in ('/api/estudio', '/api/sacar-planos', '/api/cajetin'):
            pedido = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))) or b'{}')
            try:
                if url.path == '/api/estudio':
                    return self._json(panel.guardar(pedido))
                if url.path == '/api/cajetin':
                    return self._json(panel.guardar_cajetin(DATOS, pedido.get('id', ''), pedido.get('cajetin')))
                return self._json(panel.sacar_planos(DATOS, pedido.get('id', ''), cajetin=pedido.get('cajetin')))
            except panel.ErrorPanel as e:
                return self._json({'error': str(e)}, 400)
            except Exception as e:
                traceback.print_exc()
                return self._json({'error': f'{type(e).__name__}: {e}'}, 500)
        if url.path == '/api/escaneo':        # un zip de OpenPlan3D Capture (puede pesar cientos de MB): a disco a trozos
            return self._escaneo(url)
        if url.path == '/api/medida':          # respuesta a una medida guiada de un escaneo del iPad
            pedido = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))) or b'{}')
            import ipad
            return self._json(ipad.responder(DATOS, pedido))
        if url.path == '/api/planos-ipad':
            pedido = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))) or b'{}')
            import ipad
            try:
                return self._json(ipad.planos(DATOS, pedido['id']))
            except Exception as e:
                traceback.print_exc()
                return self._json({'error': f'{type(e).__name__}: {e}'}, 500)
        if url.path == '/api/foto':           # una foto del escaneo (JPEG en el cuerpo)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            c = carpeta(q.get('nombre', 'vivienda')) / 'captura'
            c.mkdir(exist_ok=True)
            nombre = re.sub(r'[^A-Za-z0-9_.-]+', '_', q.get('fichero', 'foto.jpg'))
            (c / nombre).write_bytes(self.rfile.read(int(self.headers.get('Content-Length', 0))))
            return self._json({'ok': True})
        try:
            pedido = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))) or b'{}')
            if url.path == '/api/crear':
                datos = lev.crear(pedido['captura'])
                guardar(datos)
                return self._json({'datos': datos, **lev.tareas(datos)})
            if url.path == '/api/tareas':
                return self._json(lev.tareas(pedido['datos']))
            if url.path == '/api/responder':
                datos = lev.responder(pedido['datos'], pedido['id'], pedido['valor'], pedido.get('modo'))
                guardar(datos)
                return self._json({'datos': datos, **lev.tareas(datos)})
            if url.path == '/api/captura':     # posiciones y datos de cada foto del escaneo
                c = carpeta(pedido.get('nombre', 'vivienda')) / 'captura'
                c.mkdir(exist_ok=True)
                f = c / 'fotos.jsonl'
                with f.open('a', encoding='utf-8') as fh:
                    for foto in pedido.get('fotos', []):
                        fh.write(json.dumps(foto, ensure_ascii=False) + '\n')
                return self._json({'ok': True})
            if url.path == '/api/registro':
                print('MÓVIL:', json.dumps(pedido, ensure_ascii=False), flush=True)
                return self._json({'ok': True})
            if url.path == '/api/barrido':
                import time
                from barrido import paredes
                c = carpeta(pedido.get('nombre', 'vivienda')) / 'barridos'
                c.mkdir(exist_ok=True)
                (c / f"{pedido.get('estancia', 'estancia')}-{time.strftime('%H%M%S')}.json").write_text(
                    json.dumps(pedido), encoding='utf-8')
                return self._json(paredes(pedido['puntos'], pedido.get('suelo'), pedido.get('centro', (0, 0))))
            if url.path == '/api/planos':
                datos = pedido['datos']
                c = guardar(datos)
                pdfs = lev.planos(datos, c)
                return self._json({'pdfs': [f'/planos/{c.name}/{p.name}' for p in pdfs]})
            return self._json({'error': 'no existe'}, 404)
        except Exception as e:                          # el error, a la pantalla del móvil
            traceback.print_exc()
            return self._json({'error': f'{type(e).__name__}: {e}'}, 500)


if __name__ == '__main__':
    DATOS.mkdir(exist_ok=True)
    red = '--red' in sys.argv                       # también desde el iPad, en el wifi de casa
    print(f'Croquis en http://localhost:{PUERTO}' + (' y en la red de casa' if red else ''))
    ThreadingHTTPServer(('0.0.0.0' if red else '127.0.0.1', PUERTO), Manejador).serve_forever()
