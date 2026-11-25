#!/usr/bin/env python3
"""Black-box checks for the published AFT plugin on a bound CLI."""

import argparse
import errno
import json
import os
import pathlib
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import magic


PLUGIN_ID = "aft-opencode"
STDOUT_TAIL_BYTES = 4096
REQUEST_CAP_SECONDS = 8
READINESS_SECONDS = 100
OUTER_CAP_SECONDS = 300


def request(base, password, method, route, timeout, body=None):
    import base64

    headers = {
        "Authorization": "Basic "
        + base64.b64encode(("opencode:" + password).encode()).decode()
    }
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    req = urllib.request.Request(base + route, headers=headers, method=method, data=data)
    try:
        with urllib.request.urlopen(req, timeout=max(0.1, timeout)) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read()
    if status != 200:
        raise AssertionError(f"{method} public endpoint returned HTTP {status}")
    return json.loads(raw) if raw else None


def sanitize(value, root, password):
    return str(value).replace(str(root), "<owned-root>").replace(password, "<synthetic-credential>")[:300]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--owned-root", required=True)
    args = parser.parse_args()

    started = time.monotonic()
    root = pathlib.Path(args.owned_root).resolve()
    binding_path = pathlib.Path(args.binding).resolve()
    result = {"stage": "AFT", "checks": {}, "cleanup": {}}
    proc = None
    port = None
    password = "owned-AFT-synthetic-password"
    try:
        root.mkdir(parents=True, exist_ok=True)
        binding = json.loads(binding_path.read_text())
        binary_ref = binding["binary"]
        binary = pathlib.Path(args.binary).resolve()
        if binary != magic.locate(binary_ref, binding_path).resolve():
            raise AssertionError("binary argument does not match binding.binary.path")
        for key in ("binary", "pluginArchive", "fixtureLock", "nativeBinary"):
            magic.verify_ref(magic.locate(binding[key], binding_path), binding[key])
        for ref in binding["pinnedSources"]:
            magic.verify_ref(magic.locate(ref, binding_path), ref)
        result["checks"]["bound_refs"] = "pass"

        fixture_root = pathlib.Path(binding["fixtureRoot"]).resolve()
        native_source = fixture_root / binding["nativeRelativePath"]
        magic.verify_ref(native_source, binding["nativeBinary"])
        fixture_package = fixture_root / "node_modules" / "@cortexkit" / "aft-opencode"
        if not fixture_package.is_dir():
            raise AssertionError("staged installed AFT package is missing")
        expected = magic.archive_files(magic.locate(binding["pluginArchive"], binding_path))
        installed = magic.regular_files(fixture_package)
        if installed.keys() != expected.keys() or any(installed[name] != expected[name] for name in expected):
            raise AssertionError("installed AFT regular files differ from the bound archive")
        result["checks"]["installed_archive_bytes"] = "pass"

        dependencies = root / "dependencies"
        shutil.copytree(fixture_root / "node_modules", dependencies / "node_modules", symlinks=True)
        package = dependencies / "node_modules" / "@cortexkit" / "aft-opencode"
        native_binary = dependencies / pathlib.Path(binding["nativeRelativePath"])
        magic.verify_ref(native_binary, binding["nativeBinary"])
        result["checks"]["fixture_copy"] = "pass"

        home = root / "home"
        xdg_config = home / ".config"
        config = root / "config"
        project = root / "project"
        xdg_data = root / "xdg-data"
        xdg_cache = root / "xdg-cache"
        xdg_state = root / "xdg-state"
        runtime = root / "runtime"
        tmp = root / "tmp"
        for path in (xdg_config, config, project, xdg_data, xdg_cache, xdg_state, runtime, tmp):
            path.mkdir(parents=True, exist_ok=True)
        (config / "opencode.json").write_text(json.dumps({"plugins": [str(package)]}))
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(xdg_config),
            "XDG_DATA_HOME": str(xdg_data),
            "XDG_CACHE_HOME": str(xdg_cache),
            "XDG_STATE_HOME": str(xdg_state),
            "XDG_RUNTIME_DIR": str(runtime),
            "TMPDIR": str(tmp),
            "OPENCODE_CONFIG_DIR": str(config),
            "OPENCODE_PASSWORD": password,
            "OPENCODE_DISABLE_MODELS_FETCH": "1",
            "OPENCODE_DISABLE_AUTOUPDATE": "1",
            "AFT_BINARY_PATH": str(native_binary),
            "NO_COLOR": "1",
        }
        proc = subprocess.Popen(
            [str(binary), "serve", "--hostname", "127.0.0.1", "--port", "0"],
            cwd=project,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            bufsize=0,
        )
        capture = magic.StartupOutput()
        reader = threading.Thread(target=capture.read, args=(proc.stdout,), daemon=True)
        reader.start()
        deadline = min(started + OUTER_CAP_SECONDS, time.monotonic() + READINESS_SECONDS)
        while time.monotonic() < deadline and not capture.ready.wait(0.2):
            if proc.poll() is not None:
                raise AssertionError("published server exited before readiness")
        if not capture.port:
            raise AssertionError("server readiness deadline exceeded")
        port = capture.port
        result["checks"]["server_ready"] = "pass"
        base = f"http://127.0.0.1:{port}"
        query = urllib.parse.urlencode({"location[directory]": str(project)})

        result["stage"] = "AFT-config"
        config_rows = request(base, password, "GET", "/api/config?" + query, REQUEST_CAP_SECONDS)
        configured = isinstance(config_rows, list) and any(
            isinstance(row, dict)
            and isinstance(row.get("info"), dict)
            and str(package) in row["info"].get("plugins", [])
            for row in config_rows
        )
        result["config_check"] = {
            "document_count": len(config_rows) if isinstance(config_rows, list) else 0,
            "plugin_configured": configured,
            "package_directory": str(package),
        }
        if not configured:
            raise AssertionError("scoped public config does not include the owned AFT package directory")
        result["checks"]["scoped_config"] = "pass"

        result["stage"] = "AFT-plugin"
        plugin_deadline = min(started + OUTER_CAP_SECONDS, time.monotonic() + 40)
        plugin_states = []
        plugin_errors = []
        while time.monotonic() < plugin_deadline:
            response = request(
                base, password, "GET", "/api/plugin?" + query,
                min(REQUEST_CAP_SECONDS, plugin_deadline - time.monotonic()),
            )
            rows = response.get("data") if isinstance(response, dict) else None
            if not isinstance(rows, list):
                raise AssertionError("public plugin response data is not an array")
            target = [row for row in rows if isinstance(row, dict) and row.get("id") == PLUGIN_ID]
            plugin_states = [row.get("state", {}).get("status", "unknown") for row in target]
            plugin_errors = [
                sanitize(row.get("state", {}).get("error", ""), root, password)
                for row in target
                if row.get("state", {}).get("error")
            ]
            if "active" in plugin_states:
                break
            time.sleep(0.25)
        result["plugin_inventory"] = {"states": plugin_states, "errors": plugin_errors}
        if "active" not in plugin_states:
            raise AssertionError("AFT plugin did not become active")
        result["checks"]["plugin_active"] = "pass"

        result["stage"] = "AFT-status"
        response = request(
            base,
            password,
            "POST",
            "/api/rpc/aft/getStatus?" + query,
            REQUEST_CAP_SECONDS,
            {"input": {}},
        )
        output = response.get("output") if isinstance(response, dict) else None
        status_value = output.get("status") if isinstance(output, dict) else None
        if not isinstance(output, dict) or output.get("success") is not True or not status_value:
            raise AssertionError("public AFT getStatus response was unsuccessful or had an empty status")
        result["status"] = status_value
        result["checks"]["get_status"] = "pass"
    except Exception as error:
        result["failure"] = sanitize(error, root, password)
    finally:
        result["cleanup"]["readiness_reached_before_cleanup"] = bool(port)
        if proc is not None and proc.poll() is None:
            proc.send_signal(signal.SIGTERM)
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)
        if "reader" in locals():
            reader.join(timeout=2)
        result["cleanup"]["server_reaped"] = proc is None or proc.poll() is not None
        if "capture" in locals():
            tail = bytes(capture.tail).replace(str(root).encode(), b"<owned-root>").replace(
                password.encode(), b"<synthetic-credential>"
            )
            result["startup_output_tail"] = tail[-STDOUT_TAIL_BYTES:].decode("utf-8", errors="replace")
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
