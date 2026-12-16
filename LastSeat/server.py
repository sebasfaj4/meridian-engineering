from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from uuid import UUID
import json
import socket
from database import ROOT, isolated
from engine import Conflict, new, race, transition


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, content, mime='application/json'):
        raw = content if isinstance(content, bytes) else json.dumps(content).encode()
        self.send_response(status)
        self.send_header('Content-Type', mime+'; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path != '/':
            return self.send_error(404)
        self.reply(200, (ROOT/'demo.html').read_bytes(), 'text/html')

    def do_POST(self):
        if self.path != '/api' or self.headers.get('Content-Type') != 'application/json':
            return self.send_error(400)
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 512:
                raise ValueError()
            body = json.loads(self.rfile.read(size))
            op = body['op']
            pool = self.server.pool
            show = new(pool) if op == 'new' else str(UUID(str(body['show'])))
            buyer = body.get('buyer')
            if op in ('expire', 'pay', 'drop') and (type(buyer) != int or not 1 <= buyer <= 1000):
                raise ValueError()
            if op == 'race':
                perf = race(pool, show)
                data = transition(pool, show)
                data['stats'] = perf
            elif op in ('new', 'state', 'pay', 'drop', 'expire'):
                data = transition(pool, show, 'state' if op == 'new' else op, buyer)
            else:
                raise ValueError()
        except (ValueError, KeyError, TypeError):
            return self.reply(400, {'error': 'Invalid request'})
        except Conflict as exc:
            return self.reply(409, {'error': str(exc)})
        if op == 'drop':
            # The context manager has committed before we close the HTTP connection.
            self.close_connection = True
            self.connection.shutdown(socket.SHUT_RDWR)
            return
        self.reply(200, data)


def serve(pool, port=8043):
    http = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    http.pool = pool
    return http


if __name__ == '__main__':
    with isolated(ROOT/'.cluster') as pool, serve(pool) as api:
        print('LastSeat at http://127.0.0.1:8043/', flush=True)
        try:
            api.serve_forever()
        except KeyboardInterrupt:
            pass
