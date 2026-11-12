"""Owned legacy-protocol input for M0.23.c; never reports positive V2 health."""
import argparse
import base64
import hmac
import json
import os
from pathlib import Path
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", required=True)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--ready-file", required=True)
    parser.add_argument("--transcript", required=True)
    parser.add_argument("--password-env", required=True)
    args = parser.parse_args()
    password = os.environ.get(args.password_env)
    if password is None:
        parser.error("required synthetic password environment is absent")
    expected = "Basic " + base64.b64encode(("opencode:" + password).encode()).decode()
    transcript = Path(args.transcript)
    transcript.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(transcript, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self):
            self.respond_legacy()

        def do_POST(self):
            self.respond_legacy()

        def respond_legacy(self):
            authenticated = hmac.compare_digest(self.headers.get("Authorization", ""), expected)
            status = 404 if authenticated else 401
            entry = {"method": self.command, "path": self.path, "status": status,
                     "authenticated": authenticated, "monotonic": time.monotonic()}
            with lock:
                os.write(descriptor, (json.dumps(entry, sort_keys=True) + "\n").encode())
            self.send_response(status)
            self.send_header("Content-Length", "0")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    ready = Path(args.ready_file)
    ready.parent.mkdir(parents=True, exist_ok=True)
    ready.write_text(json.dumps({"pid": os.getpid(), "host": args.host, "port": server.server_port}) + "\n")
    try:
        server.serve_forever(poll_interval=0.1)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        os.close(descriptor)


if __name__ == "__main__":
    main()
