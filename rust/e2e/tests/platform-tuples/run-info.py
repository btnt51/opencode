#!/usr/bin/env python3
"""Public black-box smoke check for a pinned OpenCode platform tuple."""

import argparse
import base64
import datetime
import errno
import hashlib
import http.client
import json
import os
import queue
import re
import socket
import subprocess
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit


VERSION = "2.0.16"
PASSWORD = "opencode-platform-tuple-owned-lease"
BASELINE = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
TASK = "M0.36.r02"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")


def write_json(path, value):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")


def marker(path, event, pid):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({"event": event, "at": utc_now(), "pid": pid}, separators=(",", ":")) + "\n")


def run_version(binary, tuple_id):
    started = time.monotonic()
    record = {"argv": [binary, "--version"]}
    try:
        completed = subprocess.run([binary, "--version"], stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   timeout=15, check=False)
        out, err = completed.stdout, completed.stderr
        record.update(exitCode=completed.returncode, signal=-completed.returncode if completed.returncode < 0 else None,
                      timedOut=False)
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout or b""
        err = exc.stderr or b""
        if isinstance(out, str):
            out = out.encode()
        if isinstance(err, str):
            err = err.encode()
        record.update(exitCode=None, signal=None, timedOut=True)
    except Exception as exc:
        out, err = b"", b""
        record.update(exitCode=None, signal=None, timedOut=False, error=type(exc).__name__)
    record.update(elapsedMs=round((time.monotonic() - started) * 1000),
                  stdoutSha256=sha(out), stderrSha256=sha(err))
    cli_name = "opencode" if tuple_id == "B01" else "opencode2-node"
    passed = (not record["timedOut"] and record["exitCode"] == 0 and
              out == f"{cli_name} v{VERSION}\n".encode() and not err)
    return record, passed


def drain(stream, sink, lines=None):
    try:
        for raw in iter(stream.readline, b""):
            sink.extend(raw)
            if lines is not None:
                lines.put(raw)
    finally:
        if lines is not None:
            lines.put(None)


def valid_url(raw):
    try:
        parsed = urlsplit(raw)
        port = parsed.port
        return (parsed.scheme == "http" and parsed.hostname == "127.0.0.1" and
                parsed.username is None and parsed.password is None and port is not None and
                1 <= port <= 65535 and not parsed.query and not parsed.fragment)
    except (ValueError, TypeError):
        return False


