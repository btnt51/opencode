#!/usr/bin/env python3
"""Public session transfer round-trip scenario."""

import argparse
import base64
import errno
import gzip
import hashlib
import http.client
import ipaddress
import json
import os
import queue
import datetime
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import quote, urlsplit


def digest_bytes(value):
    return hashlib.sha256(value).hexdigest()


def digest_file(path):
    return digest_bytes(Path(path).read_bytes())


def file_record(path):
    value = Path(path).read_bytes()
    return {"bytes": len(value), "sha256": digest_bytes(value)}


def request(base, auth, method, path, body, timeout):
    connection = http.client.HTTPConnection(base.hostname, base.port, timeout=timeout)
    headers = {"Authorization": "Basic " + auth, "Accept": "application/json"}
    encoded = None
    if body is not None:
        encoded = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        headers["Content-Type"] = "application/json"
    connection.request(method, path, body=encoded, headers=headers)
    response = connection.getresponse()
    raw = response.read(1_000_001)
    status = response.status
    response.close()
    connection.close()
    try:
        parsed = json.loads(raw.decode("utf-8")) if raw else None
    except (UnicodeDecodeError, json.JSONDecodeError):
        parsed = None
    return status, parsed, raw


def record_request(records, name, method, path, base, auth, body, deadline, cap):
    submitted = time.time()
    status, parsed, raw = request(base, auth, method, path, body, min(cap, max(0.1, deadline - time.monotonic())))
    completed = time.time()
    records.append({"name": name, "method": method, "path": path, "status": status,
                    "submittedAt": submitted, "completedAt": completed,
                    "responseBytes": len(raw), "responseSha256": digest_bytes(raw)})
    if time.monotonic() > deadline:
        raise RuntimeError("operation deadline exceeded")
    return status, parsed, raw, submitted, completed


def pipe_reader(pipe, output, ready_queue, profile, pid):
    output_hash = hashlib.sha256()
    output_bytes = 0
    for line in iter(pipe.readline, b""):
        output_bytes += len(line)
        output_hash.update(line)
        output["bytes"] = output_bytes
        output["sha256"] = output_hash.hexdigest()
        if len(line) > 1_000_000:
            continue
        try:
            record = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if not isinstance(record, dict):
            continue
        if record.get("profile") != profile or record.get("pid") != pid:
            continue
        if isinstance(record.get("url"), str):
            try:
                ready_queue.put_nowait(record)
            except queue.Full:
                pass


