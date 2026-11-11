"""Loopback OAuth/MCP fixture for the public MCP auth acceptance flow."""

from __future__ import annotations

import hashlib
import json
import time
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlencode
from urllib.parse import parse_qs, urlsplit


class MCPOAuthFixture:
    def __init__(self, mode: str):
        if mode not in {"accept", "reject", "pending"}:
            raise ValueError("mode must be accept, reject, or pending")
        self.mode = mode
        self._records: list[dict] = []
        self._lock = threading.Lock()
        self._code = secrets.token_urlsafe(24)
        self._challenge: str | None = None
        self._redirect_uri: str | None = None
        self._stopped = False
        self._stop_lock = threading.Lock()
        fixture = self

        class Server(ThreadingHTTPServer):
            daemon_threads = True

            def __init__(self, address: tuple[str, int], handler: type[BaseHTTPRequestHandler]):
                self.active_sockets: set[object] = set()
                self.handler_threads: set[threading.Thread] = set()
                self.active_lock = threading.Lock()
                super().__init__(address, handler)

            def process_request(self, request: object, client_address: object) -> None:
                with self.active_lock:
                    self.active_sockets.add(request)
                super().process_request(request, client_address)

            def process_request_thread(self, request: object, client_address: object) -> None:
                current = threading.current_thread()
                with self.active_lock:
                    self.handler_threads.add(current)
                try:
                    super().process_request_thread(request, client_address)
                finally:
                    with self.active_lock:
                        self.active_sockets.discard(request)
                        self.handler_threads.discard(current)

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def setup(self) -> None:
                self.request.settimeout(1)
                super().setup()

            def __getattr__(self, name: str):
                if not name.startswith("do_"):
                    raise AttributeError(name)

                def unsupported() -> None:
                    self._record(405, unexpected=True)
                    self._send(405, b"method not allowed")

                return unsupported

            def log_message(self, _format: str, *args: object) -> None:
                return

            def _record(self, status: int, **details: object) -> None:
                entry = {"method": self.command, "path": urlsplit(self.path).path, "status": status}
                entry.update(details)
                with fixture._lock:
                    fixture._records.append(entry)

            def _send(self, status: int, body: bytes = b"", headers: dict[str, str] | None = None) -> None:
                self.send_response(status)
                for key, value in (headers or {}).items():
                    self.send_header(key, value)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Connection", "close")
                self.end_headers()
                if body:
                    self.wfile.write(body)

            def do_GET(self) -> None:
                parsed = urlsplit(self.path)
                query = parse_qs(parsed.query, keep_blank_values=True)
                if parsed.path == "/metadata":
                    status = 200
                    body = json.dumps({
                        "issuer": fixture.origin,
                        "authorization_endpoint": fixture.origin + "/authorize",
                        "token_endpoint": fixture.origin + "/token",
                        "response_types_supported": ["code"],
                        "grant_types_supported": ["authorization_code"],
                        "token_endpoint_auth_methods_supported": ["none"],
                        "code_challenge_methods_supported": ["S256"],
                    }).encode()
                    self._record(status)
                    self._send(status, body, {"Content-Type": "application/json"})
                    return
                if parsed.path == "/authorize":
                    redirect = query.get("redirect_uri", [""])[0]
                    redirect_parts = urlsplit(redirect)
                    redirect_ok = redirect_parts.scheme == "http" and redirect_parts.hostname in {"127.0.0.1", "localhost", "::1"} and bool(redirect_parts.port)
                    client_ok = query.get("client_id", [""])[0] == "MCPAUTH_CLIENT"
                    response_ok = query.get("response_type", [""])[0] == "code"
                    state_ok = bool(query.get("state", [""])[0])
                    challenge = query.get("code_challenge", [""])[0]
                    challenge_ok = bool(challenge) and query.get("code_challenge_method", [""])[0] == "S256"
                    valid = client_ok and response_ok and state_ok and redirect_ok and challenge_ok
                    if valid:
                        fixture._challenge = challenge
                        fixture._redirect_uri = redirect
                    status = 400 if not valid else 404 if fixture.mode == "pending" else 302
                    self._record(status, client_id_valid=client_ok, response_type_valid=response_ok,
                                 state_present=state_ok, redirect_loopback=redirect_ok,
                                 pkce_s256_valid=challenge_ok)
                    if not valid:
                        self._send(status, b"invalid authorization request")
                        return
                    if fixture.mode == "pending":
                        self._send(status, b"pending mode does not complete authorization")
                        return
                    params = {"state": query["state"][0]}
                    if fixture.mode == "accept":
                        params["code"] = fixture._code
                    else:
                        params["error"] = "access_denied"
                        params["error_description"] = "MCPAUTH_REJECTED"
                    separator = "&" if "?" in redirect else "?"
                    self._send(302, b"", {"Location": redirect + separator + urlencode(params)})
                    return
                status = 405 if parsed.path in {"/mcp", "/authorize", "/token"} else 404
                self._record(status, unexpected=True)
                self._send(status, b"not found")

            def do_POST(self) -> None:
                parsed = urlsplit(self.path)
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length)
                fields = parse_qs(raw.decode("utf-8", "replace"), keep_blank_values=True)
                if parsed.path == "/mcp":
                    try:
                        request = json.loads(raw)
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        request = None
                    initialize = isinstance(request, dict) and request.get("method") == "initialize"
                    self._record(401, initialize_method=initialize)
                    self._send(401, b"", {"WWW-Authenticate": 'Bearer resource_metadata="' + fixture.origin + '/metadata"'})
                    return
                if parsed.path == "/token":
                    verifier = fields.get("code_verifier", [""])[0]
                    digest = __import__("base64").urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=") if verifier else ""
                    grant_ok = fields.get("grant_type", [""])[0] == "authorization_code"
                    code_ok = fields.get("code", [""])[0] == fixture._code and bool(fixture._code)
                    client_ok = fields.get("client_id", [""])[0] == "MCPAUTH_CLIENT"
                    redirect_ok = fields.get("redirect_uri", [""])[0] == fixture._redirect_uri and fixture._redirect_uri is not None
                    verifier_ok = bool(verifier) and digest == fixture._challenge
                    valid = fixture.mode == "accept" and grant_ok and code_ok and client_ok and redirect_ok and verifier_ok
                    status = 200 if valid else 400
                    self._record(status, grant_valid=grant_ok, code_valid=code_ok,
                                 client_id_valid=client_ok, redirect_uri_valid=redirect_ok,
                                 verifier_matches_challenge=verifier_ok)
                    if valid:
                        self._send(status, json.dumps({"access_token": "SYNTHETIC_ACCESS", "token_type": "Bearer"}).encode(), {"Content-Type": "application/json"})
                    else:
                        self._send(status, b"invalid token request")
                    return
                status = 405 if parsed.path in {"/metadata", "/authorize"} else 404
                self._record(status, unexpected=True)
                self._send(status, b"not found")

        self._server = Server(("127.0.0.1", 0), Handler)
        self._server.timeout = 0.2
        self.origin = f"http://127.0.0.1:{self._server.server_address[1]}"
        self._thread = threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self._thread.start()

    def transcript(self) -> list[dict]:
        with self._lock:
            return [dict(entry) for entry in self._records]

    def stop(self) -> None:
        with self._stop_lock:
            if self._stopped:
                return
            self._server.shutdown()
            with self._server.active_lock:
                sockets = list(self._server.active_sockets)
                threads = list(self._server.handler_threads)
            for connection in sockets:
                try:
                    connection.shutdown(2)
                except OSError:
                    pass
                connection.close()
            self._server.server_close()
            deadline = time.monotonic() + 2
            self._thread.join(timeout=max(0, deadline - time.monotonic()))
            for thread in threads:
                thread.join(timeout=max(0, deadline - time.monotonic()))
            alive = self._thread.is_alive() or any(thread.is_alive() for thread in threads)
            if alive:
                raise RuntimeError("OAuth fixture server or handler did not stop within 2 seconds")
            self._stopped = True


def start(mode: str) -> MCPOAuthFixture:
    """Start a ready loopback fixture in accept, reject, or pending mode."""
    return MCPOAuthFixture(mode)
