import base64
import hashlib
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import time
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


REPO = Path(__file__).resolve().parents[4]
INPUTS = REPO / "specs/evidence/rust-m0r1-source-schema-fixtures/public-phase-b"
OWNED = Path(__file__).resolve().parent
MASTERS = OWNED / "masters"
RUNS = OWNED / "runs"
PLAN = OWNED / "runtime-plan.json"
DEFAULT_CASE = "current:20260127222353_familiar_lady_ursula"
EXPECTED_MANIFEST_SHA256 = "ae41e010236a72a25de420e766aec3aafac215d805fff8122effddc815ce5db7"
EXPECTED_SUPPLEMENT_SHA256 = "e96eb0a36362de74747e86eeeeb8e403557c730e749bab29eb2e5f1757cf12c7"
TEST_COMMAND = "python3 -m unittest discover -s tests/source-schema-fixtures -p test_readback.py"


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def atomic_json(path, value):
    path = Path(path)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def master_name(schema_id):
    return schema_id.replace(":", "_").replace("/", "_") + ".db"


def load_public_inputs():
    manifest_path = INPUTS / "manifest.json"
    manifest_hash = digest(manifest_path)
    if manifest_hash != EXPECTED_MANIFEST_SHA256:
        raise AssertionError("public fixture manifest hash mismatch")
    manifest = json.loads(manifest_path.read_text())
    documents = {}
    for artifact in manifest["artifacts"]:
        payload = (INPUTS / artifact["name"]).read_bytes()
        if len(payload) != artifact["bytes"] or hashlib.sha256(payload).hexdigest() != artifact["sha256"]:
            raise AssertionError("public fixture artifact does not match manifest")
        documents[artifact["name"]] = json.loads(payload)
    supplement = (INPUTS / "runtime-supplement-v3.1.json").read_bytes()
    if hashlib.sha256(supplement).hexdigest() != EXPECTED_SUPPLEMENT_SHA256:
        raise AssertionError("public runtime supplement hash mismatch")
    documents["runtime-supplement-v3.1.json"] = json.loads(supplement)
    return manifest_hash, documents


def only_case(documents, schema_id):
    construct = next(case for case in documents["construct.json"]["cases"] if case["schema_id"] == schema_id)
    oracle = next(case for case in documents["readback-oracle.json"]["cases"] if case["schema_id"] == schema_id)
    if construct["fixture_id"] != "fixture-spec:" + schema_id:
        raise AssertionError("fixture ID does not match schema ID")
    if oracle["schema_id"] != construct["schema_id"]:
        raise AssertionError("fixture and oracle IDs differ")
    return construct, oracle


def environment_for(root, binding):
    env = {key: os.environ[key] for key in binding["environment"]["inherit_only"] if key in os.environ}
    env.update(binding["environment"]["fixed"])
    env["OPENCODE_TEST_HOME"] = str(root / "home")
    env["OPENCODE_CONFIG_DIR"] = str(root / "config")
    env["XDG_CONFIG_HOME"] = str(root / "xdg-config")
    env["XDG_DATA_HOME"] = str(root / "xdg-data")
    env["XDG_STATE_HOME"] = str(root / "xdg-state")
    env["XDG_CACHE_HOME"] = str(root / "xdg-cache")
    env["TMPDIR"] = str(root / "tmp")
    env["OPENCODE_MODELS_PATH"] = str(Path(env["XDG_CACHE_HOME"]) / "opencode/models.json")
    for key in binding["environment"]["unset"]:
        env.pop(key, None)
    for key in binding["environment"]["owned_directories"]:
        Path(env[key]).mkdir(parents=True, exist_ok=True)
    for relative, content in binding["environment"]["owned_files"].items():
        target = Path(relative)
        for key in binding["environment"]["owned_directories"]:
            target = Path(str(target).replace(key, env[key]))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    return env


