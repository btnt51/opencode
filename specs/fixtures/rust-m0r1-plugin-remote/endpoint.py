"""Owned HTTP registry/Git fixture; never used outside private loopback."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

parser = argparse.ArgumentParser()
parser.add_argument('profile', choices=['R', 'G'])
parser.add_argument('--root', type=Path, default=Path('/sandbox/remote'))
args = parser.parse_args()
lock = threading.Lock()
sequence = 0

def digest(data):
    return hashlib.sha256(data).hexdigest()

def journal(record):
    with lock:
        with (args.root / ('requests-' + args.profile + '.jsonl')).open('a') as output:
            output.write(json.dumps(record, separators=(',', ':')) + '\n')

class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.0'

    def log_message(self, *unused):
        pass

    def do_HEAD(self):
        self.respond(False)

    def do_GET(self):
        self.respond(True)

    def respond(self, include_body):
        global sequence
        with lock:
            sequence += 1
            request_id = args.profile + '-request-' + str(sequence).zfill(5)
        started = time.monotonic()
        split = urllib.parse.urlsplit(self.path)
        route = urllib.parse.unquote(split.path)
        state = json.loads((args.root / 'control.json').read_text())
        status = 404
        body = b'owned missing resource\n'
        content_type = 'text/plain'
        missing = route.startswith('/m0r1-remote-missing') or route.startswith('/missing.git')
        if missing:
            pass
        elif state['failure']:
            status = 503
            body = b'owned controlled resolution failure\n'
        elif args.profile == 'R':
            if route == '/m0r1-remote-plugin':
                status = 200
                content_type = 'application/json'
                body = (args.root / ('registry-' + state['phase'] + '.json')).read_bytes()
            elif route.startswith('/m0r1-remote-plugin/-/'):
                version = route.rsplit('/', 1)[-1]
                allowed = ['m0r1-remote-plugin-1.0.0.tgz']
                if state['phase'] == 'B':
                    allowed.append('m0r1-remote-plugin-1.1.0.tgz')
                if version in allowed:
                    status = 200
                    content_type = 'application/octet-stream'
                    body = (args.root / version).read_bytes()
        elif route.startswith('/plugin.git/') and '..' not in route.split('/'):
            target = args.root / 'git' / route.lstrip('/')
            if target.is_file():
                status = 200
                content_type = 'text/plain' if route.endswith(('HEAD', 'refs')) else 'application/octet-stream'
                body = target.read_bytes()
        headers = {'Server': self.version_string(), 'Date': self.date_time_string(), 'Content-Type': content_type, 'Content-Length': str(len(body)), 'Cache-Control': 'no-store'}
        journal(dict(id=request_id, stage='headers', profile=args.profile, phase=state['phase'], failure=state['failure'], started_monotonic=started, method=self.command, path=split.path, query=split.query, status=status, headers=headers))
        sent = bytearray()
        error = None
        try:
            self.send_response_only(status)
            for name, value in headers.items():
                self.send_header(name, value)
            self.end_headers()
            if include_body:
                for offset in range(0, len(body), 4096):
                    chunk = body[offset:offset + 4096]
                    self.wfile.write(chunk)
                    self.wfile.flush()
                    sent.extend(chunk)
                    journal(dict(id=request_id, stage='body', profile=args.profile, bytes_base64=base64.b64encode(chunk).decode(), observed_monotonic=time.monotonic()))
        except (OSError, TimeoutError) as failure:
            error = type(failure).__name__
        finally:
            journal(dict(id=request_id, stage='complete', profile=args.profile, phase=state['phase'], failure=state['failure'], started_monotonic=started, completed_monotonic=time.monotonic(), method=self.command, path=split.path, query=split.query, status=status, response_bytes=len(sent), response_sha256=digest(sent), body_base64=base64.b64encode(sent).decode(), complete=error is None, error=error, measurement='endpoint-written-body'))

server = ThreadingHTTPServer(('127.0.0.1', 49376 if args.profile == 'R' else 49377), Handler)
print(json.dumps({'ready': True, 'profile': args.profile, 'port': server.server_port}), flush=True)
server.serve_forever()
