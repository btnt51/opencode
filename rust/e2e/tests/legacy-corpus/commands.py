#!/usr/bin/env python3
"""Black-box command registration check for bound legacy plugin fixtures."""

import argparse
import base64
import errno
import hashlib
import json
import os
import pathlib
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import threading
import time
import urllib.error
import urllib.request


TAIL_BYTES = 4096
PASSWORD = "owned-LC01-synthetic-password"
EXPECTED_COMMANDS = {"aft-status", "ctx-status"}


class OutputCapture:
    def __init__(self, pattern=None):
        import re

        self.tail = bytearray()
        self.port = None
        self.ready = threading.Event()
        self.pattern = re.compile(pattern) if pattern else None

    def read(self, stream):
        pending = bytearray()
        while chunk := os.read(stream.fileno(), 4096):
            self.tail.extend(chunk)
            if len(self.tail) > TAIL_BYTES:
                del self.tail[:-TAIL_BYTES]
            if self.pattern:
                pending.extend(chunk)
                match = self.pattern.search(pending)
                if match and self.port is None:
                    self.port = int(match.group(1))
                    self.ready.set()
                if len(pending) > 8192:
                    del pending[:-8192]


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def locate(ref, binding_path):
    path = pathlib.Path(ref["path"])
    return path if path.is_absolute() else binding_path.parent / path


def verify_ref(path, ref):
    if not path.is_file():
        raise AssertionError("bound file missing")
    if path.stat().st_size != int(ref["bytes"]):
        raise AssertionError("bound file size mismatch")
    if digest(path) != str(ref["sha256"]).lower():
        raise AssertionError("bound file SHA-256 mismatch")


def archive_files(archive_path):
    result = {}
    with tarfile.open(archive_path, "r:*") as archive:
        for member in archive.getmembers():
            name = pathlib.PurePosixPath(member.name)
            if not name.parts or name.parts[0] != "package":
                continue
            if member.isfile():
                relative = pathlib.PurePosixPath(*name.parts[1:]).as_posix()
                stream = archive.extractfile(member)
                if stream is None:
                    raise AssertionError("archive contains unreadable regular file")
                result[relative] = stream.read()
            elif not (member.isdir() or member.issym() or member.islnk()):
                raise AssertionError("archive contains unsupported entry")
    if not result:
        raise AssertionError("archive has no package files")
    return result


def regular_files(package):
    result = {}
    for path in package.rglob("*"):
        if path.is_symlink():
            continue
        if path.is_file():
            result[path.relative_to(package).as_posix()] = path.read_bytes()
    return result


def command_names(payload):
    if not isinstance(payload, list):
        raise AssertionError("public command response is not a JSON list")
    return {row.get("name") for row in payload if isinstance(row, dict) and isinstance(row.get("name"), str)}


