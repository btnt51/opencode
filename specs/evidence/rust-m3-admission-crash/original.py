"""One real post-ack SIGKILL/reopen in the isolated Linux ARM64 2.3.2 release."""
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import signal
import sqlite3
import subprocess
import tempfile
import threading
import time
from contextlib import closing, contextmanager
from urllib.request import Request, urlopen


@contextmanager
def serve(binary, project, env, log):
    with log.open("wb") as stream:
        process = subprocess.Popen(
            [binary, "serve", "--hostname", "127.0.0.1", "--port", "0"],
            cwd=project, env=env, stdout=stream, stderr=subprocess.STDOUT, start_new_session=True,
        )
        try:
            until = time.monotonic() + 60
            while time.monotonic() < until and process.poll() is None:
                ready = re.search(rb"server listening on (http://127\.0\.0\.1:\d+)", log.read_bytes())
                if ready:
                    yield process, ready[1].decode()
                    return
                time.sleep(0.1)
            raise RuntimeError("no release listener reached readiness")
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(10)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(5)


def observe():
    binding = json.loads(Path("specs/evidence/rust-epic1-v232-reference/fork-linux-arm64-verified.json").read_bytes())
    binary = Path(binding["binary"]["path"]).resolve()
    with binary.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    assert checksum == binding["binary"]["sha256"]
    requests = []

    class LocalProvider(BaseHTTPRequestHandler):
        def do_POST(self):
            requests.append(self.path)
            self.send_error(503)

        def log_message(self, *args):
            pass

    with tempfile.TemporaryDirectory(prefix="m3-admission-crash-original-") as directory, ThreadingHTTPServer(("127.0.0.1", 0), LocalProvider) as model:
        root = Path(directory)
        project, home, tmp = [root / name for name in ("project", "home", "tmp")]
        for path in (project, home, tmp):
            path.mkdir()
        (project / "opencode.json").write_text(json.dumps({
            "update": "disable", "model": "fixture/fixture",
            "providers": {"fixture": {
                "name": "Local", "package": "@opencode/ai/providers/openai-compatible",
                "settings": {"apiKey": "fixture", "baseURL": f"http://127.0.0.1:{model.server_port}/v1"},
                "models": {"fixture": {"name": "Local", "limit": {"context": 100000, "output": 3000}}},
            }},
        }))
        password = secrets.token_hex(20)
        auth = "Basic " + base64.b64encode(("opencode:" + password).encode()).decode()
        env = dict(HOME=str(home), TMPDIR=str(tmp), PATH="/usr/bin:/bin", LANG="C.UTF-8",
                   OPENCODE_PASSWORD=password, OPENCODE_DISABLE_MODELS_FETCH="1", OPENCODE_DISABLE_AUTOUPDATE="1")
        env.update({k: str(home / k) for k in ("XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME")})

        def api(base, path, body=None):
            data = None if body is None else json.dumps(body).encode()
            request = Request(base + path, data=data, headers={
                "Authorization": auth, "Content-Type": "application/json", "Accept": "application/json",
            })
            with urlopen(request, timeout=30) as reply:
                return reply.status, json.load(reply)["data"]

        thread = threading.Thread(target=model.serve_forever)
        thread.start()
        try:
            with serve(binary, project, env, root / "first.log") as (first, base):
                status, session = api(base, "/api/session", {"location": {"directory": str(project)}})
                assert status in (200, 201)
                sid = session["id"]
                prefix = "/api/session/" + sid
                item = "msg_m3_crash_after_ack"
                submitted = {"id": item, "text": "admitted before death", "delivery": "queue", "resume": False}
                status, confirmed = api(base, prefix + "/prompt", submitted)
                ack_ns = time.monotonic_ns()
                assert status == 200 and confirmed["id"] == item and confirmed["payload"]["text"] == submitted["text"]
                assert first.poll() is None and os.getpgid(first.pid) == first.pid
                kill_ns = time.monotonic_ns()
                os.killpg(first.pid, signal.SIGKILL)
                exit_code = first.wait(10)
                assert exit_code == -signal.SIGKILL

            candidates = []
            for path in home.rglob("*.db"):
                with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=3)) as db:
                    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='session_inbox'").fetchone():
                        continue
                    rows = db.execute("SELECT payload,enqueued_seq,time_created,delivery FROM session_inbox WHERE id=? AND session_id=?", (item, sid)).fetchall()
                    if not rows:
                        continue
                    assert len(rows) == 1 and json.loads(rows[0][0])["text"] == submitted["text"]
                    payload, enqueued_seq, created, delivery = rows[0]
                    assert json.loads(payload) == confirmed["payload"]
                    assert created == confirmed["time"]["created"] and delivery == confirmed["delivery"]
                    [(watermark,)] = db.execute("SELECT seq FROM event_sequence WHERE aggregate_id=?", (sid,))
                    assert watermark >= enqueued_seq
                    events = db.execute(
                        "SELECT id,seq,type FROM event WHERE aggregate_id=? ORDER BY seq", (sid,),
                    ).fetchall()
                    assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
                    candidates.append((enqueued_seq, watermark, events))
            [(seq, watermark, events)] = candidates
            with serve(binary, project, env, root / "reopen.log") as (_, base):
                assert api(base, prefix + "/inbox") == (200, [confirmed])
                assert api(base, prefix + "/message")[1] == []
            assert not requests
            return dict(version="2.3.2", binary_sha256=checksum, cut="SIGKILL after admit-only HTTP acknowledgment",
                        ack_ns=ack_ns, kill_ns=kill_ns, pid=first.pid, returncode=exit_code,
                        sessionID=sid, item=confirmed, enqueuedSeq=seq, aggregateWatermark=watermark,
                        retainedAggregateEvents=events, integrity="ok",
                        pendingAfterReopen=1, visibleAfterReopen=0, providerRequests=0)
        finally:
            model.shutdown()
            thread.join(5)


if __name__ == "__main__":
    print(json.dumps(observe(), ensure_ascii=False))
