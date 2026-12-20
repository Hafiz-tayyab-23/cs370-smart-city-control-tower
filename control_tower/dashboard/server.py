"""Local-only HTTP dashboard, no external frontend services.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import RLock
from urllib.parse import urlparse
from control_tower.integration.engine import Tower, Scenario
from control_tower.dispatcher.tools import dispatch, parse_command
from delivery.identity import STAMP

ASSETS = Path(__file__).with_name('web')


def create_server(port=8765):
    lock = RLock()
    class Handler(BaseHTTPRequestHandler):
        tower = Tower()

        def log_message(self, *_):
            pass

        def respond(self, value, status=200):
            if isinstance(value, dict):
                value.setdefault('group_stamp', STAMP)
            data = json.dumps(value, allow_nan=False).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = urlparse(self.path).path
            if path == '/api/state':
                with lock:
                    self.respond(self.tower.snapshot())
                return
            if path == '/api/experiments':
                artifact = Path(__file__).resolve().parents[2] / 'experiments/control_tower/baseline.json'
                self.respond(json.loads(artifact.read_text()) if artifact.exists() else dict(group_stamp=STAMP, status='No experiment artifact available'))
                return
            if path == '/api/task1':
                artifact = Path(__file__).resolve().parents[2] / 'experiments/task1/benchmarks.json'
                self.respond(json.loads(artifact.read_text()) if artifact.exists() else dict(group_stamp=STAMP, rows=[]))
                return
            filename = {'/':'index.html', '/app.js':'app.js', '/style.css':'style.css'}.get(path)
            if filename is None:
                self.respond({'error':'Not found'}, 404)
                return
            data = (ASSETS / filename).read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', {'html':'text/html', 'js':'text/javascript', 'css':'text/css'}[filename.split('.')[-1]]+'; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Content-Security-Policy', "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; img-src 'self' data:")
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            try:
                origin = self.headers.get('Origin')
                if origin and origin != f'http://{self.headers.get("Host")}':
                    raise ValueError('Cross-origin commands rejected')
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 8192:
                    raise ValueError('JSON body required, maximum 8192 bytes')
                if self.headers.get('Content-Type', '').split(';')[0] != 'application/json':
                    raise ValueError('application/json required')
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict):
                    raise ValueError('Object body required')
                with lock:
                    if self.path == '/api/control':
                        if set(body) - {'action','scenario','events'}:
                            raise ValueError('Unknown control fields')
                        action = body.get('action')
                        if action == 'reset':
                            type(self).tower = Tower(Scenario(**body.get('scenario', {})))
                        elif action in ('run','resume'):
                            if self.tower.queue:
                                self.tower.status = 'running'
                        elif action == 'pause':
                            if self.tower.queue:
                                self.tower.status = 'paused'
                        elif action in ('step','advance'):
                            count = body.get('events', 1)
                            if type(count) is not int or not 1 <= count <= 100:
                                raise ValueError('events must be integer 1..100')
                            if action == 'step' or self.tower.status == 'running':
                                self.tower.run(count)
                        else:
                            raise ValueError('Unknown action')
                        self.respond(self.tower.snapshot())
                    elif self.path == '/api/dispatch':
                        if set(body) == {'command'}:
                            body = parse_command(body['command'])
                        self.respond(dispatch(self.tower, body))
                    else:
                        self.respond({'error':'Not found'}, 404)
            except (ValueError, TypeError, KeyError) as error:
                self.respond(dict(ok=False, error=str(error), group_stamp=STAMP), 400)

    return ThreadingHTTPServer(('127.0.0.1', port), Handler)


def serve(port=8765):
    server = create_server(port)
    print(STAMP)
    print(f'Control Tower: http://127.0.0.1:{server.server_port} (local single-session application)', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
