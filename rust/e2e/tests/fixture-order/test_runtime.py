#!/usr/bin/env python3
"""Black-box runtime check for the fixture-order public contract."""

import argparse
import base64
import hashlib
import errno
import json
import os
from pathlib import Path
import shutil
import select
import socket
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def read_json(path):
    with open(path, "r", encoding="utf-8") as source:
        return json.load(source)


def write_result(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True) + "\n", encoding="utf-8")


def http(opener, url, path, password, expected_status=(200,), with_status=False):
    token = base64.b64encode(("opencode:" + password).encode()).decode()
    request = Request(url + path, headers={"Authorization": "Basic " + token, "Accept": "text/event-stream, application/json"})
    try:
        with opener.open(request, timeout=5) as response:
            status = response.status
            body = response.read(4 * 1024 * 1024 + 1)
    except HTTPError as error:
        status, body = error.code, error.read(1024)
    require(status in expected_status, "HTTP status mismatch")
    require(len(body) <= 4 * 1024 * 1024, "HTTP response exceeded bound")
    return (status, body) if with_status else body


def parse_sse(body):
    events = []
    for block in body.decode("utf-8").replace("\r\n", "\n").split("\n\n"):
        data = [line[5:].lstrip() for line in block.splitlines() if line.startswith("data:")]
        if data:
            events.append(json.loads("\n".join(data)))
    return events