def sanitize(value, root):
    return str(value).replace(str(root), "<owned-root>").replace(PASSWORD, "<synthetic-credential>")[:300]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--owned-root", required=True)
    parser.add_argument("--binary", required=True)
    args = parser.parse_args()

    started = time.monotonic()
    root = pathlib.Path(args.owned_root).resolve()
    binding_path = pathlib.Path(args.binding).resolve()
    result = {"lastStage": "LC01-binding", "checks": {}, "cleanup": {}}
    proc = None
    port = None
    stdout_capture = None
    stderr_capture = None
    reader_threads = []
    try:
        root.mkdir(parents=True, exist_ok=True)
        binding = json.loads(binding_path.read_text())
        binary_ref = binding["binary"]
        binary = pathlib.Path(args.binary).resolve()
        if binary != locate(binary_ref, binding_path).resolve():
            raise AssertionError("binary argument does not match binding.binary.path")
        verify_ref(binary, binary_ref)
        entrypoint = pathlib.Path(binding["entrypoint"]).resolve()
        for ref in binding["pinnedSources"]:
            verify_ref(locate(ref, binding_path), ref)
        if not entrypoint.is_file() or entrypoint not in {locate(ref, binding_path).resolve() for ref in binding["pinnedSources"]}:
            raise AssertionError("historical entrypoint is not a pinned source")
        cwd = pathlib.Path(binding["cwd"]).resolve()
        if not cwd.is_dir():
            raise AssertionError("historical CLI cwd is missing")
        fixtures = binding["pluginFixtures"]
        if not isinstance(fixtures, list) or len(fixtures) != 2:
            raise AssertionError("binding must contain exactly two legacy plugin fixtures")
        if {fixture.get("command") for fixture in fixtures} != EXPECTED_COMMANDS:
            raise AssertionError("fixture commands do not match the required legacy commands")
        result["checks"]["bound_cli"] = "pass"

        result["lastStage"] = "LC01-fixtures"
        copied = []
        aft_binary = None
        for index, fixture in enumerate(fixtures):
            fixture_root = pathlib.Path(fixture["fixtureRoot"])
            fixture_root = (fixture_root if fixture_root.is_absolute() else binding_path.parent / fixture_root).resolve()
            archive = locate(fixture["archive"], binding_path)
            lockfile = locate(fixture["fixtureLock"], binding_path)
            verify_ref(archive, fixture["archive"])
            verify_ref(lockfile, fixture["fixtureLock"])
            package_name = fixture["packageName"]
            package_source = fixture_root / "node_modules" / pathlib.Path(*package_name.split("/"))
            if not package_source.is_dir():
                raise AssertionError("staged installed plugin package is missing")
            expected = archive_files(archive)
            installed = regular_files(package_source)
            if installed.keys() != expected.keys() or any(installed[name] != expected[name] for name in expected):
                raise AssertionError("installed plugin regular files differ from its bound archive")
            copied_root = root / "fixtures" / str(index)
            shutil.copytree(fixture_root, copied_root, symlinks=True)
            package_copy = copied_root / "node_modules" / pathlib.Path(*package_name.split("/"))
            entry = pathlib.PurePosixPath(fixture["entry"])
            if entry.is_absolute() or ".." in entry.parts:
                raise AssertionError("plugin entry must be relative to its installed package")
            plugin_entry = package_copy.joinpath(*entry.parts)
            if not plugin_entry.is_file():
                raise AssertionError("legacy plugin entry is missing")
            copied.append({"fixture": fixture, "root": copied_root, "package": package_copy, "entry": plugin_entry})
            if fixture.get("nativeRelativePath"):
                native_rel = pathlib.PurePosixPath(fixture["nativeRelativePath"])
                if not native_rel.parts or native_rel.parts[0] != "node_modules" or ".." in native_rel.parts:
                    raise AssertionError("nativeRelativePath must stay under fixture node_modules")
                native_source = fixture_root.joinpath(*native_rel.parts)
                native_ref = fixture["nativeBinary"]
                verify_ref(locate(native_ref, binding_path), native_ref)
                verify_ref(native_source, native_ref)
                aft_binary = copied_root.joinpath(*native_rel.parts)
                verify_ref(aft_binary, native_ref)
        if aft_binary is None:
            raise AssertionError("AFT native binary fixture is missing")
        result["checks"]["fixture_archives_and_native_binary"] = "pass"

        home = root / "home"
        xdg_config = home / ".config"
        project = root / "project"
        xdg_data = root / "xdg-data"
        xdg_cache = root / "xdg-cache"
        xdg_state = root / "xdg-state"
        runtime = root / "runtime"
        tmp = root / "tmp"
        for path in (xdg_config, project, xdg_data, xdg_cache, xdg_state, runtime, tmp):
            path.mkdir(parents=True, exist_ok=True)
        magic_config = xdg_config / "cortexkit" / "magic-context.jsonc"
        magic_config.parent.mkdir(parents=True, exist_ok=True)
        magic_config.write_text(json.dumps({"auto_update": False, "embedding": {"provider": "off"}, "rerank": {"provider": "off"}, "compaction": {"enabled": False}}))
        plugin_urls = [item["entry"].as_uri() for item in copied]
        (project / "opencode.json").write_text(json.dumps({"plugin": plugin_urls}))
        models_path = root / "models.json"
        models_path.write_text("{}\n")
        result["checks"]["isolated_project"] = "pass"

        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(xdg_config),
            "XDG_DATA_HOME": str(xdg_data),
            "XDG_CACHE_HOME": str(xdg_cache),
            "XDG_STATE_HOME": str(xdg_state),
            "XDG_RUNTIME_DIR": str(runtime),
            "TMPDIR": str(tmp),
            "OPENCODE_PASSWORD": PASSWORD,
            "OPENCODE_SERVER_PASSWORD": PASSWORD,
            "OPENCODE_DB": str(root / "db.sqlite"),
            "OPENCODE_MODELS_PATH": str(models_path),
            "OPENCODE_DISABLE_MODELS_FETCH": "1",
            "OPENCODE_DISABLE_AUTOUPDATE": "1",
            "AFT_BINARY_PATH": str(aft_binary),
            "npm_config_offline": "true",
            "npm_config_fetch_retries": "0",
            "NO_COLOR": "1",
        }
        result["lastStage"] = "LC02-startup"
        stdout_capture = OutputCapture(rb"opencode server listening on http://127\.0\.0\.1:(\d+)")
        stderr_capture = OutputCapture(rb"opencode server listening on http://127\.0\.0\.1:(\d+)")
        proc = subprocess.Popen(
            [str(binary), "run", str(entrypoint), "serve", "--hostname", "127.0.0.1", "--port", "0"],
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
            start_new_session=True,
        )
        for capture, stream in ((stdout_capture, proc.stdout), (stderr_capture, proc.stderr)):
            thread = threading.Thread(target=capture.read, args=(stream,), daemon=True)
            thread.start()
            reader_threads.append(thread)
        readiness_deadline = min(started + 300, time.monotonic() + 90)
        while time.monotonic() < readiness_deadline and not (stdout_capture.ready.wait(0.2) or stderr_capture.ready.is_set()):
            if proc.poll() is not None:
                raise AssertionError("historical server exited before readiness")
        port = stdout_capture.port or stderr_capture.port
        if not port:
            raise AssertionError("server readiness deadline exceeded")
        result["lastStage"] = "LC02-ready"
        result["checks"]["server_ready"] = "pass"

        url = f"http://127.0.0.1:{port}/command"
        auth = "Basic " + base64.b64encode(("opencode:" + PASSWORD).encode()).decode()
        query_deadline = min(started + 300, time.monotonic() + 90)
        names = set()
        last_status = None
        last_error = None
        while time.monotonic() < query_deadline:
            request = urllib.request.Request(url, headers={"Authorization": auth, "x-opencode-directory": str(project)})
            try:
                with urllib.request.urlopen(request, timeout=max(0.1, min(8, query_deadline - time.monotonic()))) as response:
                    last_status = response.status
                    payload = json.loads(response.read())
                names = command_names(payload)
                if EXPECTED_COMMANDS.issubset(names):
                    break
                last_error = "expected legacy commands are not both registered yet"
            except urllib.error.HTTPError as error:
                last_status = error.code
                last_error = f"public command endpoint returned HTTP {error.code}"
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
                last_error = type(error).__name__
            time.sleep(0.25)
        result["lastStage"] = "LC03-command"
        result["command_check"] = {"http_status": last_status, "observed_names": sorted(names & EXPECTED_COMMANDS)}
        if last_status != 200:
            raise AssertionError(last_error or "public command endpoint did not return HTTP 200")
        missing = EXPECTED_COMMANDS - names
        if missing:
            raise AssertionError("public command list missing: " + ", ".join(sorted(missing)))
        result["checks"]["legacy_commands"] = "pass"
    except Exception as error:
        result["failure"] = sanitize(error, root)
    finally:
        result["cleanup"]["readiness_reached_before_cleanup"] = bool(port)
        group_reaped = proc is None
        if proc is not None:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
            group_deadline = time.monotonic() + 5
            while time.monotonic() < group_deadline:
                try:
                    os.killpg(proc.pid, 0)
                except ProcessLookupError:
                    group_reaped = True
                    break
                time.sleep(0.1)
            if not group_reaped:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    group_reaped = True
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline and not group_reaped:
                    try:
                        os.killpg(proc.pid, 0)
                    except ProcessLookupError:
                        group_reaped = True
                        break
                    time.sleep(0.1)
            if proc.poll() is None:
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=3)
        for thread in reader_threads:
            thread.join(timeout=2)
        result["cleanup"]["server_reaped"] = group_reaped and (proc is None or proc.poll() is not None)
        if stdout_capture is not None:
            result["stdout_tail"] = sanitize(bytes(stdout_capture.tail).decode("utf-8", errors="replace"), root)[-TAIL_BYTES:]
        if stderr_capture is not None:
            result["stderr_tail"] = sanitize(bytes(stderr_capture.tail).decode("utf-8", errors="replace"), root)[-TAIL_BYTES:]
        if port is not None:
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=1):
                    refused = False
            except OSError as error:
                refused = error.errno == errno.ECONNREFUSED
            result["cleanup"]["connection_refused"] = refused
        result["elapsed_seconds"] = round(time.monotonic() - started, 2)
        root.mkdir(parents=True, exist_ok=True)
        (root / "result.json").write_text(json.dumps(result, sort_keys=True) + "\n")
    return 1 if "failure" in result or result["cleanup"].get("connection_refused") is not True or not result["cleanup"].get("server_reaped") else 0


if __name__ == "__main__":
    sys.exit(main())
