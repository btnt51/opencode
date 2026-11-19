#!/usr/bin/env python3
"""Observe prepared compaction input at the exported native strategy boundary."""

import argparse
import hashlib
import importlib.util
import json
import re
import signal
import socket
import subprocess
import time
from pathlib import Path
from urllib.parse import urlsplit

CASE = "PR-PREPARED"
NS_QUALIFICATION = "specs/rust-m0r1-native-strategy-order-qualification.json"
NS_BINDING = "specs/evidence/rust-m0r1-native-strategy-order/runtime-binding-attempt5.json"
NS_CANDIDATE = "specs/evidence/rust-m0r1-native-strategy-order/candidate-attempt5.json"
NS_GENERATOR = "specs/evidence/rust-m0r1-native-strategy-order/run-native-strategy.py"
NS_ADAPTER = "specs/evidence/rust-m0r1-native-strategy-order/native-strategy.ts"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def reference(repo, value, label):
    path = Path(value["path"])
    if not path.is_absolute():
        path = repo / path
    actual = {"bytes": path.stat().st_size, "sha256": digest(path)}
    if actual != {"bytes": value["bytes"], "sha256": value["sha256"]}:
        raise RuntimeError(f"Pinned {label} identity changed")
    return path


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def link_package(package_root, name, target):
    link = package_root / name
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(target, target_is_directory=True)


def child_diagnostic(stdout, stderr):
    text = (stdout + b"\n" + stderr).decode("utf-8", "replace")[:200_000]
    summary = re.search(r"\b(\d+)\s+pass(?:ed)?\b.{0,100}?\b(\d+)\s+fail(?:ed)?\b", text,
                        re.IGNORECASE | re.DOTALL)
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


def close_owned_listener(url):
    parsed = urlsplit(url)
    if parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or not parsed.port:
        raise RuntimeError("Owned provider endpoint did not use loopback")
    try:
        with socket.create_connection((parsed.hostname, parsed.port), timeout=0.25):
            raise RuntimeError("Owned provider listener remained open after teardown")
    except OSError:
        return