def launch(binary, db, binding, result, lifecycle, final=False):
    env = os.environ.copy()
    env.update({
        "OPENCODE_DB": str(db.resolve()),
        "OPENCODE_PASSWORD": binding["auth"]["password"],
        "OPENCODE_DISABLE_AUTOUPDATE": "1",
        "OPENCODE_DISABLE_MODELS_FETCH": "1",
        "OPENCODE_CONFIG_CONTENT": "{}",
    })
    process = subprocess.Popen(
        [str(binary), "serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        cwd=os.getcwd(), env=env, text=True, bufsize=1,
    )
    def terminate_child():
        if process.poll() is None:
            process.kill()
        process.wait(timeout=10)
    ready_ready, _, _ = select.select([process.stdout], [], [], 30)
    if not ready_ready:
        terminate_child()
        raise RuntimeError("server readiness timed out")
    ready_line = process.stdout.readline()
    try:
        ready = json.loads(ready_line)
    except Exception:
        terminate_child()
        raise RuntimeError("server readiness was not one JSON object")
    if set(ready) != {"url"}:
        terminate_child()
        raise RuntimeError("server readiness shape mismatch")
    url = ready["url"]
    if not isinstance(url, str) or not url.startswith("http://127.0.0.1:"):
        terminate_child()
        raise RuntimeError("server readiness URL was not loopback")
    opener = build_opener(ProxyHandler({}), NoRedirect())
    try:
        yield process, url, opener
    finally:
        if final:
            Path(lifecycle).parent.mkdir(parents=True, exist_ok=True)
            with open(lifecycle, "a", encoding="utf-8") as target:
                target.write(json.dumps({"event": "before-app-disposal", "at": stamp(), "pid": os.getpid()}) + "\n")
        process.stdin.close()
        try:
            code = process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            terminate_child()
            raise RuntimeError("server shutdown timed out")
        require(code == 0, "server did not exit successfully after stdin EOF")
        if final:
            with open(lifecycle, "a", encoding="utf-8") as target:
                target.write(json.dumps({"event": "after-app-disposal", "at": stamp(), "pid": os.getpid()}) + "\n")
        process.stdout.close()
        require_closed(url)
        result.setdefault("processes", []).append({"pid": process.pid, "exit": code, "reaped": process.poll() is not None, "portClosed": True})


def require_closed(url):
    port = int(url.rsplit(":", 1)[1].split("/", 1)[0])
    with socket.socket() as client:
        client.settimeout(3)
        try:
            client.connect(("127.0.0.1", port))
        except OSError as error:
            require(error.errno == errno.ECONNREFUSED, "closed port did not refuse connection")
            return
    raise RuntimeError("server port remained open")


def apply_inserts(db, inserts):
    connection = sqlite3.connect(db)
    try:
        for item in inserts:
            record = item["record"]
            columns = list(record)
            connection.execute(
                "INSERT INTO \"" + item["table"] + "\" (" + ",".join('"' + c + '"' for c in columns) + ") VALUES (" + ",".join("?" for _ in columns) + ")",
                [record[column] for column in columns],
            )
        connection.commit()
        require(connection.execute("PRAGMA quick_check").fetchone()[0] == "ok", "SQLite quick_check failed")
        require(connection.execute("PRAGMA foreign_key_check").fetchall() == [], "SQLite foreign_key_check failed")
    finally:
        connection.close()


def event_rows(db, aggregate, watermark):
    connection = sqlite3.connect(db)
    try:
        rows = connection.execute("SELECT seq FROM event_sequence WHERE aggregate_id = ?", (aggregate,)).fetchall()
        require(rows == [(watermark,)], "aggregate watermark mismatch")
    finally:
        connection.close()


def run(args):
    started = time.monotonic()
    binding = read_json(args.binding)
    result = {"task": binding["task"], "attempt": binding["attempt"], "caseID": binding["caseID"], "phases": {}, "processes": []}
    args.result_state = result
    cwd = Path.cwd()
    original = Path(binding["master"]["path"])
    if not original.is_absolute():
        original = Path(args.binding).resolve().parents[3] / original
    binary = Path(binding["binary"]["path"])
    require(sha256(original) == binding["master"]["sha256"], "master hash mismatch")
    require(sha256(binary) == binding["binary"]["sha256"], "binary hash mismatch")
    result["source"] = {"masterSha256": binding["master"]["sha256"], "binarySha256": binding["binary"]["sha256"]}
    first_db = cwd / "runtime-first.db"
    shutil.copyfile(original, first_db)
    apply_inserts(first_db, binding["beforeFirstBootInserts"])
    try:
        from contextlib import contextmanager
        @contextmanager
        def server(db, final=False):
            generator = launch(binary, db, binding, result, args.lifecycle, final)
            try:
                yield from generator
            finally:
                generator.close()

        with server(first_db) as (proc, url, opener):
            deadline = time.monotonic() + binding["bounds"]["startupSeconds"]
            migration = {}
            while time.monotonic() < deadline:
                status, body = http(opener, url, binding["paths"]["migration"], binding["auth"]["password"], (200, 503), with_status=True)
                if status == 503:
                    time.sleep(0.25)
                    continue
                migration = json.loads(body)
                require(migration.get("status") != "error", "migration reported an error")
                if migration.get("status") == "completed":
                    break
                time.sleep(0.25)
            require(migration.get("status") == "completed", "migration did not complete before startup deadline")
            session = json.loads(http(opener, url, binding["paths"]["session"], binding["auth"]["password"]))
            require(session.get("data", {}).get("id") == binding["sessionID"], "session endpoint identity mismatch")
            cleared = parse_sse(http(opener, url, binding["paths"]["first"], binding["auth"]["password"]))
            require(cleared == binding["expected"]["cleared"], "first boot log mismatch")
            result["phases"]["firstBoot"] = {"migration": migration.get("status"), "sessionID": session["data"]["id"], "log": cleared}
        event_rows(first_db, binding["sessionID"], binding["watermark"])
        for row in binding["afterMigrationEventInserts"]:
            insert = {"table": "event", "record": row}
            apply_inserts(first_db, [insert])
        connection = sqlite3.connect(first_db)
        try:
            require(connection.execute("PRAGMA quick_check").fetchone()[0] == "ok", "SQLite quick_check failed after event insertion")
            require(connection.execute("PRAGMA foreign_key_check").fetchall() == [], "SQLite foreign_key_check failed after event insertion")
            require(connection.execute("SELECT seq FROM event WHERE aggregate_id = ? ORDER BY seq", (binding["sessionID"],)).fetchall() == [(3,), (4,)], "inserted event watermark mismatch")
        finally:
            connection.close()
        with server(first_db, final=True) as (proc, url, opener):
            deadline = time.monotonic() + binding["bounds"]["startupSeconds"]
            migration = {}
            while time.monotonic() < deadline:
                status, body = http(opener, url, binding["paths"]["migration"], binding["auth"]["password"], (200, 503), with_status=True)
                if status == 503:
                    time.sleep(0.25)
                    continue
                migration = json.loads(body)
                require(migration.get("status") != "error", "restart migration reported an error")
                if migration.get("status") == "completed":
                    break
                time.sleep(0.25)
            require(migration.get("status") == "completed", "restart migration did not complete")
            ordered = parse_sse(http(opener, url, binding["paths"]["first"], binding["auth"]["password"]))
            after = parse_sse(http(opener, url, binding["paths"]["second"], binding["auth"]["password"]))
            require(ordered == binding["expected"]["ordered"], "ordered log mismatch")
            require(after == binding["expected"]["after"], "exclusive cursor log mismatch")
            result["phases"]["restart"] = {"migration": "completed", "ordered": ordered, "after": after}
        require(sha256(original) == binding["master"]["sha256"], "master hash changed")
        result["source"]["masterSha256After"] = binding["master"]["sha256"]
        result["status"] = "passed"
    finally:
        result["elapsedSeconds"] = round(time.monotonic() - started, 3)
        result["workspaceCleanup"] = "coordinator-owned"
        write_result(args.result, result)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--result", required=True)
    parser.add_argument("--lifecycle", required=True)
    args = parser.parse_args()
    args.result_state = {}
    try:
        run(args)
    except Exception as error:
        failure = str(error)[:200] if isinstance(error, RuntimeError) else "runtime operation failed"
        args.result_state.update({"status": "failed", "failure": failure, "workspaceCleanup": "coordinator-owned"})
        write_result(args.result, args.result_state)
        print(json.dumps({"status": "failed", "failure": failure}), file=sys.stderr)
        return 1
    print(json.dumps({"status": "passed", "result": str(Path(args.result).resolve())}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