def launch(root, binding, binary, entrypoint, password):
    for name in ("workspace", "data", "config", "home", "tmp", "xdg-config", "xdg-data", "xdg-cache", "xdg-state", "xdg-runtime"):
        (root / name).mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update({"OPENCODE_TEST_ROOT": str(root), "OPENCODE_TEST_HOME": str(root / "home"), "HOME": str(root / "home"),
                "TMPDIR": str(root / "tmp"), "XDG_CONFIG_HOME": str(root / "xdg-config"),
                "XDG_DATA_HOME": str(root / "xdg-data"), "XDG_CACHE_HOME": str(root / "xdg-cache"),
                "XDG_STATE_HOME": str(root / "xdg-state"), "XDG_RUNTIME_DIR": str(root / "xdg-runtime"),
                "OPENCODE_PASSWORD": password})
    child = subprocess.Popen([str(binary), "--no-env-file", "run", str(entrypoint)], cwd=root / "workspace",
                             env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, bufsize=0)
    stdout, stderr = {}, {}
    ready_queue = queue.Queue(maxsize=1)
    threads = [threading.Thread(target=pipe_reader, args=(child.stdout, stdout, ready_queue,
                                                          binding["runtimeProfile"], child.pid), daemon=True),
               threading.Thread(target=pipe_reader, args=(child.stderr, stderr, queue.Queue(maxsize=1),
                                                          binding["runtimeProfile"], child.pid), daemon=True)]
    for thread in threads:
        thread.start()
    try:
        ready = ready_queue.get(timeout=binding["readyCapSeconds"])
    except queue.Empty as error:
        child.stdin.close()
        child.kill()
        child.wait()
        raise RuntimeError("server readiness timed out") from error
    base = urlsplit(ready["url"])
    try:
        address = ipaddress.ip_address(base.hostname)
    except ValueError as error:
        child.stdin.close()
        child.kill()
        child.wait()
        raise RuntimeError("server readiness URL was not loopback") from error
    if base.scheme != "http" or not address.is_loopback or base.hostname != "127.0.0.1" or not base.port:
        child.stdin.close()
        child.kill()
        child.wait()
        raise RuntimeError("server readiness URL was not the approved loopback endpoint")
    if ready.get("version") != binding["applicationVersion"]:
        child.stdin.close()
        child.kill()
        child.wait()
        raise RuntimeError("server readiness version mismatch")
    auth = base64.b64encode(("opencode:" + password).encode("utf-8")).decode("ascii")
    deadline = time.monotonic() + min(binding["outerCapSeconds"], binding["operationCapSeconds"])
    records = []
    ready_deadline = time.monotonic() + binding["readyCapSeconds"]
    try:
        while True:
            status, info, _, _, _ = record_request(records, "info", "GET", "/api/info", base, auth,
                                                   None, min(deadline, ready_deadline), 2)
            if status == 200 and isinstance(info, dict) and info.get("version") == binding["applicationVersion"] and info.get("pid") == child.pid:
                break
            if time.monotonic() >= ready_deadline:
                raise RuntimeError("authenticated info readiness timed out")
            time.sleep(0.1)
    except Exception:
        child.stdin.close()
        if child.poll() is None:
            child.kill()
        child.wait()
        raise
    return {"child": child, "base": base, "auth": auth, "records": records, "deadline": deadline,
            "stdout": stdout, "stderr": stderr, "threads": threads}


def close_server(server, binding, scope_path):
    child = server["child"]
    before = time.time()
    child.stdin.close()
    exit_code = child.wait(timeout=binding["disposalCapSeconds"])
    reaped_at = time.time()
    try:
        probe = socket.create_connection((server["base"].hostname, server["base"].port), timeout=2)
        probe.close()
        refused = False
    except OSError as error:
        refused = error.errno == errno.ECONNREFUSED
    markers = [json.loads(line) for line in Path(scope_path).read_text(encoding="utf-8").splitlines()]
    if exit_code != 0 or not refused or reaped_at - before > binding["disposalCapSeconds"]:
        raise RuntimeError("server did not close cleanly")
    return {"pid": child.pid, "exitCode": exit_code, "reaped": child.poll() is not None,
            "listenerRefused": refused, "beforeEOFAt": before, "afterReapAt": reaped_at,
            "scopeMarkers": markers}


def verify_scope(markers, pid, cap):
    if [item.get("event") for item in markers] != ["before-app-disposal", "after-app-disposal"]:
        raise RuntimeError("host scope marker order mismatch")
    if any(set(item) != {"event", "pid", "at"} or item.get("pid") != pid for item in markers):
        raise RuntimeError("host scope marker shape or pid mismatch")
    times = [datetime.datetime.fromisoformat(item["at"].replace("Z", "+00:00")) for item in markers]
    elapsed = (times[1] - times[0]).total_seconds()
    if elapsed < 0 or elapsed > cap:
        raise RuntimeError("host scope interval exceeded disposal cap")