def load_ns_generator(path):
    spec = importlib.util.spec_from_file_location("accepted_ns_generator", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Accepted native strategy generator could not be imported")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not callable(getattr(module, "make_test", None)):
        raise RuntimeError("Accepted native strategy generator has no make_test function")
    return module


def run(binding_path, bun_path, owned_root):
    binding_path = binding_path.resolve(strict=True)
    repo = binding_path.parents[3]
    binding = json.loads(binding_path.read_text())
    owned_root = owned_root.resolve(strict=True)
    output_path = owned_root / "result.json"
    result = {"schemaVersion": 1, "task": "M0.47.r02", "caseID": CASE, "status": "failed"}
    phase = "inputs"
    child = None
    try:
        bun = reference(repo, binding["binary"], "Bun")
        if Path(bun_path).resolve(strict=True) != bun:
            raise RuntimeError("Unexpected Bun executable")

        accepted_ns_qualification = reference(repo, binding["acceptedNSQualification"], "accepted NS qualification")
        accepted_ns_binding_path = reference(repo, binding["acceptedNSBinding"], "accepted NS binding")
        accepted_ns_candidate = reference(repo, binding["acceptedNSCandidate"], "accepted NS candidate")
        accepted_ns_generator = reference(repo, binding["acceptedNSGenerator"], "accepted NS generator")
        accepted_ns_adapter = reference(repo, binding["acceptedNSAdapter"], "accepted NS adapter")
        qualification = json.loads(accepted_ns_qualification.read_text())
        native_binding = json.loads(accepted_ns_binding_path.read_text())
        native_candidate = json.loads(accepted_ns_candidate.read_text())
        if qualification.get("task") != "M0.47.r01" or qualification.get("status") != "accepted":
            raise RuntimeError("Native strategy-order prerequisite is not accepted")
        if native_binding.get("attempt") != 5 or native_candidate.get("attempt") != 5:
            raise RuntimeError("Accepted native strategy-order attempt does not match")
        for key, path in (("runner", accepted_ns_generator), ("adapter", accepted_ns_adapter)):
            accepted = native_binding[key]
            if (accepted["bytes"], accepted["sha256"]) != (path.stat().st_size, digest(path)):
                raise RuntimeError("Accepted NS generator identity changed")

        pinned_refs = {item["path"]: item for item in binding["pinnedSources"]}
        pinned = {key: reference(repo, item, key) for key, item in pinned_refs.items()}
        ns_pinned_refs = {item["path"]: item for item in native_binding["pinnedSources"]}
        ns_pinned = {key: reference(repo, item, key) for key, item in ns_pinned_refs.items()}
        source_path = pinned["rust/target/v2-baseline/packages/core/test/session-native-compaction.test.ts"]
        helpers = {
            "effect": pinned["rust/target/v2-baseline/packages/core/test/lib/effect.ts"],
            "host": pinned["rust/target/v2-baseline/packages/core/test/plugin/host.ts"],
        }
        adapter = reference(repo, binding["adapter"], "prepared request adapter")
        core = repo / "rust/target/v2-baseline/packages/core"
        packages = repo / "rust/target/v2-baseline/packages"
        for name, target in {
            "ai": packages / "ai",
            "core": core,
            "plugin": packages / "plugin",
            "schema": packages / "schema",
            "util": packages / "util",
        }.items():
            link_package(owned_root / "node_modules" / "@opencode", name, target)
        link_package(
            owned_root / "node_modules",
            "effect",
            repo / "rust/target/v2-baseline/node_modules/.bun/effect@4.0.0-rc.112/node_modules/effect",
        )
        link_package(
            owned_root / "node_modules",
            "drizzle-orm",
            repo / "rust/target/v2-baseline/packages/core/node_modules/drizzle-orm",
        )

        phase = "fixture-assembly"
        generator = load_ns_generator(accepted_ns_generator)
        generated_test = generator.make_test(source_path.read_text(), helpers, adapter, owned_root)
        database_path = owned_root / "data" / "prepared-compaction.sqlite"
        database_path.parent.mkdir(exist_ok=True)
        preload = pinned["rust/target/v2-baseline/packages/core/test/preload.ts"]
        core_bunfig = pinned["rust/target/v2-baseline/packages/core/bunfig.toml"]
        workspace_bunfig = pinned["rust/target/v2-baseline/bunfig.toml"]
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
            "PR_PREPARED_RESULT_PATH": str(output_path),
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
        command = [
            str(bun),
            "test",
            "--preload",
            str(preload),
            "--timeout",
            "30000",
            "--test-name-pattern",
            "PR-PREPARED",
            str(generated_test),
        ]
        child = subprocess.Popen(
            command,
            cwd=owned_root,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )
        try:
            stdout, stderr = child.communicate(timeout=binding.get("operationCapSeconds", 40))
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGTERM)
            try:
                stdout, stderr = child.communicate(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                stdout, stderr = child.communicate()
            result.update(
                process={
                    "pid": child.pid,
                    "exitCode": child.returncode,
                    "reaped": child.poll() is not None,
                    "stdoutSHA256": hashlib.sha256(stdout).hexdigest(),
                    "stderrSHA256": hashlib.sha256(stderr).hexdigest(),
                },
                childDiagnostic=child_diagnostic(stdout, stderr),
                failedPhase="test-timeout",
                timeout=True,
            )
            write(output_path, result)
            raise TimeoutError("Prepared request case exceeded its bound")

        child_result = json.loads(output_path.read_text()) if output_path.is_file() else dict(result)
        child_result["process"] = {
            "pid": child.pid,
            "exitCode": child.returncode,
            "reaped": child.poll() is not None,
            "elapsedSeconds": time.monotonic() - started,
            "stdoutSHA256": hashlib.sha256(stdout).hexdigest(),
            "stderrSHA256": hashlib.sha256(stderr).hexdigest(),
        }
        child_result["childDiagnostic"] = child_diagnostic(stdout, stderr)
        child_result["testInvocation"] = {
            "cwd": "<owned-root>",
            "entrypoint": generated_test.name,
            "ownedAbsoluteTarget": str(generated_test) == str(owned_root / generated_test.name),
            "pinnedPreload": "rust/target/v2-baseline/packages/core/test/preload.ts",
            "preloadSHA256": digest(preload),
            "pinnedCoreTestRootPolicy": "owned test target runs from its isolated cwd",
            "bunfigInputs": {
                "core": {"bytes": core_bunfig.stat().st_size, "sha256": digest(core_bunfig)},
                "workspace": {"bytes": workspace_bunfig.stat().st_size, "sha256": digest(workspace_bunfig)},
            },
        }
        if child_result.get("status") != "passed" or child.returncode != 0:
            if "failedPhase" not in child_result:
                child_result["failedPhase"] = (
                    "test-module-or-layer-setup" if not output_path.is_file() else "bun-test-outcome"
                )
            phase = "public-provider-guard-cleanup"
            endpoint = child_result.get("providerEndpoint")
            if endpoint:
                close_owned_listener(endpoint)
                child_result["providerListenerRefused"] = True
            write(output_path, child_result)
            raise RuntimeError("PR-PREPARED did not pass")

        phase = "provider-listener-cleanup"
        endpoint = child_result.get("providerEndpoint")
        if not endpoint:
            raise RuntimeError("Owned provider endpoint was not recorded")
        close_owned_listener(endpoint)
        child_result["providerListenerRefused"] = True
        if not database_path.is_file():
            raise RuntimeError("Owned SQLite database was not created")
        child_result["cleanup"] = {
            "fixtureScopeDisposed": True,
            "providerListenerRefused": True,
            "ownedDatabase": str(database_path.relative_to(owned_root)),
            "ownedRoot": True,
        }
        child_result["inputIdentities"] = {
            key: {"bytes": path.stat().st_size, "sha256": digest(path)}
            for key, path in pinned.items()
        }
        child_result["acceptedNSGenerator"] = {
            "qualification": str(accepted_ns_qualification.relative_to(repo)),
            "qualificationStatus": qualification["status"],
            "attempt": qualification["attempt"],
            "generatorSHA256": digest(accepted_ns_generator),
            "adapterSHA256": digest(accepted_ns_adapter),
            "inputIdentities": {
                key: {"bytes": path.stat().st_size, "sha256": digest(path)}
                for key, path in ns_pinned.items()
            },
        }
        write(output_path, child_result)
    except BaseException as error:
        if child is not None and child.poll() is None:
            os.killpg(child.pid, signal.SIGTERM)
            try:
                child.wait(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()
        if output_path.is_file():
            try:
                result = json.loads(output_path.read_text())
            except (OSError, ValueError):
                pass
        result["status"] = "failed"
        result.setdefault("failedPhase", phase)
        result.setdefault("failure", f"{phase} failed")
        if isinstance(error, TimeoutError):
            result["timeout"] = True
        write(output_path, result)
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
