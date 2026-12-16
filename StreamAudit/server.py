import json
import sqlite3
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from app import SCHEMA, process

ROOT=Path(__file__).resolve().parent

class Handler(BaseHTTPRequestHandler):
    def reply(self,data,mime):
        self.send_response(200)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path!='/':
            return self.send_error(404)
        self.reply((ROOT/'index.html').read_bytes(),'text/html')

    def do_POST(self):
        if self.path!='/api' or self.headers.get('Content-Type')!='application/json':
            return self.send_error(400)
        try:
            size=int(self.headers.get('Content-Length',0))
            if not 0<size<=65536:
                raise ValueError()
            payload=json.loads(self.rfile.read(size))
            action=payload['action']
            if not isinstance(action,str):
                raise ValueError()
            with sqlite3.connect(ROOT/'demo.sqlite') as db:
                db.execute('PRAGMA foreign_keys=ON')
                db.executescript(SCHEMA)
                result=process(db,action,payload.get('records'))
            self.reply(json.dumps(result).encode(),'application/json')
        except (ValueError,TypeError,KeyError):
            self.send_error(400)

if __name__=='__main__':
    ThreadingHTTPServer(('127.0.0.1',8042),Handler).serve_forever()
