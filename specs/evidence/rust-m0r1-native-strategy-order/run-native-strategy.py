#!/usr/bin/env python3
"""Run the exported native-strategy precedence observation on the pinned Core."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
from urllib.parse import urlsplit


CASE = "NS-LATER-WINS"
TEST_NAME = 'it.live(\n  "manual trigger persists and continues, retains earlier users repeatedly'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def reference(repo, value, label):
    path = Path(value["path"])
    if not path.is_absolute():
        path = repo / path
    observed = {"path": str(path), "bytes": path.stat().st_size, "sha256": digest(path)}
    if observed["bytes"] != value["bytes"] or observed["sha256"] != value["sha256"]:
        raise RuntimeError(f"Pinned {label} identity changed")
    return path


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def add_package_link(package_root, name, target):
    link = package_root / name
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(target, target_is_directory=True)


def close_owned_listener(url):
    parsed = urlsplit(url)
    if parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or not parsed.port:
        raise RuntimeError("The owned endpoint did not use loopback")
    try:
        with socket.create_connection((parsed.hostname, parsed.port), timeout=0.25):
            raise RuntimeError("The owned provider listener remained open after teardown")
    except OSError:
        return


def child_diagnostic(stdout, stderr):
    text = (stdout + b"\n" + stderr).decode("utf-8", "replace")[:200_000]
    summary = re.search(r"\b(\d+)\s+pass(?:ed)?\b.{0,100}?\b(\d+)\s+fail(?:ed)?\b", text, re.IGNORECASE | re.DOTALL)
    missing = re.search(
        r"(?:Cannot find package|Cannot find module)\s+['\"]?([A-Za-z0-9@_./+-]{1,120})",
        text,
    )
    exception = re.search(r"\b(TypeError|ReferenceError|SyntaxError|ModuleNotFoundError|TimeoutError)\b", text)
    result = {}
    if summary:
        result["testSummary"] = {"passed": int(summary.group(1)), "failed": int(summary.group(2))}
    if missing:
        result["category"] = "missing-package"
        result["package"] = missing.group(1)
    elif exception:
        result["category"] = exception.group(1)
    elif not result:
        result["category"] = "nonzero-test-exit"
    return result


def make_test(source, helpers, adapter, owned_root):
    boundary = source.find(TEST_NAME)
    if boundary < 0:
        raise RuntimeError("Pinned setup boundary was not found")
    prefix = source[:boundary].rstrip()
    prefix = prefix.replace(
        'import { testEffect } from "./lib/effect"',
        f'import {{ testEffect }} from "{helpers["effect"].as_posix()}"',
    )
    prefix = prefix.replace(
        'import { host } from "./plugin/host"',
        f'import {{ host }} from "{helpers["host"].as_posix()}"',
    )
    prefix = prefix.replace(
        'import { SessionHistory } from "@opencode/core/session/history"',
        'import { and, eq } from "drizzle-orm"\nimport { SessionHistory } from "@opencode/core/session/history"\nimport { SessionMessageTable } from "@opencode/core/session/sql"',
    )
    if prefix.count("Database.node,") != 1:
        raise RuntimeError("Pinned setup did not contain one database node")
    if prefix.count("    [Bus.node.replace(Bus.configured({ persist: true }))],") != 1:
        raise RuntimeError("Pinned app-layer replacement boundary changed")
    database_expression = "Database.node.replace(Database.configured({ path: process.env.NATIVE_STRATEGY_DATABASE! }))"
    prefix = prefix.replace(
        "    [Bus.node.replace(Bus.configured({ persist: true }))],",
        f"    [{database_expression}, Bus.node.replace(Bus.configured({{ persist: true }}))],",
        1,
    )
    if "    state,\n    blocked," not in prefix:
        raise RuntimeError("Pinned setup endpoint return surface changed")
    prefix = prefix.replace("    state,\n    blocked,", "    state,\n    providerEndpoint: server.url.origin,\n    blocked,", 1)
    if "    sessionID,\n    store," not in prefix:
        raise RuntimeError("Pinned setup database return surface changed")
    prefix = prefix.replace("    sessionID,\n    store,", "    sessionID,\n    db,\n    store,", 1)
    output = owned_root / "native-strategy-order.test.ts"
    output.write_text(prefix + "\n\n" + adapter.read_text())
    return output


def run(binding_path, bun_path, owned_root):
    binding_path = binding_path.resolve(strict=True)
    repo = binding_path.parents[3]
    binding = json.loads(binding_path.read_text())
    owned_root = owned_root.resolve(strict=True)
    output_path = owned_root / "result.json"
    initial = {"schemaVersion": 1, "task": "M0.47.r01", "caseID": CASE, "status": "failed"}
    phase = "input-identities"
    try:
        binary = reference(repo, binding["binary"], "Bun")
        if Path(bun_path).resolve(strict=True) != binary:
            raise RuntimeError("Unexpected Bun executable")

        pinned_refs = {item["path"]: item for item in binding["pinnedSources"]}
        pinned = {key: reference(repo, item, key) for key, item in pinned_refs.items()}
        test_source = pinned["rust/target/v2-baseline/packages/core/test/session-native-compaction.test.ts"]
        core_test_config = pinned["rust/target/v2-baseline/packages/core/bunfig.toml"]
        workspace_test_config = pinned["rust/target/v2-baseline/bunfig.toml"]
        test_preload = pinned["rust/target/v2-baseline/packages/core/test/preload.ts"]
        adapter = reference(repo, binding["adapter"], "native-strategy adapter")
        bun = Path(bun_path).resolve(strict=True)
        binary_identity = {"path": str(bun), "bytes": bun.stat().st_size, "sha256": digest(bun)}
        expected_binary = binding["binary"]
        if (binary_identity["bytes"], binary_identity["sha256"]) != (
            expected_binary["bytes"], expected_binary["sha256"]
        ):
            raise RuntimeError("Bound Bun executable identity changed")
        core = repo / "rust/target/v2-baseline/packages/core"
        packages = repo / "rust/target/v2-baseline/packages"
        helpers = {
            "effect": pinned["rust/target/v2-baseline/packages/core/test/lib/effect.ts"],
            "host": pinned["rust/target/v2-baseline/packages/core/test/plugin/host.ts"],
        }
        for name, target in {
            "ai": packages / "ai",
            "core": core,
            "plugin": packages / "plugin",
            "schema": packages / "schema",
            "util": packages / "util",
        }.items():
            add_package_link(owned_root / "node_modules" / "@opencode", name, target)
        add_package_link(
            owned_root / "node_modules",
            "effect",
            repo / "rust/target/v2-baseline/node_modules/.bun/effect@4.0.0-rc.112/node_modules/effect",
        )
        add_package_link(
            owned_root / "node_modules",
            "drizzle-orm",
            repo / "rust/target/v2-baseline/packages/core/node_modules/drizzle-orm",
        )

        phase = "fixture-assembly"
        generated_test = make_test(test_source.read_text(), helpers, adapter, owned_root)
        database_path = owned_root / "data" / "native-strategy.sqlite"
        database_path.parent.mkdir(exist_ok=True)
        env = {
            "PATH": "/usr/sbin:/usr/bin:/sbin:/bin:/home/btnt51/.bun/bin",
            "HOME": str(owned_root / "home"),
            "OPENCODE_TEST_HOME": str(owned_root / "home"),
            "XDG_CONFIG_HOME": str(owned_root / "config"),
            "XDG_DATA_HOME": str(owned_root / "data"),
            "XDG_STATE_HOME": str(owned_root / "state"),
            "XDG_CACHE_HOME": str(owned_root / "cache"),
            "XDG_RUNTIME_DIR": str(owned_root / "runtime"),
            "TMPDIR": str(owned_root / "tmp"),
            "OPENCODE_TEST_ROOT": str(owned_root),
            "OPENCODE_DB": ":memory:",
            "NPM_CONFIG_AUDIT": "false",
            "NATIVE_STRATEGY_DATABASE": str(database_path),
            "NATIVE_STRATEGY_RESULT_PATH": str(output_path),
            "OPENCODE_DISABLE_AUTOUPDATE": "1",
            "OPENCODE_DISABLE_MODELS_FETCH": "1",
            "OPENCODE_CONFIG_CONTENT": "{}",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "LANG": "C.UTF-8",
            "TZ": "UTC",
            "NO_COLOR": "1",
        }
        phase = "focused-test"
        started = time.monotonic()
        command = [str(bun), "test", "--preload", str(test_preload), "--timeout", "30000",
                   "--test-name-pattern", "NS-LATER-WINS", str(generated_test)]
        child = subprocess.Popen(command, cwd=owned_root, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 start_new_session=True)
        try:
            stdout, stderr = child.communicate(timeout=binding.get("operationCapSeconds", 40))
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGTERM)
            try:
                stdout, stderr = child.communicate(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                stdout, stderr = child.communicate()
            initial["process"] = {
                "pid": child.pid,
                "exitCode": child.returncode,
                "reaped": child.poll() is not None,
                "stdoutSHA256": hashlib.sha256(stdout).hexdigest(),
                "stderrSHA256": hashlib.sha256(stderr).hexdigest(),
            }
            initial["childDiagnostic"] = child_diagnostic(stdout, stderr)
            initial["testInvocation"] = {
                "cwd": "<owned-root>",
                "entrypoint": generated_test.name,
                "ownedAbsoluteTarget": True,
                "pinnedPreload": "rust/target/v2-baseline/packages/core/test/preload.ts",
                "preloadSHA256": digest(test_preload),
                "pinnedCoreTestRootPolicy": "pinned root is bypassed by executing only this owned absolute test target",
                "bunfigInputs": {
                    "core": {"bytes": core_test_config.stat().st_size, "sha256": digest(core_test_config)},
                    "workspace": {"bytes": workspace_test_config.stat().st_size, "sha256": digest(workspace_test_config)},
                },
            }
            write(output_path, initial)
            raise TimeoutError("Focused native strategy case exceeded its bound")
        result = json.loads(output_path.read_text()) if output_path.is_file() else dict(initial)
        result["process"] = {
            "pid": child.pid,
            "exitCode": child.returncode,
            "reaped": child.poll() is not None,
            "elapsedSeconds": time.monotonic() - started,
            "stdoutSHA256": hashlib.sha256(stdout).hexdigest(),
            "stderrSHA256": hashlib.sha256(stderr).hexdigest(),
        }
        result["childDiagnostic"] = child_diagnostic(stdout, stderr)
        result["testInvocation"] = {
            "cwd": "<owned-root>",
            "entrypoint": generated_test.name,
            "ownedAbsoluteTarget": str(generated_test) == str(owned_root / generated_test.name),
            "pinnedPreload": "rust/target/v2-baseline/packages/core/test/preload.ts",
            "preloadSHA256": digest(test_preload),
            "pinnedCoreTestRootPolicy": "pinned root is bypassed by executing only this owned absolute test target",
            "bunfigInputs": {
                "core": {"bytes": core_test_config.stat().st_size, "sha256": digest(core_test_config)},
                "workspace": {"bytes": workspace_test_config.stat().st_size, "sha256": digest(workspace_test_config)},
            },
        }
        if result.get("status") != "passed" or child.returncode != 0:
            if not output_path.is_file() or "failedPhase" not in result:
                result["failedPhase"] = "test-module-or-layer-setup"
            endpoint = result.get("providerEndpoint")
            phase = "provider-listener-cleanup"
            if endpoint:
                close_owned_listener(endpoint)
                result["providerListenerRefused"] = True
            write(output_path, result)
            raise RuntimeError("NS-LATER-WINS did not pass")
        endpoint = result.get("providerEndpoint")
        if not endpoint:
            raise RuntimeError("Owned endpoint identity was not recorded")
        phase = "provider-listener-cleanup"
        close_owned_listener(endpoint)
        result["providerListenerRefused"] = True
        after_sources = {
            key: {"bytes": path.stat().st_size, "sha256": digest(path)}
            for key, path in pinned.items()
        }
        if any((after_sources[key]["bytes"], after_sources[key]["sha256"]) != (
            pinned_refs[key]["bytes"], pinned_refs[key]["sha256"]
        ) for key in after_sources):
            raise RuntimeError("Pinned Original inputs changed during the observation")
        if not database_path.is_file():
            raise RuntimeError("Owned SQLite database was not created")
        result["cleanup"] = {
            "scopeDisposed": True,
            "providerListenerRefused": True,
            "ownedDatabase": str(database_path.relative_to(owned_root)),
            "ownedRoot": True,
        }
        result["inputIdentities"] = after_sources
        write(output_path, result)
    except BaseException as error:
        if output_path.is_file():
            try:
                initial = json.loads(output_path.read_text())
            except (OSError, ValueError):
                pass
        initial["status"] = "failed"
        initial.setdefault("failedPhase", phase)
        initial.setdefault("failure", f"{phase} failed")
        if isinstance(error, TimeoutError):
            initial["timeout"] = True
        write(output_path, initial)
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--owned-root", type=Path, required=True)
    args = parser.parse_args()
    run(args.binding, args.binary, args.owned_root)


if __name__ == "__main__":
    main()
