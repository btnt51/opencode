#!/usr/bin/env python3
"""Owned single-case black-box XAI credential migration launcher."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

CASE = "XAI_MIGRATION_PERSIST"
HERE = Path(__file__).resolve().parent
REPO = Path("/home/btnt51/ai/opencode")
HELPERS = {
    "base": (REPO / "rust/e2e/tests/local-discovery/launcher.py", "46b1a570b8eb679e4ef89c9a5f56a972c74a28015a44643c964fd91204f9c460"),
    "external": (REPO / "rust/e2e/tests/external-initial/test_adapter.py", "77ef877a0ead367bb6166970a7a139ff3fc9f6fcba6aa5b9e8d895e578d02e3c"),
    "console_launcher": (REPO / "rust/e2e/tests/opencode-device-lifecycle/launcher.py", "fa5f79a234820df63e9cedd18f696b5fecdc5835d25bf81d303a29da6fd3f045"),
    "console_oracle": (REPO / "rust/e2e/tests/opencode-device-lifecycle/console_oracle.py", "eec3c3e35ca6748b06fb528e27fd02c72d14b8dfa92997c477ea850adf11f181"),
}
LINKS = {
    "@opencode/server": Path("/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/server"),
    "@opencode/core": Path("/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/core"),
    "@opencode/schema": Path("/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/schema"),
    "effect": Path("/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/server/node_modules/effect"),
    "@types/bun": Path("/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/server/node_modules/@types/bun"),
}
BUN = Path("/home/btnt51/.bun/bin/bun")
CURRENT_STAGE = "argument-parse"


def utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def helper_hashes() -> dict[str, str]:
    values: dict[str, str] = {}
    for name, (path, expected) in HELPERS.items():
        actual = digest(path)
        if actual != expected:
            raise RuntimeError(f"accepted helper hash mismatch: {name}")
        values[name] = actual
    return values


def source_hashes() -> dict[str, str]:
    return {path.name: digest(path) for path in (HERE / "runner.ts", HERE / "launcher.py", HERE / "package.json", HERE / "tsconfig.json")}


def validate_proof(proof: dict[str, object], host_namespaces: dict[str, object] | None = None) -> None:
    required = ("at", "pid", "pid1", "ns_user", "ns_mnt", "ns_pid", "ns_net", "link_address_acceptance", "route_acceptance")
    if any(key not in proof for key in required) or proof.get("link_address_acceptance") is not True or proof.get("route_acceptance") is not True:
        raise RuntimeError("accepted namespace proof fields are incomplete")
    if not isinstance(proof.get("pid"), int) or proof["pid"] <= 0 or proof.get("ns_pid") != proof.get("pid1"):
        raise RuntimeError("accepted namespace process identity mismatch")
    for variable, key in (("DR_HOST_NS_USER", "ns_user"), ("DR_HOST_NS_MNT", "ns_mnt"), ("DR_HOST_NS_PID", "ns_pid"), ("DR_HOST_NS_NET", "ns_net")):
        expected = host_namespaces.get(key) if host_namespaces is not None else os.environ.get(variable)
        if host_namespaces is not None and expected is None:
            expected = host_namespaces.get(variable)
        if host_namespaces is not None and expected is None:
            expected = host_namespaces.get(key.removeprefix("ns_"))
        if not expected or proof.get(key) == expected:
            raise RuntimeError(f"accepted namespace identity mismatch: {key}")
    for key in ("links", "addresses4", "addresses6", "routes4", "routes6"):
        commands = proof.get("raw", {}).get(key) if isinstance(proof.get("raw"), dict) else None
        if not isinstance(commands, dict) or commands.get("returncode") != 0 or not all(isinstance(commands.get(field), str) for field in ("stdout", "stderr")) or not isinstance(commands.get("argv"), list):
            raise RuntimeError(f"accepted namespace raw proof is incomplete: {key}")


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(f"xai_migration_owned_{name}", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load documented helper {name}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def validate_links() -> None:
    for name, target in LINKS.items():
        entry = HERE / "node_modules" / name
        if not entry.is_symlink() or not target.exists() or entry.resolve(strict=True) != target.resolve(strict=True):
            raise RuntimeError(f"owned dependency link invalid: {name}")


def save_stage_receipt(evidence: Path, attempt: int, stage: str, input_hashes: list[dict[str, str]], started_at: str, exit_status: int, stdout: str, stderr: str) -> tuple[Path, dict[str, object]]:
    receipt_path = evidence / f"{stage}-attempt{attempt}.json"
    receipt = {
        "schemaVersion": 1, "case": CASE, "attempt": attempt, "stage": stage,
        "inputs": input_hashes, "startedAt": started_at, "completedAt": utc(),
        "exitStatus": exit_status, "stdout": stdout, "stderr": stderr,
    }
    write_json(receipt_path, receipt)
    return receipt_path, receipt


def parse_stage(evidence: Path, attempt: int, stage: str, command: list[str], inputs: tuple[Path, ...]) -> tuple[Path, dict[str, object]]:
    input_hashes = [{"path": str(path), "sha256": digest(path)} for path in inputs]
    started_at = utc()
    try:
        completed = subprocess.run(command, cwd=HERE, check=False, text=True, capture_output=True)
        exit_status = completed.returncode
        stdout = completed.stdout
        stderr = completed.stderr
    except Exception as error:
        exit_status = 127
        stdout = ""
        stderr = f"{type(error).__name__}: {error}"
    return save_stage_receipt(evidence, attempt, stage, input_hashes, started_at, exit_status, stdout, stderr)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--check", dest="mode", action="store_const", const="check")
    modes.add_argument("--run", dest="mode", action="store_const", const="run")
    modes.add_argument("--validate-saved", dest="mode", action="store_const", const="validate-saved")
    parser.add_argument("--attempt", required=True, type=int)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--readiness", type=Path)
    parser.add_argument("--saved-evidence", type=Path)
    parser.add_argument("--origin-readiness", type=Path)
    parser.add_argument("--origin-outer", type=Path)
    parser.add_argument("--origin-error", type=Path)
    return parser.parse_args()


def check(args: argparse.Namespace) -> int:
    evidence = args.evidence
    if not evidence.is_absolute() or not evidence.is_dir():
        raise RuntimeError("--evidence must be an existing absolute directory")
    readiness_path = evidence / f"readiness-attempt{args.attempt}.json"
    python_input = HERE / "launcher.py"
    bun_input = HERE / "runner.ts"
    python_receipt = evidence / f"python-ast-attempt{args.attempt}.json"
    bun_receipt = evidence / f"bun-transpiler-attempt{args.attempt}.json"
    typecheck_receipt = evidence / f"typecheck-attempt{args.attempt}.json"
    if any(path.exists() for path in (readiness_path, python_receipt, bun_receipt, typecheck_receipt, evidence / "typecheck.stdout.txt", evidence / "typecheck.stderr.txt")):
        raise RuntimeError("immutable readiness receipt already exists")
    validate_links()
    hashes = helper_hashes()

    python_parser = "import ast, pathlib, sys; path = pathlib.Path(sys.argv[1]); ast.parse(path.read_text(encoding='utf-8'), filename=str(path), type_comments=True); print(f'parsed {path}')"
    python_receipt, python_result = parse_stage(evidence, args.attempt, "python-ast", [sys.executable, "-c", python_parser, str(python_input)], (python_input,))
    if python_result["exitStatus"] != 0:
        raise RuntimeError(f"Python AST parse failed; receipt at {python_receipt}")

    bun_parser = "const path = process.argv[1]; const source = await Bun.file(path).text(); new Bun.Transpiler({ loader: 'ts' }).transformSync(source); console.log(`parsed ${path}`)"
    bun_receipt, bun_result = parse_stage(evidence, args.attempt, "bun-transpiler", [str(BUN), "-e", bun_parser, str(bun_input)], (bun_input,))
    if bun_result["exitStatus"] != 0:
        raise RuntimeError(f"Bun transform parse failed; receipt at {bun_receipt}")

    typecheck_started_at = utc()
    typecheck_inputs = (HERE / "runner.ts", HERE / "package.json", HERE / "tsconfig.json")
    typecheck_hashes = [{"path": str(path), "sha256": digest(path)} for path in typecheck_inputs]
    try:
        typecheck = subprocess.run([str(BUN), "run", "typecheck"], cwd=HERE, check=False, text=True, capture_output=True)
        typecheck_status = typecheck.returncode
        typecheck_stdout = typecheck.stdout
        typecheck_stderr = typecheck.stderr
    except Exception as error:
        typecheck_status = 127
        typecheck_stdout = ""
        typecheck_stderr = f"{type(error).__name__}: {error}"
    (evidence / "typecheck.stdout.txt").write_text(typecheck_stdout, encoding="utf-8")
    (evidence / "typecheck.stderr.txt").write_text(typecheck_stderr, encoding="utf-8")
    typecheck_receipt, _ = save_stage_receipt(
        evidence, args.attempt, "typecheck", typecheck_hashes,
        typecheck_started_at, typecheck_status, typecheck_stdout, typecheck_stderr,
    )
    if typecheck_status:
        raise RuntimeError(f"strict typecheck failed; evidence at {evidence}")
    readiness = {
        "schemaVersion": 1, "case": CASE, "attempt": args.attempt, "createdAt": utc(),
        "sourceHashes": source_hashes(), "helperHashes": hashes,
        "typecheck": "success", "evidenceDirectory": str(evidence),
        "parseStages": {
            "pythonAst": {"path": str(python_receipt), "sha256": digest(python_receipt)},
            "bunTranspiler": {"path": str(bun_receipt), "sha256": digest(bun_receipt)},
        },
        "typecheckReceipt": {"path": str(typecheck_receipt), "sha256": digest(typecheck_receipt)},
    }
    write_json(readiness_path, readiness)
    print(json.dumps({"readiness": str(readiness_path), "typecheckStdout": str(evidence / "typecheck.stdout.txt"), "typecheckStderr": str(evidence / "typecheck.stderr.txt")}))
    return 0


def validate_child(case_dir: Path) -> dict[str, object]:
    result_path = case_dir / "result.json"
    result = json.loads(result_path.read_text(encoding="utf-8"))
    for name in ("result.json", "migration.lifecycle.jsonl", "readback.lifecycle.jsonl", "migration.db"):
        if not (case_dir / name).exists():
            raise RuntimeError(f"copied child evidence missing: {name}")
    if result.get("case") != CASE or result.get("kind") != "XAI_BROWSER_MIGRATION" or result.get("schemaVersion") != 1:
        raise RuntimeError("copied result identity mismatch")
    validate_oracle(result, case_dir)
    return result


def canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def validate_oracle(result: dict[str, object], case_dir: Path) -> None:
    snapshots = result.get("snapshots")
    orders = result.get("xaiOrder")
    seeds = result.get("seeds")
    if not isinstance(snapshots, dict) or not isinstance(orders, dict) or not isinstance(seeds, list) or len(seeds) != 5:
        raise RuntimeError("public result snapshots/seeds/order shape invalid")
    before = snapshots.get("beforeActivation")
    after = snapshots.get("afterActivation")
    reopened = snapshots.get("afterReopen")
    if not all(isinstance(rows, list) and len(rows) == 5 for rows in (before, after, reopened)):
        raise RuntimeError("public credential snapshots must each contain five records")
    seed_names = [seed.get("name") for seed in seeds if isinstance(seed, dict)]
    if seed_names != ["legacyA", "legacyB", "deviceControl", "keyControl", "otherControl"]:
        raise RuntimeError("public seed order mismatch")
    seed_records = [seed.get("record") for seed in seeds if isinstance(seed, dict)]
    ids = [record.get("id") for record in seed_records if isinstance(record, dict)]
    if len(set(ids)) != 5 or any(not value for value in ids):
        raise RuntimeError("seed IDs are absent or duplicated")
    before_by_id = {row.get("id"): row for row in before if isinstance(row, dict)}
    after_by_id = {row.get("id"): row for row in after if isinstance(row, dict)}
    reopen_by_id = {row.get("id"): row for row in reopened if isinstance(row, dict)}
    if set(before_by_id) != set(ids) or set(after_by_id) != set(ids) or set(reopen_by_id) != set(ids):
        raise RuntimeError("credential IDs changed or unexpected records appeared")
    if canonical(orders.get("before")) != canonical(orders.get("after")) or canonical(orders.get("before")) != canonical(orders.get("reopened")):
        raise RuntimeError("XAI credential ordering changed")
    xai_ids = {record.get("id") for record in seed_records[:4]}
    before_order = orders.get("before")
    if not isinstance(before_order, list) or len(before_order) != 4 or len(set(before_order)) != 4 or set(before_order) != xai_ids:
        raise RuntimeError("pre-activation XAI list does not contain the four unique seeded XAI IDs")
    for index, record_id in enumerate(ids):
        original = before_by_id[record_id]
        migrated = after_by_id[record_id]
        expected = json.loads(json.dumps(original))
        if index < 2:
            expected["value"]["methodID"] = "device"
        if canonical(migrated) != canonical(expected):
            raise RuntimeError(f"credential public fields differ after activation for ID {record_id}")
        if canonical(reopen_by_id[record_id]) != canonical(migrated):
            raise RuntimeError(f"credential public fields differ after graph reopen for ID {record_id}")
    active = result.get("activeAfterActivation")
    if not isinstance(active, dict) or active.get("type") != "credential" or active.get("id") != ids[3] or active.get("method") != "key":
        raise RuntimeError("the key control credential is not active")
    if result.get("oauthMethodIDs") != ["device"]:
        raise RuntimeError("the current XAI OAuth method set is not exactly device")
    database = result.get("databaseFile")
    if not isinstance(database, dict) or database.get("path") != result.get("databasePath"):
        raise RuntimeError("database witness path mismatch")
    if database.get("before", {}).get("exists") is not False or database.get("afterMigration", {}).get("exists") is not True or database.get("afterReadback", {}).get("exists") is not True:
        raise RuntimeError("database file existence observations mismatch")
    graphs = result.get("graphs")
    if not isinstance(graphs, list) or len(graphs) != 2 or [graph.get("name") for graph in graphs] != ["migration", "readback"] or any(graph.get("exit") != "Success" for graph in graphs):
        raise RuntimeError("both actual graph scopes did not complete successfully")
    if result.get("operationError") is not None or result.get("cleanupError") is not None or result.get("cleanupErrors") != []:
        raise RuntimeError("operation or cleanup errors were recorded")
    for phase in ("migration", "readback"):
        marker_path = case_dir / f"{phase}.lifecycle.jsonl"
        events = [json.loads(line) for line in marker_path.read_text(encoding="utf-8").splitlines()]
        if [item.get("event") for item in events] != ["before-app-disposal", "after-app-disposal"]:
            raise RuntimeError(f"actual disposal marker pair missing for {phase}")
        if any(item.get("pid") != result.get("pid") for item in events):
            raise RuntimeError(f"lifecycle PID mismatch for {phase}")
        first = datetime.fromisoformat(events[0]["at"].replace("Z", "+00:00"))
        last = datetime.fromisoformat(events[1]["at"].replace("Z", "+00:00"))
        if last < first or (last - first).total_seconds() > 10:
            raise RuntimeError(f"disposal scope exceeded ten seconds for {phase}")


def run(args: argparse.Namespace) -> int:
    evidence = args.evidence
    readiness_path = args.readiness
    root_text = os.environ.get("XM_OWNED_ROOT")
    overall_text = os.environ.get("XM_OVERALL_DEADLINE")
    if not evidence.is_absolute() or not evidence.is_dir() or readiness_path is None or not readiness_path.is_absolute():
        raise RuntimeError("--run requires an existing absolute --evidence directory and absolute --readiness receipt path")
    if not root_text or not overall_text:
        raise RuntimeError("coordinator owned-root/deadline environment is required")
    root = Path(root_text)
    if not root.is_absolute() or not str(root).startswith("/tmp/opencode-local-external-"):
        raise RuntimeError("coordinator root is outside the accepted owned-root prefix")
    overall = float(overall_text)
    now = time.monotonic()
    if not (now < overall):
        raise RuntimeError("coordinator deadline is not in the future")
    if root.exists() and not root.is_dir():
        raise RuntimeError("owned root is not a directory")
    if not root.exists() or (root / CASE).exists():
        raise RuntimeError("coordinator root must exist and case path must not exist")
    if any((evidence / name).exists() for name in ("proof.json", "proof.failure.json", "namespace-route-raw.json", f"{CASE}.parent.json", f"{CASE}.watch.json", f"{CASE}.dispatch.json", f"{CASE}.stdout.txt", f"{CASE}.stderr.txt", f"{CASE}.evidence")):
        raise RuntimeError("runtime evidence filenames must be unused")
    if evidence.resolve() == readiness_path.parent.resolve():
        raise RuntimeError("runtime evidence and immutable readiness must use separate directories")
    expected = json.loads(readiness_path.read_text(encoding="utf-8"))
    hashes = helper_hashes()
    if expected.get("attempt") != args.attempt or expected.get("case") != CASE or expected.get("sourceHashes") != source_hashes() or expected.get("helperHashes") != hashes:
        raise RuntimeError("readiness does not match this attempt and owned/helper hashes")
    base = load_module("base", HELPERS["base"][0])
    external = load_module("external", HELPERS["external"][0])
    console_dir = REPO / "rust/e2e/tests/opencode-device-lifecycle"
    sys.path.insert(0, str(console_dir))
    console = load_module("console_launcher", HELPERS["console_launcher"][0])
    oracle = load_module("console_oracle", HELPERS["console_oracle"][0])
    del oracle
    proof_record: dict[str, object] | None = None
    try:
        proof_record = base.proof(evidence)
    except Exception as error:
        write_json(evidence / "proof.failure.json", {"stage": "namespace-proof", "name": type(error).__name__, "message": "Namespace proof failed"})
        raise
    write_json(evidence / "proof.json", proof_record)
    validate_proof(proof_record)
    work_deadline = min(time.monotonic() + 75, overall - 15)
    if work_deadline <= time.monotonic():
        raise RuntimeError("insufficient deadline remains for work")
    spawn_path = evidence / f"{CASE}.spawn.json"
    migration = threading.Event()
    readback = threading.Event()
    watchers: dict[str, dict[str, object]] = {}
    errors: list[Exception] = []

    def watch(name: str, lifecycle: Path, stop: threading.Event, failure: Path) -> None:
        try:
            watchers[name] = external.watch_lifecycle(spawn_path, CASE, lifecycle, work_deadline, stop, failure_path=failure)
        except Exception as error:
            errors.append(error)
    case_dir = root / CASE
    threads = [
        threading.Thread(target=watch, args=("migration", case_dir / "migration.lifecycle.jsonl", migration, evidence / "migration.watchdog-failure.json")),
        threading.Thread(target=watch, args=("readback", case_dir / "readback.lifecycle.jsonl", readback, evidence / "readback.watchdog-failure.json")),
    ]
    for thread in threads:
        thread.start()
    parent: dict[str, object] | None = None
    pending_exit: SystemExit | None = None
    try:
        parent = base.run_case(
            evidence, CASE, work_deadline, 1, owned_root=root,
            child_argv=[str(BUN), "--no-env-file", "run", str(HERE / "runner.ts"), CASE],
        )
        write_json(evidence / f"{CASE}.parent.json", parent)
    except SystemExit as error:
        pending_exit = error
    except Exception as error:
        errors.append(error)
    finally:
        migration.set()
        readback.set()
        for thread in threads:
            thread.join(max(0, min(5, overall - time.monotonic())))
        watch_record = {
            "schemaVersion": 1, "case": CASE,
            "watchers": {"migration": watchers.get("migration"), "readback": watchers.get("readback")},
            "completedAt": utc(),
        }
        try:
            write_json(evidence / f"{CASE}.watch.json", watch_record)
        except Exception as error:
            errors.append(error)
        if pending_exit is None:
            try:
                console.dispatch_parent_receipt(
                    evidence / f"{CASE}.parent.json", evidence / f"{CASE}.watch.json", evidence / f"{CASE}.dispatch.json",
                )
            except SystemExit as error:
                pending_exit = error
            except Exception as error:
                errors.append(error)
    if root.exists():
        try:
            cleanup_receipt = base.supervised_cleanup(root, deadline=overall)
            write_json(evidence / "standalone-cleanup.json", cleanup_receipt)
        except Exception as error:
            errors.append(error)
            try:
                write_json(evidence / "standalone-cleanup.failure.json", {"stage": "known-root-cleanup", "name": type(error).__name__, "message": "Independent cleanup failed"})
            except Exception:
                if pending_exit is None:
                    raise
    else:
        try:
            write_json(evidence / "standalone-cleanup.json", {"root": str(root), "allocated": False, "removed": False, "remover": None, "absenceObservedAt": utc()})
        except Exception as error:
            errors.append(error)
            if pending_exit is None:
                raise
    if pending_exit is not None:
        try:
            write_json(evidence / "launcher.errors.json", [{"name": type(error).__name__, "message": "Launcher operation failed"} for error in errors])
        except Exception:
            pass
        raise pending_exit
    if any(thread.is_alive() for thread in threads):
        raise RuntimeError("lifecycle watcher did not stop within deadline")
    if errors:
        write_json(evidence / "launcher.errors.json", [{"name": type(error).__name__, "message": str(error)} for error in errors])
        raise RuntimeError(str(errors[0]))
    external.validate_markers(watchers["migration"])
    external.validate_markers(watchers["readback"])
    for name in ("migration", "readback"):
        witness = watchers[name]
        if witness.get("error") is not None or witness.get("signalsSent") != [] or witness.get("startEpochMs") is None or witness.get("endEpochMs") is None or witness["endEpochMs"] - witness["startEpochMs"] > 10000:
            raise RuntimeError(f"lifecycle watcher failed for {name}")
    copied = evidence / f"{CASE}.evidence"
    result = validate_child(copied)
    parent = json.loads((evidence / f"{CASE}.parent.json").read_text(encoding="utf-8"))
    validate_parent(parent, result, root, evidence)
    write_json(evidence / "case.validation.json", {"case": CASE, "validatedAt": utc(), "result": "success"})
    print(json.dumps({"parent": str(evidence / f"{CASE}.parent.json"), "watch": str(evidence / f"{CASE}.watch.json"), "dispatch": str(evidence / f"{CASE}.dispatch.json"), "copiedResult": str(copied / "result.json"), "validation": str(evidence / "case.validation.json")}))
    return 0


def validate_parent(parent: dict[str, object], result: dict[str, object], root: Path, evidence: Path) -> None:
    expected = {
        "/schemaVersion": 1, "/case": CASE, "/childrenStarted": 1, "/receivedSignal": None,
        "/operationError": None, "/cleanupError": None, "/cleanupErrors": [], "/childResultPath": None,
        "/child/commandKind": "OWNED_PROCESS", "/child/exitCode": 0, "/child/exitSignal": None,
        "/child/reaped": True, "/rootCleanup/root": str(root), "/rootCleanup/allocated": True,
        "/rootCleanup/removed": True, "/rootCleanup/error": None,
        "/rootCleanup/remover/exitCode": 0, "/rootCleanup/remover/exitSignal": None,
        "/rootCleanup/remover/reaped": True,
    }
    for pointer, value in expected.items():
        current: object = parent
        for part in pointer.strip("/").split("/"):
            current = current.get(part) if isinstance(current, dict) else None
        if current != value:
            raise RuntimeError(f"parent receipt mismatch at {pointer}")
    if root.exists():
        raise RuntimeError("owned root remains after parent receipt")
    child = parent.get("child")
    if not isinstance(child, dict) or child.get("pid", 0) <= 0 or child.get("pgid") != child.get("pid"):
        raise RuntimeError("child identity mismatch")
    if child.get("signalsSent") != [] or not isinstance(parent.get("childrenStarted"), int) or parent.get("childrenStarted") != 1:
        raise RuntimeError("parent child count or signal receipt mismatch")
    cleanup_receipt = parent.get("rootCleanup")
    remover_receipt = cleanup_receipt.get("remover") if isinstance(cleanup_receipt, dict) else None
    if not isinstance(cleanup_receipt, dict) or not isinstance(remover_receipt, dict) or not isinstance(remover_receipt.get("pid"), int) or remover_receipt.get("pid", 0) <= 0:
        raise RuntimeError("root cleanup remover receipt missing")
    for stream in ("stdoutPath", "stderrPath"):
        path = child.get(stream)
        if path != str(evidence / f"{CASE}.{stream.removesuffix('Path')}.txt") or not Path(str(path)).is_file():
            raise RuntimeError(f"child stream absent or unexpected: {stream}")
    for pointer, value in {
        "/child/exitCode": 0, "/child/exitSignal": None, "/child/reaped": True,
        "/rootCleanup/allocated": True, "/rootCleanup/removed": True, "/rootCleanup/error": None,
        "/rootCleanup/remover/exitCode": 0, "/rootCleanup/remover/exitSignal": None,
        "/rootCleanup/remover/reaped": True,
        "/receivedSignal": None, "/operationError": None, "/cleanupError": None, "/cleanupErrors": [],
    }.items():
        current: object = parent
        for part in pointer.strip("/").split("/"):
            current = current.get(part) if isinstance(current, dict) else None
        if current != value:
            raise RuntimeError(f"parent receipt mismatch at {pointer}")
    for key in ("evidenceCopiedAt", "completedAt"):
        if not isinstance(parent.get(key), str):
            raise RuntimeError(f"parent timestamp absent: {key}")
    childpart = child
    cleanup = parent.get("rootCleanup")
    remover = cleanup.get("remover") if isinstance(cleanup, dict) else None
    result_at = result.get("completedAt")
    moments = [result_at, childpart.get("observedExitAt"), childpart.get("reapedAt"), parent.get("evidenceCopiedAt"), cleanup.get("startedAt") if isinstance(cleanup, dict) else None, cleanup.get("completedAt") if isinstance(cleanup, dict) else None, remover.get("reapedAt") if isinstance(remover, dict) else None, parent.get("completedAt")]
    parsed = [datetime.fromisoformat(str(value).replace("Z", "+00:00")) for value in moments]
    if parsed != sorted(parsed):
        raise RuntimeError("parent chronology invalid")


def validate_saved(args: argparse.Namespace) -> int:
    output = args.evidence
    saved = args.saved_evidence
    origin_readiness_path = args.origin_readiness
    current_readiness_path = args.readiness
    origin_outer_path = args.origin_outer
    origin_error_path = args.origin_error
    required_paths = (saved, origin_readiness_path, current_readiness_path, origin_outer_path, origin_error_path)
    if not output.is_absolute() or not all(path is not None and path.is_absolute() for path in required_paths):
        raise RuntimeError("saved validation requires absolute output and provenance paths")
    if saved is None or origin_readiness_path is None or current_readiness_path is None or origin_outer_path is None or origin_error_path is None:
        raise RuntimeError("saved validation provenance arguments are required")
    output.mkdir(parents=True, exist_ok=True)
    receipt_path = output / "receipt.json"
    if receipt_path.exists():
        raise RuntimeError("saved validation receipt already exists")
    errors: list[str] = []
    checks = {
        "inputBinding": False,
        "namespaceProof": False,
        "markersAndWatches": False,
        "parentAndCleanup": False,
        "migrationOracle": False,
        "fileEvidence": False,
        "originalDeadline": False,
    }
    evidence_refs: list[dict[str, str]] = []
    typed_hashes = {
        "runner.ts": "3dc55783e594010f7acb093efbe757d9367cd8a1532237efe859d578ca2ecd2e",
        "package.json": "92d204b552acd78ba74a5754a1f44ae164be06f7e1afdaad706169ff868fe102",
        "tsconfig.json": "20703242e7405f5a3e639c10b19b2062da9d54a110f9cede4ed3d0edb0489526",
    }
    runtime_case = saved / f"{CASE}.evidence"
    files = {
        "result": runtime_case / "result.json",
        "parent": saved / f"{CASE}.parent.json",
        "watch": saved / f"{CASE}.watch.json",
        "migrationLifecycle": runtime_case / "migration.lifecycle.jsonl",
        "readbackLifecycle": runtime_case / "readback.lifecycle.jsonl",
        "proof": saved / "proof.json",
        "rawProof": saved / "namespace-route-raw.json",
        "dispatch": saved / f"{CASE}.dispatch.json",
        "spawn": saved / f"{CASE}.spawn.json",
    }

    def perform(name: str, operation) -> None:
        try:
            operation()
            checks[name] = True
        except Exception as error:
            errors.append(f"{name}: {error}")

    def bind_inputs() -> None:
        if args.attempt <= 5:
            raise RuntimeError("saved validation attempt must be later than its runtime origin")
        evidence_root = Path("/home/btnt51/ai/opencode/specs/evidence/rust-m0r3-xai-browser-migration")
        expected_paths = {
            "saved": evidence_root / "attempt5-observations/runtime",
            "originReadiness": evidence_root / "attempt5-readiness/readiness-attempt5.json",
            "originOuter": evidence_root / "runtime-outer5.json",
            "originError": evidence_root / "runtime5-cli-error.public.json",
            "currentReadiness": evidence_root / f"attempt{args.attempt}-readiness/readiness-attempt{args.attempt}.json",
            "output": evidence_root / f"attempt{args.attempt}-saved-validation",
        }
        actual_paths = {"saved": saved, "originReadiness": origin_readiness_path, "originOuter": origin_outer_path, "originError": origin_error_path, "currentReadiness": current_readiness_path, "output": output}
        if any(actual_paths[name].resolve() != path.resolve() for name, path in expected_paths.items()):
            raise RuntimeError("attempt/runtime origin mismatch")
        origin_readiness = json.loads(origin_readiness_path.read_text(encoding="utf-8"))
        current_readiness = json.loads(current_readiness_path.read_text(encoding="utf-8"))
        outer = json.loads(origin_outer_path.read_text(encoding="utf-8"))
        if origin_readiness.get("attempt") != 5 or origin_readiness.get("case") != CASE:
            raise RuntimeError("attempt5 readiness identity mismatch")
        if current_readiness.get("attempt") != args.attempt or current_readiness.get("case") != CASE or current_readiness.get("sourceHashes") != source_hashes() or current_readiness.get("helperHashes") != helper_hashes():
            raise RuntimeError("current readiness does not bind current launcher and helpers")
        if any(origin_readiness.get("sourceHashes", {}).get(name) != value for name, value in typed_hashes.items()):
            raise RuntimeError("attempt5 typed input hashes do not match the accepted inputs")
        if any(current_readiness.get("sourceHashes", {}).get(name) != value for name, value in typed_hashes.items()):
            raise RuntimeError("current readiness typed input hashes changed")
        if origin_readiness.get("helperHashes") != current_readiness.get("helperHashes"):
            raise RuntimeError("accepted helper hashes changed between attempts")
        if outer.get("verdict") != "FAIL" or outer.get("exitCode") != 1:
            raise RuntimeError("attempt5 outer result is not the documented postvalidator failure")
        if not isinstance(outer.get("host_namespaces"), dict):
            raise RuntimeError("attempt5 host namespace identity receipt missing")
        if outer.get("attempt") != 5 or outer.get("targetChildrenStarted") != 1 or outer.get("new_Original_runs") != 1 or outer.get("timedOut") is not False or outer.get("outerReaped") is not True or outer.get("rootAbsent") is not True or outer.get("exitSignal") is not None:
            raise RuntimeError("attempt5 outer completion fields mismatch")
        public_error = json.loads(origin_error_path.read_text(encoding="utf-8"))
        if public_error.get("origin", {}).get("path") != "specs/evidence/rust-m0r3-xai-browser-migration/runtime5.stderr" or public_error.get("origin", {}).get("sha256") != "6334026a796efa3a9a78cdd451e85beb21ad175326f85503ee391ca3fd02c6c8" or public_error.get("record") != {"stage": "isolated-run", "error": "NameError", "message": "name 'case_dir' is not defined"}:
            raise RuntimeError("public attempt5 CLI error projection mismatch")
        if digest(REPO / public_error["origin"]["path"]) != public_error["origin"]["sha256"]:
            raise RuntimeError("attempt5 stderr provenance hash mismatch")

    def validate_namespace() -> None:
        proof = json.loads(files["proof"].read_text(encoding="utf-8"))
        raw = json.loads(files["rawProof"].read_text(encoding="utf-8"))
        shared = ("at", "pid", "pid1", "ns_user", "ns_mnt", "ns_pid", "ns_net")
        if any(proof.get(key) != raw.get(key) for key in shared) or proof.get("raw") != raw.get("raw"):
            raise RuntimeError("saved proof and raw namespace receipt differ")
        outer = json.loads(origin_outer_path.read_text(encoding="utf-8"))
        validate_proof(proof, outer["host_namespaces"])

    def validate_watches() -> None:
        watch = json.loads(files["watch"].read_text(encoding="utf-8"))
        if watch.get("schemaVersion") != 1 or watch.get("case") != CASE or not isinstance(watch.get("watchers"), dict):
            raise RuntimeError("saved watcher receipt identity mismatch")
        for name in ("migration", "readback"):
            witness = watch["watchers"].get(name)
            if not isinstance(witness, dict) or witness.get("error") is not None or witness.get("signalsSent") != [] or witness.get("startEpochMs") is None or witness.get("endEpochMs") is None or witness["endEpochMs"] < witness["startEpochMs"] or witness["endEpochMs"] - witness["startEpochMs"] > 10000:
                raise RuntimeError(f"saved {name} watcher is incomplete or failed")
        dispatch = json.loads(files["dispatch"].read_text(encoding="utf-8"))
        if not isinstance(dispatch, dict):
            raise RuntimeError("saved dispatch receipt is not an object")
        spawn = json.loads(files["spawn"].read_text(encoding="utf-8"))
        parent = json.loads(files["parent"].read_text(encoding="utf-8"))
        child = parent.get("child")
        if not isinstance(child, dict) or spawn.get("case") != CASE or spawn.get("pid") != child.get("pid") or spawn.get("pgid") != child.get("pgid"):
            raise RuntimeError("saved spawn does not identify the owned child")

    result: dict[str, object] = {}
    parent: dict[str, object] = {}

    def validate_migration() -> None:
        nonlocal result
        result = validate_child(runtime_case)

    def validate_parent_cleanup() -> None:
        nonlocal parent
        parent = json.loads(files["parent"].read_text(encoding="utf-8"))
        cleanup = parent.get("rootCleanup")
        if not isinstance(cleanup, dict) or not isinstance(cleanup.get("root"), str):
            raise RuntimeError("saved parent cleanup receipt missing")
        validate_parent(parent, result, Path(cleanup["root"]), saved)

    def validate_file_evidence() -> None:
        if not (runtime_case / "migration.db").is_file():
            raise RuntimeError("copied migration database file is absent")
        database = result.get("databaseFile")
        if not isinstance(database, dict) or database.get("before", {}).get("exists") is not False or database.get("afterMigration", {}).get("exists") is not True or database.get("afterReadback", {}).get("exists") is not True:
            raise RuntimeError("recorded database file witness is incomplete")

    def validate_deadlines() -> None:
        outer = json.loads(origin_outer_path.read_text(encoding="utf-8"))
        spawn = json.loads(files["spawn"].read_text(encoding="utf-8"))
        child = parent["child"]
        started = datetime.fromisoformat(spawn["at"].replace("Z", "+00:00"))
        exited = datetime.fromisoformat(child["observedExitAt"].replace("Z", "+00:00"))
        if (exited - started).total_seconds() < 0 or (exited - started).total_seconds() > 60:
            raise RuntimeError("historical native child runtime exceeded 60 seconds")
        outer_started = datetime.fromisoformat(outer["startedAt"].replace("Z", "+00:00"))
        outer_completed = datetime.fromisoformat(outer["completedAt"].replace("Z", "+00:00"))
        elapsed = outer.get("elapsed_seconds")
        if not isinstance(elapsed, (int, float)) or not 0 <= elapsed <= 90 or not 0 < outer.get("overallDeadline", 0) or (outer_completed - outer_started).total_seconds() < 0 or (outer_completed - outer_started).total_seconds() > 90:
            raise RuntimeError("historical outer deadline evidence is outside the 90-second bound")

    perform("inputBinding", bind_inputs)
    perform("namespaceProof", validate_namespace)
    perform("migrationOracle", validate_migration)
    perform("markersAndWatches", validate_watches)
    perform("parentAndCleanup", validate_parent_cleanup)
    perform("fileEvidence", validate_file_evidence)
    perform("originalDeadline", validate_deadlines)
    for role, path in files.items():
        try:
            evidence_refs.append({"role": role, "path": str(path), "sha256": digest(path)})
        except Exception as error:
            errors.append(f"evidence {role}: {error}")
    try:
        hashes = helper_hashes()
    except Exception as error:
        hashes = {}
        errors.append(f"helper hashes: {error}")

    def receipt_hash(path: Path, role: str) -> str:
        try:
            return digest(path)
        except Exception as error:
            errors.append(f"{role} hash: {error}")
            return ""

    origin_readiness_hash = receipt_hash(origin_readiness_path, "origin readiness")
    current_readiness_hash = receipt_hash(current_readiness_path, "current readiness")
    origin_outer_hash = receipt_hash(origin_outer_path, "origin outer")
    classification_hash = receipt_hash(origin_error_path, "origin CLI error projection")
    origin_stderr = REPO / "specs/evidence/rust-m0r3-xai-browser-migration/runtime5.stderr"
    try:
        evidence_refs.append({"role": "originStderr", "path": str(origin_stderr), "sha256": digest(origin_stderr)})
    except Exception as error:
        errors.append(f"origin stderr hash: {error}")
    receipt = {
        "kind": "xai-migration-saved-validation", "attempt": args.attempt,
        "verdict": "PASS" if all(checks.values()) and not errors else "FAIL",
        "runtimeOrigin": 5, "executedInCurrentAttempt": False, "newOriginalRuns": 0,
        "originOuter": {"path": str(origin_outer_path), "sha256": origin_outer_hash, "verdict": "FAIL", "exitCode": 1, "failureStage": "postvalidator", "failureName": "NameError"},
        "classificationRef": {"path": str(origin_error_path), "sha256": classification_hash},
        "originReadiness": {"path": str(origin_readiness_path), "sha256": origin_readiness_hash},
        "currentReadiness": {"path": str(current_readiness_path), "sha256": current_readiness_hash},
        "typedInputHashes": typed_hashes, "helperHashes": hashes, "evidence": evidence_refs,
        "checks": checks, "errors": errors, "completedAt": utc(),
    }
    write_json(receipt_path, receipt)
    print(json.dumps({"receipt": str(receipt_path), "verdict": receipt["verdict"]}))
    return 0 if receipt["verdict"] == "PASS" else 1


def main() -> int:
    global CURRENT_STAGE
    CURRENT_STAGE = "argument-parse"
    args = parse_args()
    CURRENT_STAGE = {"check": "host-check", "run": "isolated-run", "validate-saved": "saved-validation"}[args.mode]
    if args.mode == "check":
        return check(args)
    if args.mode == "run":
        return run(args)
    return validate_saved(args)


if __name__ == "__main__":
    try:
        code = main()
    except Exception as error:
        print(json.dumps({"stage": CURRENT_STAGE, "error": type(error).__name__, "message": str(error)}), file=sys.stderr)
        raise SystemExit(1)
    raise SystemExit(code)