def sqlite_snapshot(path, session_id):
    connection = sqlite3.connect("file:" + str(path) + "?mode=ro", uri=True)
    try:
        integrity = connection.execute("PRAGMA quick_check").fetchone()
        if integrity != ("ok",):
            raise RuntimeError("read-only SQLite quick_check failed")
        session_rows = connection.execute("SELECT id, title FROM session_v2 WHERE id=?", (session_id,)).fetchall()
        message_count = connection.execute("SELECT COUNT(*) FROM session_message WHERE session_id=?", (session_id,)).fetchone()[0]
        inbox_count = connection.execute("SELECT COUNT(*) FROM session_inbox WHERE session_id=?", (session_id,)).fetchone()[0]
        all_message_count = connection.execute("SELECT COUNT(*) FROM session_message").fetchone()[0]
        all_inbox_count = connection.execute("SELECT COUNT(*) FROM session_inbox").fetchone()[0]
        event_rows = connection.execute("SELECT id, type, seq FROM event WHERE aggregate_id=? ORDER BY seq,id", (session_id,)).fetchall()
        sequence_rows = connection.execute("SELECT seq FROM event_sequence WHERE aggregate_id=?", (session_id,)).fetchall()
        session_count = connection.execute("SELECT COUNT(*) FROM session_v2").fetchone()[0]
        return {"integrity": integrity[0], "sessions": [list(row) for row in session_rows], "sessionCount": session_count,
                "messages": message_count, "inbox": inbox_count, "allMessages": all_message_count, "allInbox": all_inbox_count,
                "events": [list(row) for row in event_rows], "eventSequences": [list(row) for row in sequence_rows]}
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--owned-root", required=True)
    parser.add_argument("--server-entrypoint", required=True)
    args = parser.parse_args()
    binding_path = Path(args.binding).resolve()
    binding = json.loads(binding_path.read_text(encoding="utf-8"))
    repo = binding_path.parents[3]
    root = Path(args.owned_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    scenario_started = time.monotonic()
    result = {"task": binding["task"], "status": "failed", "inputsBefore": {}, "inputsAfter": {},
              "source": {}, "destination": {}, "transfer": {},
              "limits": {key: binding[key] for key in ("readyCapSeconds", "operationCapSeconds", "disposalCapSeconds", "outerCapSeconds")},
              "cleanup": {"pid": None, "exitCode": None, "reaped": False, "listenerRefused": False}}
    source_server = destination_server = None
    source_db = root / binding["sourceRoot"] / "data" / "opencode.db"
    destination_db = root / binding["destinationRoot"] / "data" / "opencode.db"
    phase = "binding"
    try:
        binary = Path(args.binary).resolve()
        entrypoint = Path(args.server_entrypoint).resolve()
        for ref in (binding["master"], binding["afterWriteBackup"]["gzip"], binding["confirmedWritesManifest"]):
            path = (repo / ref["path"]).resolve()
            record = file_record(path)
            if record != {"bytes": ref["bytes"], "sha256": ref["sha256"]}:
                raise RuntimeError("bound input digest or length mismatch")
            result["inputsBefore"][ref["path"]] = record
        if digest_file(binary) != binding["binary"]["sha256"] or binary.stat().st_size != binding["binary"]["bytes"]:
            raise RuntimeError("bound executable digest or length mismatch")
        if digest_file(entrypoint) != binding["entrypoint"]["sha256"] or entrypoint.stat().st_size != binding["entrypoint"]["bytes"]:
            raise RuntimeError("bound entrypoint digest or length mismatch")
        gzip_path = repo / binding["afterWriteBackup"]["gzip"]["path"]
        raw = gzip.decompress(gzip_path.read_bytes())
        if len(raw) != binding["afterWriteBackup"]["rawBytes"] or digest_bytes(raw) != binding["afterWriteBackup"]["rawSHA256"]:
            raise RuntimeError("bound decompressed database digest or length mismatch")
        source_root = root / binding["sourceRoot"]
        destination_root = root / binding["destinationRoot"]
        if source_db.exists() or destination_db.exists():
            raise RuntimeError("source or destination database already exists")
        for directory in (source_root, destination_root):
            if directory.exists() and any(directory.iterdir()):
                raise RuntimeError("source or destination root is not clean")
        source_db.parent.mkdir(parents=True, exist_ok=True)
        source_db.write_bytes(raw)
        if digest_file(source_db) != binding["afterWriteBackup"]["rawSHA256"]:
            raise RuntimeError("source database differs from bound bytes")
        result["source"]["input"] = file_record(source_db)
        phase = "source"
        password = "roundtrip-" + binding["sessionID"]
        source_server = launch(source_root, binding, binary, entrypoint, password)
        result["source"]["requests"] = source_server["records"]
        result["source"]["http"] = source_server["records"]
        result["source"]["readiness"] = source_server["records"][0]
        result["source"]["pid"] = source_server["child"].pid
        sid = quote(binding["sessionID"], safe="")
        status, selection, _, _, _ = record_request(source_server["records"], "selection", "GET", "/api/session/" + sid,
                                                     source_server["base"], source_server["auth"], None,
                                                     source_server["deadline"], binding["operationCapSeconds"])
        if status != 200 or not isinstance(selection, dict) or not isinstance(selection.get("data"), dict):
            raise RuntimeError("source session selection failed")
        if selection["data"].get("id") != binding["sessionID"] or selection["data"].get("title") != binding["title"]:
            raise RuntimeError("source selected session identity mismatch")
        status, exported, raw_export, _, _ = record_request(source_server["records"], "export", "GET",
                                                              "/api/experimental/session/" + sid + "/export?sanitize=false",
                                                              source_server["base"], source_server["auth"], None,
                                                              source_server["deadline"], binding["operationCapSeconds"])
        if status != 200 or not isinstance(exported, dict) or not isinstance(exported.get("data"), dict):
            raise RuntimeError("source export failed")
        source_data = exported["data"]
        if set(source_data) != {"info", "messages"}:
            raise RuntimeError("source export data keys mismatch")
        info = source_data.get("info")
        messages = source_data.get("messages")
        expected_id = binding["sessionID"]
        if not isinstance(info, dict) or info.get("id") != expected_id or info.get("title") != binding["title"]:
            raise RuntimeError("source exported identity mismatch")
        if info.get("time", {}).get("created") != binding["createdMilliseconds"] or info.get("time", {}).get("updated") != binding["sourceUpdatedMilliseconds"]:
            raise RuntimeError("source exported timestamps mismatch")
        if info.get("cost") != 0 or info.get("tokens") != {"input": 0, "output": 0, "reasoning": 0, "cache": {"read": 0, "write": 0}} or messages != []:
            raise RuntimeError("source export content mismatch")
        absent = ("parentID", "agent", "model", "metadata", "permissions", "idle", "viewed", "archived")
        if any(key in info for key in absent) or any(key in info.get("time", {}) for key in ("idle", "viewed", "archived")):
            raise RuntimeError("source export contains an optional field required to be absent")
        if selection["data"] != info:
            raise RuntimeError("source selection and export info disagreed")
        result["source"]["selection"] = selection
        result["source"]["export"] = exported
        result["transfer"]["sourceExport"] = {"sha256": digest_bytes(raw_export), "bytes": len(raw_export), "body": exported}
        source_data_bytes = json.dumps(source_data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        result["transfer"]["sourceDataSha256"] = digest_bytes(source_data_bytes)
        phase = "source-close"
        source_close = close_server(source_server, binding, source_root / "host-scope.jsonl")
        verify_scope(source_close["scopeMarkers"], source_server["child"].pid, binding["disposalCapSeconds"])
        for thread in source_server["threads"]:
            thread.join(timeout=1)
        result["source"]["cleanup"] = source_close
        result["source"]["scopeMarkers"] = source_close["scopeMarkers"]
        result["cleanup"]["source"] = source_close
        result["source"]["readOnlyRows"] = sqlite_snapshot(source_db, expected_id)
        source_rows = result["source"]["readOnlyRows"]
        if source_rows["sessions"] != [[expected_id, binding["title"]]] or source_rows["messages"] != 0 or source_rows["inbox"] != 0:
            raise RuntimeError("source projected rows mismatch")
        if source_rows["events"] != [[binding["sourceEventIDs"][0], "session.created.1", 0],
                                      [binding["sourceEventIDs"][1], "session.renamed.1", 1]] or source_rows["eventSequences"] != [[1]]:
            raise RuntimeError("source durable event receipt mismatch")
        phase = "destination"
        if destination_db.exists():
            raise RuntimeError("destination database appeared before destination launch")
        destination_server = launch(destination_root, binding, binary, entrypoint, password)
        result["destination"]["requests"] = destination_server["records"]
        result["destination"]["pid"] = destination_server["child"].pid
        result["cleanup"]["pid"] = destination_server["child"].pid
        result["destination"]["http"] = destination_server["records"]
        result["destination"]["readiness"] = destination_server["records"][0]
        status, listed, _, _, _ = record_request(destination_server["records"], "initial-list", "GET", "/api/session",
                                                   destination_server["base"], destination_server["auth"], None,
                                                   destination_server["deadline"], binding["operationCapSeconds"])
        if status != 200 or not isinstance(listed, dict) or listed.get("data") != []:
            raise RuntimeError("destination was not initially empty")
        posted = {"info": source_data["info"], "messages": source_data["messages"]}
        posted_bytes = json.dumps(posted, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        result["transfer"]["postedDataSha256"] = digest_bytes(posted_bytes)
        if digest_bytes(posted_bytes) != result["transfer"]["sourceDataSha256"]:
            raise RuntimeError("transfer payload differs from source data")
        location = {"directory": str((destination_root / "workspace").resolve())}
        submitted = time.time()
        status, imported, raw_import, _, completed = record_request(destination_server["records"], "import", "POST",
                                                                     "/api/experimental/session/import", destination_server["base"],
                                                                     destination_server["auth"], {**posted, "location": location},
                                                                     destination_server["deadline"], binding["operationCapSeconds"])
        if status != 200:
            raise RuntimeError("destination import failed")
        lower, upper = int(submitted * 1000), int(completed * 1000)
        status, detail, _, _, _ = record_request(destination_server["records"], "detail", "GET", "/api/session/" + sid,
                                                  destination_server["base"], destination_server["auth"], None,
                                                  destination_server["deadline"], binding["operationCapSeconds"])
        status_export, destination_export, raw_destination_export, _, _ = record_request(destination_server["records"], "export", "GET",
                                                                                           "/api/experimental/session/" + sid + "/export?sanitize=false",
                                                                                           destination_server["base"], destination_server["auth"], None,
                                                                                           destination_server["deadline"], binding["operationCapSeconds"])
        status_list, final_list, _, _, _ = record_request(destination_server["records"], "final-list", "GET", "/api/session",
                                                           destination_server["base"], destination_server["auth"], None,
                                                           destination_server["deadline"], binding["operationCapSeconds"])
        if status != 200 or status_export != 200 or status_list != 200:
            raise RuntimeError("destination readback failed")
        detail_info = detail.get("data") if isinstance(detail, dict) else None
        destination_data = destination_export.get("data") if isinstance(destination_export, dict) else None
        final_rows = final_list.get("data") if isinstance(final_list, dict) else None
        if not isinstance(detail_info, dict) or not isinstance(destination_data, dict) or not isinstance(final_rows, list) or len(final_rows) != 1:
            raise RuntimeError("destination readback shape mismatch")
        dest_info = destination_data.get("info")
        if not isinstance(dest_info, dict) or dest_info.get("id") != expected_id or dest_info.get("title") != binding["title"] or destination_data.get("messages") != []:
            raise RuntimeError("destination export identity mismatch")
        if detail_info.get("id") != expected_id or detail_info.get("title") != binding["title"] or final_rows[0].get("id") != expected_id:
            raise RuntimeError("destination detail/list identity mismatch")
        expected_tokens = {"input": 0, "output": 0, "reasoning": 0, "cache": {"read": 0, "write": 0}}
        if dest_info.get("time", {}).get("created") != binding["createdMilliseconds"] or dest_info.get("cost") != 0 or dest_info.get("tokens") != expected_tokens:
            raise RuntimeError("destination imported fields mismatch")
        if not lower <= dest_info.get("time", {}).get("updated", -1) <= upper:
            raise RuntimeError("destination updated timestamp is outside import interval")
        if dest_info.get("location", {}).get("directory") != location["directory"]:
            raise RuntimeError("destination directory mismatch")
        if not isinstance(dest_info.get("projectID"), str) or not dest_info["projectID"] or dest_info["projectID"] == info.get("projectID"):
            raise RuntimeError("destination project identity mismatch")
        imported_info = imported.get("data") if isinstance(imported, dict) else None
        if imported_info != detail_info or detail_info != dest_info or final_rows[0] != dest_info:
            raise RuntimeError("destination import/detail/export/list info disagreed")
        if "subpath" in dest_info and dest_info["subpath"] != "":
            raise RuntimeError("destination subpath mismatch")
        if any(key in dest_info for key in absent) or any(key in dest_info.get("time", {}) for key in ("idle", "viewed", "archived")):
            raise RuntimeError("destination export contains an optional field required to be absent")
        result["destination"]["initialList"] = listed
        result["destination"]["detail"] = detail
        result["destination"]["export"] = destination_export
        result["destination"]["finalList"] = final_list
        result["transfer"]["importResponse"] = {"sha256": digest_bytes(raw_import), "bytes": len(raw_import), "body": imported}
        result["transfer"]["destinationExport"] = {"sha256": digest_bytes(raw_destination_export), "bytes": len(raw_destination_export), "body": destination_export}
        phase = "destination-close"
        destination_close = close_server(destination_server, binding, destination_root / "host-scope.jsonl")
        verify_scope(destination_close["scopeMarkers"], destination_server["child"].pid, binding["disposalCapSeconds"])
        shutil.copyfile(destination_root / "host-scope.jsonl", root / "host-scope.jsonl")
        result["destination"]["cleanup"] = destination_close
        result["destination"]["scopeMarkers"] = destination_close["scopeMarkers"]
        result["cleanup"].update(destination_close)
        result["cleanup"]["pid"] = destination_server["child"].pid
        result["destination"]["readOnlyRows"] = sqlite_snapshot(destination_db, expected_id)
        rows = result["destination"]["readOnlyRows"]
        if rows["sessionCount"] != 1 or rows["sessions"] != [[expected_id, binding["title"]]] or rows["messages"] != 0 or rows["inbox"] != 0 or rows["allMessages"] != 0 or rows["allInbox"] != 0:
            raise RuntimeError("destination projected rows mismatch")
        if len(rows["events"]) != 1 or rows["events"][0][1:] != ["session.created.1", 0] or rows["events"][0][0] in binding["sourceEventIDs"] or rows["eventSequences"] != [[0]]:
            raise RuntimeError("destination durable event receipt mismatch")
        for ref in (binding["master"], binding["afterWriteBackup"]["gzip"], binding["confirmedWritesManifest"]):
            path = repo / ref["path"]
            result["inputsAfter"][ref["path"]] = file_record(path)
            if result["inputsAfter"].get(ref["path"]) != result["inputsBefore"].get(ref["path"]):
                raise RuntimeError("bound input bytes changed during scenario")
        if time.monotonic() - scenario_started > binding["outerCapSeconds"]:
            raise RuntimeError("outer scenario deadline exceeded")
        result["status"] = "passed"
    except Exception as error:
        result["failure"] = {"phase": phase, "message": str(error) if isinstance(error, RuntimeError) else type(error).__name__}
    finally:
        for name, server, path in (("source", source_server, root / binding["sourceRoot"] / "host-scope.jsonl"),
                                   ("destination", destination_server, root / binding["destinationRoot"] / "host-scope.jsonl")):
            if server and server["child"].poll() is None:
                try:
                    receipt = close_server(server, binding, path)
                    result[name]["cleanup"] = receipt
                    result["cleanup"][name] = receipt
                    if name == "destination":
                        verify_scope(receipt["scopeMarkers"], server["child"].pid, binding["disposalCapSeconds"])
                        shutil.copyfile(path, root / "host-scope.jsonl")
                        result["cleanup"].update(receipt)
                        result["cleanup"]["pid"] = server["child"].pid
                except Exception:
                    server["child"].kill()
                    server["child"].wait()
        for ref in (binding["master"], binding["afterWriteBackup"]["gzip"], binding["confirmedWritesManifest"]):
            path = repo / ref["path"]
            if path.exists():
                result["inputsAfter"][ref["path"]] = file_record(path)
        cleanup_pid = result["cleanup"].get("pid")
        if cleanup_pid is not None:
            (root / "cleanup.pid").write_text(str(cleanup_pid) + "\n", encoding="ascii")
        (root / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