def available_loopback_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def insert_record(connection, table, record):
    columns = list(record)
    quoted_table = '"' + table.replace('"', '""') + '"'
    quoted_columns = ", ".join('"' + column.replace('"', '""') + '"' for column in columns)
    placeholders = ", ".join("?" for _ in columns)
    connection.execute(
        f"INSERT INTO {quoted_table} ({quoted_columns}) VALUES ({placeholders})",
        [record[column] for column in columns],
    )


def initialize_next_destination(path, construct, binding):
    destination = next(case for case in construct["cases"] if case["schema_id"] == binding["next_destination_schema"])
    connection = sqlite3.connect(path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        for table in destination["tables"]:
            connection.execute(table["create_sql"])
        connection.execute(construct["modern_journal_ddl"])
        for table in destination["tables"]:
            for index in table.get("indexes_sql", []):
                connection.execute(index["sql"])
        journal = destination["journal"]
        for migration_id in journal["completed_ids"]:
            insert_record(
                connection,
                "migration",
                {"id": migration_id, "time_completed": journal["time_completed"]},
            )
        insert_record(connection, binding["legacy_progress"]["table"], binding["legacy_progress"]["record"])
        connection.commit()
    finally:
        connection.close()


def run_rejection(binding, operation, oracle, env, cwd, evidence):
    env.update(operation["env"])
    command = invocation(binding, operation["args"])
    started = time.monotonic()
    result = {
        "argv": command,
        "exit": None,
        "stdout": "",
        "stderr": "",
        "elapsed_seconds": None,
        "terminal": "running",
        "process_pid": None,
        "reaped": False,
    }
    evidence["foreground_rejection"] = result
    atomic_json(evidence["path"], evidence)
    process = subprocess.Popen(command, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    result["process_pid"] = process.pid
    atomic_json(evidence["path"], evidence)
    try:
        stdout, stderr = process.communicate(timeout=30)
    except subprocess.TimeoutExpired as error:
        result["stdout"] = error.stdout.decode(errors="replace") if isinstance(error.stdout, bytes) else error.stdout or ""
        result["stderr"] = error.stderr.decode(errors="replace") if isinstance(error.stderr, bytes) else error.stderr or ""
        result["terminal"] = "timeout"
        result["elapsed_seconds"] = time.monotonic() - started
        atomic_json(evidence["path"], evidence)
        if process.poll() is None:
            process.terminate()
        try:
            stdout, stderr = process.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            if process.poll() is None:
                process.kill()
            stdout, stderr = process.communicate(timeout=10)
        result["stdout"] = stdout
        result["stderr"] = stderr
        result["exit"] = process.returncode
        result["reaped"] = process.poll() is not None
        atomic_json(evidence["path"], evidence)
        raise AssertionError("declared rejection foreground process exceeded its deadline")
    result["stdout"] = stdout
    result["stderr"] = stderr
    result["exit"] = process.returncode
    result["elapsed_seconds"] = time.monotonic() - started
    result["reaped"] = process.poll() is not None
    result["terminal"] = "completed"
    result["no_healthy_service"] = process.returncode != 0 and result["reaped"]
    result["no_success_export"] = True
    atomic_json(evidence["path"], evidence)
    rejection = oracle["expected_rejection"]
    if not rejection["no_healthy_service"] or process.returncode == 0 or not result["reaped"]:
        raise AssertionError("declared rejection did not exit without a healthy foreground service")
    diagnostic_lines = [line for line in stderr.splitlines() + stdout.splitlines() if line.startswith("SQLiteError:")]
    actual_diagnostic = diagnostic_lines[0] if diagnostic_lines else None
    result["logical_error_label"] = rejection["logical_error"]
    result["matched_diagnostic"] = actual_diagnostic
    if actual_diagnostic != "SQLiteError: duplicate column name: created":
        raise AssertionError("declared rejection lacks the causal SQLite diagnostic")
    atomic_json(evidence["path"], evidence)


def invocation(binding, extra=()):
    return [*binding["argv"], *extra]


def run_cli(binding, env, cwd, args, timeout, evidence, label, command=None):
    command = command or invocation(binding, args)
    started = time.monotonic()
    item = {
        "label": label,
        "argv": command,
        "exit": None,
        "stdout": "",
        "stderr": "",
        "elapsed_seconds": None,
        "terminal": "running",
    }
    evidence["cli"].append(item)
    atomic_json(evidence["path"], evidence)
    try:
        completed = subprocess.run(
            command,
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        item["stdout"] = error.stdout.decode(errors="replace") if isinstance(error.stdout, bytes) else error.stdout or ""
        item["stderr"] = error.stderr.decode(errors="replace") if isinstance(error.stderr, bytes) else error.stderr or ""
        item["elapsed_seconds"] = time.monotonic() - started
        item["terminal"] = "timeout"
        atomic_json(evidence["path"], evidence)
        raise
    except Exception as error:
        item["elapsed_seconds"] = time.monotonic() - started
        item["terminal"] = "invocation-error"
        item["error"] = {"type": type(error).__name__, "message": str(error)}
        atomic_json(evidence["path"], evidence)
        raise
    item.update(
        {
            "exit": completed.returncode,
            "stdout": completed.stdout,
            "stderr": completed.stderr,
            "elapsed_seconds": time.monotonic() - started,
            "terminal": "completed",
        }
    )
    atomic_json(evidence["path"], evidence)
    return completed


def request(url, username, password, timeout):
    token = base64.b64encode(f"{username}:{password}".encode()).decode()
    req = urllib.request.Request(url, headers={"Authorization": "Basic " + token})
    started = time.monotonic()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=timeout) as response:
            return response.status, response.read(), time.monotonic() - started
    except urllib.error.HTTPError as error:
        return error.code, error.read(), time.monotonic() - started
    except (TimeoutError, urllib.error.URLError, OSError) as error:
        return None, json.dumps({"request_error": {"type": type(error).__name__, "message": str(error)}}).encode(), time.monotonic() - started


def bounded_json_get(base_url, path, username, password, timeout):
    status, payload, elapsed = request(base_url + path, username, password, timeout)
    try:
        body = json.loads(payload)
    except (ValueError, UnicodeDecodeError):
        body = None
    return {"url": base_url + path, "status": status, "body": body, "elapsed_seconds": elapsed}


def wait_for_ready_info(base_url, supplement, username, password, evidence, deadline):
    started = time.monotonic()
    end = started + deadline
    observations = []
    while True:
        remaining = end - time.monotonic()
        if remaining <= 0:
            raise AssertionError("public readiness deadline elapsed")
        observation = bounded_json_get(base_url, supplement["readiness"]["path"], username, password, min(10, remaining))
        observations.append(observation)
        evidence["http"]["readiness"] = observations
        atomic_json(evidence["path"], evidence)
        body = observation["body"]
        shape = supplement["readiness"]["body_shape"]
        valid = (
            isinstance(body, dict)
            and isinstance(body.get("version"), str)
            and isinstance(body.get("pid"), int)
            and not isinstance(body.get("pid"), bool)
            and body["pid"] > 0
            and isinstance(body.get("urls"), list)
            and len(body["urls"]) > 0
            and all(isinstance(url, str) for url in body["urls"])
            and base_url in body["urls"]
            and isinstance(body.get("paths"), dict)
            and isinstance(body["paths"].get("tmp"), str)
        )
        if observation["status"] == supplement["readiness"]["ready"] and valid:
            evidence["readiness_pid"] = body["pid"]
            atomic_json(evidence["path"], evidence)
            return observation
        if observation["status"] == supplement["readiness"]["retryable"] and valid:
            pass
        else:
            raise AssertionError("public readiness status or body did not match the supplement")
        if time.monotonic() >= end:
            raise AssertionError("public readiness deadline elapsed")
        time.sleep(0.25)


def wait_for_migration(base_url, supplement, username, password, evidence, deadline):
    started = time.monotonic()
    end = started + deadline
    observations = []
    spec = supplement["migration"]
    while True:
        remaining = end - time.monotonic()
        if remaining <= 0:
            raise AssertionError("public migration deadline elapsed")
        observation = bounded_json_get(base_url, spec["endpoint"], username, password, min(10, remaining))
        observations.append(observation)
        evidence["http"]["migration"] = observations
        atomic_json(evidence["path"], evidence)
        body = observation["body"]
        if observation["status"] != spec["http_status"] or not isinstance(body, dict):
            raise AssertionError("public migration response did not match the declared status and shape")
        state = body.get(spec["status_field"])
        if state == spec["ready"]:
            return observation
        if state == spec["failure"]:
            if not isinstance(body.get("error"), str):
                raise AssertionError("public migration error response lacks its declared error string")
            raise AssertionError("public migration status reported failure")
        if state not in spec["retry"]:
            raise AssertionError("public migration state is outside the declared values")
        if state == "running":
            progress = body.get("progress")
            if not isinstance(progress, dict) or not isinstance(progress.get("label"), str):
                raise AssertionError("public migration progress lacks its declared label")
            for key in ("numerator", "denominator"):
                if key in progress and (not isinstance(progress[key], int) or isinstance(progress[key], bool) or progress[key] < 0):
                    raise AssertionError("public migration progress contains an invalid declared number")
        if time.monotonic() >= end:
            raise AssertionError("public migration deadline elapsed")
        time.sleep(0.25)


def projected_messages(messages):
    return [{key: message[key] for key in ("id", "type", "text", "time") if key in message} for message in messages]


def compare_oracle(actual, expected, projection):
    for key, expected_value in expected["info"].items():
        if actual["info"].get(key) != expected_value:
            raise AssertionError("exported session info differs from public oracle")
    if projected_messages(actual["messages"]) != [
        {key: message[key] for key in projection if key in message} for message in expected["messages"]
    ]:
        raise AssertionError("exported messages differ from public oracle")


def process_exists(pid):
    if pid is None:
        return True
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def listener_exists(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.25)
        return sock.connect_ex((host, port)) == 0


def stop_and_verify(binding, env, cwd, evidence, pid, host, port):
    started = time.monotonic()
    result = run_cli(binding, env, cwd, ["service", "stop"], 10, evidence, "service-stop")
    cleanup = {
        "stop_exit": result.returncode,
        "started_monotonic": started,
        "pid_observation": "unobserved" if pid is None else {"pid": pid},
        "checks": [],
    }
    deadline = time.monotonic() + 10
    while True:
        present = {"listener_exists": listener_exists(host, port)}
        if pid is not None:
            present["pid_exists"] = process_exists(pid)
        cleanup["checks"].append(present)
        evidence["cleanup"] = cleanup
        atomic_json(evidence["path"], evidence)
        if result.returncode == 0 and not present["listener_exists"] and (pid is None or not present["pid_exists"]):
            cleanup["terminal"] = "verified-stopped"
            cleanup["elapsed_seconds"] = time.monotonic() - started
            evidence["cleanup"] = cleanup
            atomic_json(evidence["path"], evidence)
            return
        if time.monotonic() >= deadline:
            cleanup["terminal"] = "not-verified-stopped"
            cleanup["elapsed_seconds"] = time.monotonic() - started
            evidence["cleanup"] = cleanup
            atomic_json(evidence["path"], evidence)
            raise AssertionError("owned service cleanup was not verified")
        time.sleep(0.25)


class PublicReadbackTests(unittest.TestCase):
    def test_selected_public_source_fixture(self):
        plan = json.loads(PLAN.read_text())
        manifest_hash, documents = load_public_inputs()
        completed = set(plan["completed"])
        if plan["run_remaining"]:
            case_ids = [case["schema_id"] for case in documents["readback-oracle.json"]["cases"] if case["schema_id"] not in completed]
        else:
            case_ids = [schema_id for schema_id in plan["pending"] if schema_id not in completed]
        if not case_ids:
            self.fail("public runtime plan has no uncompleted cases")
        for index, schema_id in enumerate(case_ids, 1):
            self._run_case(schema_id, manifest_hash, documents)
            completed.add(schema_id)
            plan["completed"] = sorted(completed)
            if not plan["run_remaining"] and not [item for item in plan["pending"] if item not in completed]:
                plan["run_remaining"] = plan["run_remaining_after_pending"]
            if plan["run_remaining"] and len(completed) == len(documents["readback-oracle.json"]["cases"]):
                plan["run_remaining"] = False
            atomic_json(PLAN, plan)
            print(f"SF_CASE_PASS {index}/{len(case_ids)} {schema_id}", flush=True)

    def _run_case(self, schema_id, manifest_hash, documents):
        construct, oracle = only_case(documents, schema_id)
        if oracle["expected_rejection"] is None and construct["expected_route"] != "public-export":
            self.fail("success fixture does not declare the public-export route")
        if oracle["expected_rejection"] is not None and (
            construct["expected_route"] != "conditional-rejection" or oracle["expected_sessions"]
        ):
            self.fail("rejection fixture does not declare the expected rejection route")
        frozen = json.loads((OWNED / "structural-results.json").read_text())
        master_record = next(item for item in frozen["cases"] if item["schema_id"] == schema_id)
        master = MASTERS / master_name(schema_id)
        self.assertEqual(master_record["sha256"], digest(master))

        RUNS.mkdir(parents=True, exist_ok=True)
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        run_root = RUNS / ("readback-" + run_id)
        work = run_root / "work"
        run_root.mkdir(parents=True)
        evidence = {
            "test_command": TEST_COMMAND,
            "case_id": schema_id,
            "fixture_id": construct["fixture_id"],
            "manifest_sha256": manifest_hash,
            "supplement_sha256": EXPECTED_SUPPLEMENT_SHA256,
            "master_sha256_before": master_record["sha256"],
            "started_utc": datetime.now(timezone.utc).isoformat(),
            "started_monotonic": time.monotonic(),
            "cli": [],
            "http": {},
            "cleanup": {"terminal": "not-started"},
            "terminal": "running",
            "path": str(run_root / "result.json"),
        }
        atomic_json(evidence["path"], evidence)

        binding = documents["runtime-binding.json"]
        operations = documents["operations.json"]
        owned = False
        pid = None
        port = None
        host = "127.0.0.1"
        cwd = work / "cwd"
        env = None
        target = None
        try:
            env = environment_for(work, binding)
            cwd.mkdir(parents=True)
            for item in binding["workcopy_files"]:
                source = Path(item["path"])
                if digest(source) != item["sha256"]:
                    raise AssertionError("declared public workcopy input hash mismatch")
                destination = cwd / item["name"]
                shutil.copyfile(source, destination)
                if digest(destination) != item["sha256"]:
                    raise AssertionError("owned workcopy input hash mismatch")
                evidence.setdefault("workcopy_inputs", []).append(
                    {"name": item["name"], "sha256": item["sha256"]}
                )
            projection = Path(binding["dependency_projection"])
            (cwd / "node_modules").symlink_to(projection, target_is_directory=True)
            data_dir = Path(env["XDG_DATA_HOME"]) / "opencode"
            data_dir.mkdir(parents=True, exist_ok=True)
            target = data_dir / "opencode-local.db"
            if construct["lineage"] == "next":
                source_target = data_dir / "opencode-next.db"
                shutil.copyfile(master, source_target)
                initialize_next_destination(target, documents["construct.json"], binding)
                evidence["next_source_workcopy"] = {"name": source_target.name, "sha256": digest(source_target)}
                evidence["next_destination"] = {"name": target.name, "sha256_before": digest(target)}
                evidence["workcopy_sha256_before"] = digest(source_target)
            else:
                shutil.copyfile(master, target)
                evidence["workcopy_sha256_before"] = digest(target)
            port = available_loopback_port()
            base_url = f"http://{host}:{port}"
            evidence["owned_port"] = port
            atomic_json(evidence["path"], evidence)

            preflight = run_cli(
                binding,
                env,
                cwd,
                (),
                30,
                evidence,
                "preflight",
                command=binding["preflight_argv"],
            )
            evidence["preflight"] = {
                "argv": binding["preflight_argv"],
                "exit": preflight.returncode,
                "stdout": preflight.stdout,
                "stderr": preflight.stderr,
            }
            atomic_json(evidence["path"], evidence)
            if preflight.returncode != binding["preflight"]["exit"] or preflight.stdout != binding["preflight"]["stdout"] or preflight.stderr != binding["preflight"]["stderr"]:
                raise AssertionError("public preflight did not match the supplied stopped-service result")

            version = binding["version"]
            version_result = run_cli(binding, env, cwd, version["args"], 30, evidence, "version")
            if version_result.returncode != version["exit"] or version_result.stdout != version["stdout"] or version_result.stderr != version["stderr"]:
                raise AssertionError("public version command differed from the supplied result")

            if oracle["expected_rejection"] is not None:
                run_rejection(binding, operations["rejection"], oracle, env, cwd, evidence)
                evidence["terminal"] = "passed"
            else:
                for args in binding["service_args"][:3]:
                    actual = [str(port) if value == "OWNED_NONZERO_PORT" else value for value in args]
                    result = run_cli(binding, env, cwd, actual, 30, evidence, "service-configuration")
                    if result.returncode != 0:
                        raise AssertionError("public service configuration command failed")

                owned = True
                evidence["service_owned_before_start"] = True
                evidence["owned_host"] = host
                evidence["owned_port"] = port
                atomic_json(evidence["path"], evidence)
                started = run_cli(binding, env, cwd, binding["service_args"][3], 30, evidence, "service-start")
                if started.returncode != 0:
                    raise AssertionError("public service start command failed")

                status = run_cli(binding, env, cwd, binding["service_args"][4], 30, evidence, "service-status")
                if status.returncode != 0:
                    raise AssertionError("public service status command failed")
                supplement = documents["runtime-supplement-v3.1.json"]
                if status.stdout != supplement["service_status_stdout"].format(owned_url=base_url):
                    raise AssertionError("public service status differs from the declared owned URL output")
                evidence["public_status_url"] = base_url
                atomic_json(evidence["path"], evidence)

                wait_for_ready_info(
                    base_url,
                    supplement,
                    "opencode",
                    "mcp-list-test-password",
                    evidence,
                    operations["deadlines_seconds"]["health"],
                )
                pid = evidence["readiness_pid"]
                wait_for_migration(
                    base_url,
                    supplement,
                    "opencode",
                    "mcp-list-test-password",
                    evidence,
                    operations["deadlines_seconds"]["migration"],
                )

                expected_sessions = oracle["expected_sessions"]
                query = f"/api/session?project={oracle['project_id']}&parentID=null&order=desc&limit=20"
                listing = bounded_json_get(base_url, query, "opencode", "mcp-list-test-password", 10)
                evidence["http"]["list"] = listing
                atomic_json(evidence["path"], evidence)
                if listing["status"] != 200:
                    raise AssertionError("public session list returned an unexpected status")
                listed_ids = [item["id"] for item in listing["body"]["data"]]
                expected_ids = [item["info"]["id"] for item in expected_sessions]
                if sorted(listed_ids) != sorted(expected_ids):
                    raise AssertionError("public session membership differs from the oracle")

                for expected in expected_sessions:
                    session_id = expected["info"]["id"]
                    export_path = "/api/experimental/session/" + session_id + "/export"
                    http_export = bounded_json_get(base_url, export_path, "opencode", "mcp-list-test-password", 10)
                    evidence["http"]["export:" + session_id] = http_export
                    atomic_json(evidence["path"], evidence)
                    if http_export["status"] != operations["success"]["export_http"]["status"]:
                        raise AssertionError("public HTTP export returned an unexpected status")
                    http_data = http_export["body"]["data"]
                    compare_oracle(http_data, expected, documents["readback-oracle.json"]["message_projection"])

                    cli_export = run_cli(binding, env, cwd, [*binding["export_args"][:-1], session_id], 30, evidence, "session-export:" + session_id)
                    if cli_export.returncode != operations["success"]["export_cli"]["exit"] or cli_export.stderr != operations["success"]["export_cli"]["stderr"]:
                        raise AssertionError("public CLI export returned an unexpected exit or stderr")
                    cli_data = json.loads(cli_export.stdout)
                    compare_oracle(cli_data, expected, documents["readback-oracle.json"]["message_projection"])
                    if http_data != cli_data:
                        raise AssertionError("complete public HTTP and CLI exports differ")

                absence = documents["readback-oracle.json"]["absence"]
                absent_http = bounded_json_get(
                    base_url,
                    supplement["absent_http"]["path"].format(id=absence["session_id"]),
                    "opencode",
                    "mcp-list-test-password",
                    10,
                )
                evidence["http"]["absent_export"] = absent_http
                atomic_json(evidence["path"], evidence)
                if absent_http["status"] != supplement["absent_http"]["status"]:
                    raise AssertionError("absent-session HTTP get returned an unexpected status")
                absent_cli = run_cli(binding, env, cwd, [*binding["export_args"][:-1], absence["session_id"]], 30, evidence, "absent-session-export")
                if absent_cli.returncode != absence["exit"] or absent_cli.stdout != absence["stdout"] or absent_cli.stderr != absence["stderr"]:
                    raise AssertionError("absent-session CLI export differs from the public oracle")
                final_listing = bounded_json_get(base_url, query, "opencode", "mcp-list-test-password", 10)
                evidence["http"]["list_after_absent_export"] = final_listing
                atomic_json(evidence["path"], evidence)
                if final_listing["status"] != 200 or sorted(item["id"] for item in final_listing["body"]["data"]) != sorted(expected_ids):
                    raise AssertionError("absent-session export changed public session membership")
                evidence["terminal"] = "passed"
        except Exception as error:
            evidence["terminal"] = "failed"
            evidence["failure"] = {"type": type(error).__name__, "message": str(error)}
            raise
        finally:
            if owned and env is not None and port is not None:
                try:
                    stop_and_verify(binding, env, cwd, evidence, pid, host, port)
                except Exception as error:
                    evidence["cleanup_error"] = {"type": type(error).__name__, "message": str(error)}
                    evidence["cleanup"]["terminal"] = "failed"
                    atomic_json(evidence["path"], evidence)
                    evidence["terminal"] = "failed-cleanup"
                else:
                    shutil.rmtree(work)
            elif work.exists():
                shutil.rmtree(work)
            if evidence["terminal"] == "running":
                evidence["terminal"] = "failed"
            evidence["master_sha256_after"] = digest(master)
            evidence["finished_utc"] = datetime.now(timezone.utc).isoformat()
            evidence["elapsed_seconds"] = time.monotonic() - evidence["started_monotonic"]
            if evidence["master_sha256_after"] != evidence["master_sha256_before"]:
                evidence["terminal"] = "failed-master-hash-change"
            atomic_json(evidence["path"], evidence)

        self.assertEqual("passed", evidence["terminal"])


if __name__ == "__main__":
    unittest.main()