def get_info(url):
    parsed = urlsplit(url)
    auth = base64.b64encode(f"opencode:{PASSWORD}".encode()).decode("ascii")
    conn = http.client.HTTPConnection("127.0.0.1", parsed.port, timeout=2)
    try:
        conn.request("GET", "/api/info", headers={"Authorization": f"Basic {auth}"})
        response = conn.getresponse()
        body = response.read(1024 * 1024)
        if 300 <= response.status < 400:
            raise RuntimeError("redirect is not allowed")
        if response.status == 200:
            try:
                value = json.loads(body)
            except Exception:
                value = None
            return response.status, value
        return response.status, None
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tuple", required=True, choices=("B01", "N01"))
    parser.add_argument("--binary", required=True)
    parser.add_argument("--result", required=True)
    parser.add_argument("--lifecycle", required=True)
    args = parser.parse_args()

    result = {"task": TASK, "tupleID": args.tuple, "baselineCommit": BASELINE,
              "appVersion": VERSION, "operations": [],
              "observation": {"readyURL": None, "infoStatus": None, "infoVersion": None,
                              "infoPID": None, "eofExitCode": None,
                              "listenerRefused": False, "processReaped": False},
              "primaryError": None, "cleanupErrors": [], "status": "failed"}
    harness_pid = os.getpid()
    child = None
    stdout_bytes, stderr_bytes = bytearray(), bytearray()
    out_thread = err_thread = None
    eof_record = {"argv": [args.binary, "serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"]}
    start = None
    version_record, version_ok = run_version(args.binary, args.tuple)
    result["operations"].append({"name": "version", **version_record})
    if not version_ok:
        result["primaryError"] = "version check failed"
    else:
        try:
            env = os.environ.copy()
            env.update({"OPENCODE_PASSWORD": PASSWORD, "OPENCODE_DISABLE_AUTOUPDATE": "1",
                        "OPENCODE_DISABLE_MODELS_FETCH": "1", "OPENCODE_CONFIG_CONTENT": "{}"})
            start = time.monotonic()
            child = subprocess.Popen(eof_record["argv"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, env=env, bufsize=0)
            result["_childPID"] = child.pid
            lines = queue.Queue()
            out_thread = threading.Thread(target=drain, args=(child.stdout, stdout_bytes, lines), daemon=True)
            err_thread = threading.Thread(target=drain, args=(child.stderr, stderr_bytes), daemon=True)
            out_thread.start()
            err_thread.start()
            deadline = start + 30
            ready_url = None
            while time.monotonic() < deadline and ready_url is None:
                try:
                    line = lines.get(timeout=max(0.01, min(0.25, deadline - time.monotonic())))
                except queue.Empty:
                    if child.poll() is not None:
                        raise RuntimeError("server exited before readiness")
                    continue
                if line is None:
                    raise RuntimeError("server stdout closed before readiness")
                try:
                    item = json.loads(line)
                except Exception:
                    continue
                if isinstance(item, dict) and isinstance(item.get("url"), str):
                    if not valid_url(item["url"]):
                        raise RuntimeError("invalid readiness URL")
                    ready_url = item["url"]
            if ready_url is None:
                raise RuntimeError("readiness timeout")
            result["observation"]["readyURL"] = ready_url

            last_status = None
            info = None
            while True:
                if time.monotonic() > deadline:
                    raise RuntimeError("readiness response timeout")
                try:
                    last_status, info = get_info(ready_url)
                except (OSError, http.client.HTTPException):
                    last_status, info = None, None
                result["observation"]["infoStatus"] = last_status
                if last_status == 200:
                    break
                if last_status != 503:
                    raise RuntimeError("unexpected info response")
                time.sleep(min(0.2, max(0, deadline - time.monotonic())))
            result["observation"]["infoVersion"] = info.get("version") if isinstance(info, dict) else None
            result["observation"]["infoPID"] = info.get("pid") if isinstance(info, dict) else None
            paths = info.get("paths") if isinstance(info, dict) else None
            urls = info.get("urls") if isinstance(info, dict) else None
            valid_info = (isinstance(info, dict) and info.get("version") == VERSION and
                          type(info.get("pid")) is int and info["pid"] > 0 and info["pid"] == child.pid and
                          isinstance(urls, list) and all(isinstance(x, str) for x in urls) and
                          isinstance(paths, dict) and isinstance(paths.get("tmp"), str))
            if not valid_info:
                raise RuntimeError("info response did not match public contract")
        except Exception as exc:
            if result["primaryError"] is None:
                result["primaryError"] = type(exc).__name__ + ": " + str(exc)

    if child is not None:
        try:
            marker(args.lifecycle, "before-app-disposal", harness_pid)
        except Exception as exc:
            result["cleanupErrors"].append("before marker: " + type(exc).__name__)
        eof_started = time.monotonic()
        try:
            if child.stdin and not child.stdin.closed:
                child.stdin.close()
        except Exception as exc:
            result["cleanupErrors"].append("stdin close: " + type(exc).__name__)
        timed_out = False
        try:
            child.wait(timeout=10)
            result["observation"]["processReaped"] = True
        except subprocess.TimeoutExpired:
            timed_out = True
            result["cleanupErrors"].append("EOF wait timeout")
            try:
                child.kill()
                child.wait(timeout=3)
                result["observation"]["processReaped"] = True
            except Exception as exc:
                result["cleanupErrors"].append("owned child reap: " + type(exc).__name__)
        except Exception as exc:
            result["cleanupErrors"].append("wait: " + type(exc).__name__)
        result["observation"]["eofExitCode"] = child.returncode
        eof_record.update(exitCode=child.returncode,
                          signal=-child.returncode if child.returncode is not None and child.returncode < 0 else None,
                          timedOut=timed_out, elapsedMs=round((time.monotonic() - eof_started) * 1000))
        if out_thread:
            out_thread.join(timeout=1)
        if err_thread:
            err_thread.join(timeout=1)
        eof_record.update(stdoutSha256=sha(bytes(stdout_bytes)), stderrSha256=sha(bytes(stderr_bytes)))
        result["operations"].append({"name": "start-info-eof", **eof_record})
        if result["primaryError"] is None and (timed_out or child.returncode != 0):
            result["primaryError"] = "EOF shutdown did not exit cleanly"
        if result["observation"]["readyURL"]:
            port = urlsplit(result["observation"]["readyURL"]).port
            refusal_started = time.monotonic()
            while time.monotonic() - refusal_started <= 3:
                try:
                    probe = socket.create_connection(("127.0.0.1", port), timeout=0.2)
                    probe.close()
                    time.sleep(0.05)
                except OSError as exc:
                    if exc.errno == errno.ECONNREFUSED:
                        result["observation"]["listenerRefused"] = True
                        break
                    time.sleep(0.05)
            if not result["observation"]["listenerRefused"] and result["primaryError"] is None:
                result["primaryError"] = "listener did not refuse connections"
        try:
            marker(args.lifecycle, "after-app-disposal", harness_pid)
        except Exception as exc:
            result["cleanupErrors"].append("after marker: " + type(exc).__name__)

    result.pop("_childPID", None)
    result["status"] = "pass" if result["primaryError"] is None and not result["cleanupErrors"] and result["observation"]["processReaped"] else "failed"
    write_json(args.result, result)
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
