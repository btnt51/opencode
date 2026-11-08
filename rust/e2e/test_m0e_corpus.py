import json
import math
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse


ROOT = Path(__file__).resolve().parents[2]
RUST_DIR = ROOT / "rust"
BUN = Path(os.environ["OPENCODE_BUN"])
CLI = RUST_DIR / "tools" / "run-session-corpus.ts"
BENCHMARK = RUST_DIR / "tools" / "benchmark-baseline.ts"
FIXTURE = RUST_DIR / "e2e" / "fixtures" / "m0e" / "corpus.json"
COMMIT = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"


def required_path(name):
    value = os.environ.get(name)
    if not value:
        raise AssertionError(f"required public test input {name} is unavailable")
    path = Path(value)
    if not path.is_absolute() or not path.exists():
        raise AssertionError(f"required public test input {name} is unavailable")
    return path


def invoke(args, timeout=900):
    return subprocess.run(
        [str(BUN), "--no-env-file", str(CLI), *map(str, args)],
        cwd=ROOT,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


class M0ECorpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for path in (CLI, BENCHMARK, FIXTURE):
            if not path.is_file():
                raise AssertionError("required public test input path is unavailable")
        cls.bun = required_path("OPENCODE_BUN")
        cls.rust = required_path("OPENCODE_RUST_BIN")
        cls.host = required_path("OPENCODE_BRIDGE_HOST")
        cls.baseline = required_path("OPENCODE_BASELINE_ROOT")
        cls.dirty = required_path("OPENCODE_M0E_DIRTY_ROOT")
        cls.extra = required_path("OPENCODE_M0E_EXTRA_ROOT")
        cls.escape = required_path("OPENCODE_M0E_ESCAPE_ROOT")
        cls.operation_rust = required_path("OPENCODE_M0E_OPERATIONAL_RUST_BIN")
        cls.cleanup_rust = required_path("OPENCODE_M0E_CLEANUP_RUST_BIN")
        cls.fixture_manifest_path = required_path("OPENCODE_M0E_FAILURE_MANIFEST")
        cls.fixture_manifest = json.loads(cls.fixture_manifest_path.read_text())
        cls.validate_fixture_manifest()
        cls.spec = json.loads(FIXTURE.read_text())
        cls.tmp = tempfile.TemporaryDirectory(prefix="m0e-public-")
        cls.tmpdir = Path(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "tmp"):
            cls.tmp.cleanup()

    def common(self, target, baseline=None):
        return ["--target", target, "--baseline-root", baseline or self.baseline,
                "--bun", self.bun]

    def with_rust(self, args, rust_bin=None):
        return [*args, "--rust-bin", rust_bin or self.rust, "--host", self.host]

    @classmethod
    def validate_fixture_manifest(cls):
        manifest = cls.fixture_manifest
        if manifest["schema_version"] != 1:
            raise AssertionError("fixture manifest schema version is invalid")
        if Path(manifest["real_rust"]["path"]) != cls.rust.resolve():
            raise AssertionError("fixture manifest real Rust path does not match the supplied binary")
        if len(manifest["real_rust"]["sha256"]) != 64 or any(
                char not in "0123456789abcdef" for char in manifest["real_rust"]["sha256"]):
            raise AssertionError("fixture manifest real Rust hash is invalid")
        for name, executable in (("operational", cls.operation_rust),
                                 ("cleanup", cls.cleanup_rust)):
            item = manifest["fixtures"][name]
            if Path(item["path"]) != executable.resolve():
                raise AssertionError(f"fixture manifest path does not match {name} wrapper")
            if len(item["sha256"]) != 64 or any(
                    char not in "0123456789abcdef" for char in item["sha256"]):
                raise AssertionError(f"fixture manifest hash is invalid for {name} wrapper")
            for key in ("reset_marker", "pid_ledger"):
                path = Path(item[key])
                if not path.is_absolute() or str(path) != str(path.resolve()):
                    raise AssertionError(f"fixture manifest {name} {key} is not canonical absolute")

    def fixture_paths(self, name):
        entry = self.fixture_manifest["fixtures"][name]
        return Path(entry["reset_marker"]), Path(entry["pid_ledger"])

    def fixture_identity(self, name):
        entry = self.fixture_manifest["fixtures"][name]
        return Path(entry["path"]), entry["sha256"]

    def fixture_process_matches(self, pid, name, role):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        try:
            executable = Path(os.readlink(f"/proc/{pid}/exe")).resolve()
            arguments = Path(f"/proc/{pid}/cmdline").read_bytes().decode(
                "utf-8", errors="replace").split("\0")
        except FileNotFoundError:
            return False
        except PermissionError:
            return True
        expected = (Path(self.fixture_manifest["real_rust"]["path"]) if role == "child"
                    else Path(self.fixture_manifest["fixtures"][name]["path"])).resolve()
        return executable == expected or str(expected) in arguments

    def live_fixture_identities(self, name):
        identities = {(row["token"], row["role"], row["pid"])
                      for row in self.fixture_ledger(name)}
        return [(token, role, pid) for token, role, pid in identities
                if self.fixture_process_matches(pid, name, role)]

    def fixture_ledger(self, name):
        _, ledger_path = self.fixture_paths(name)
        if not ledger_path.exists():
            return []
        return [json.loads(line) for line in ledger_path.read_text().splitlines() if line]

    def reset_fixture(self, name):
        marker, ledger_path = self.fixture_paths(name)
        self.assertFalse(self.live_fixture_identities(name),
                         "public failure fixture process is still live")
        marker.unlink(missing_ok=True)
        ledger_path.write_text("")

    def verify_fixture_ledger(self, name):
        rows = self.fixture_ledger(name)
        self.assertTrue(rows)
        for row in rows:
            self.assertTrue(row["token"])
            self.assertIn(row["role"], ("wrapper", "child"))
            self.assertIsInstance(row["pid"], int)
            self.assertIn(row["phase"], ("start", "exit"))
            self.assertTrue(row["exit_code"] is None or isinstance(row["exit_code"], int))
        self.assertFalse(self.live_fixture_identities(name),
                         "public failure fixture process remains live")
        wrapper_tokens = {row["token"] for row in rows if row["role"] == "wrapper"}
        child_tokens = {row["token"] for row in rows if row["role"] == "child"}
        self.assertTrue(wrapper_tokens)
        self.assertTrue(child_tokens)
        self.assertTrue(child_tokens.issubset(wrapper_tokens))
        self.assertEqual(len(wrapper_tokens), len([row for row in rows
                                                   if row["role"] == "wrapper"
                                                   and row["phase"] == "start"]))
        for token in wrapper_tokens:
            for role in ("wrapper", "child"):
                phases = [row["phase"] for row in rows
                          if row["token"] == token and row["role"] == role]
                if phases == ["start", "exit"]:
                    continue
                if name == "operational" and phases == ["start"]:
                    continue
                self.fail(f"public failure fixture {name} ledger phases are inconsistent")
        if name == "cleanup":
            self.assertTrue(any(row["role"] == "wrapper" and row["phase"] == "exit"
                                and isinstance(row["exit_code"], int) and row["exit_code"] != 0
                                for row in rows))
        self.assertTrue(Path(self.fixture_manifest["fixtures"][name]["reset_marker"]).exists())

    def assert_no_report(self, result, code, category=None):
        self.assertEqual(result.returncode, code)
        self.assertEqual(result.stdout, b"")
        if category:
            self.assertEqual(result.stderr.count(category.encode()), 1)
            self.assertTrue(result.stderr.startswith(("error: " + category + ": ").encode()))
            self.assertEqual(result.stderr.count(b"\n"), 1)
        else:
            self.assertTrue(result.stderr)

    def validate_report(self, result, target, expected_cases, allow_stderr=False, rust_artifact=None):
        self.assertIn(result.returncode, (0, 1, 3))
        if allow_stderr:
            for line in result.stderr.splitlines():
                self.assertTrue(line.startswith(b"error: "))
        else:
            self.assertFalse(result.stderr)
        self.assertTrue(result.stdout.endswith(b"\n"))
        self.assertEqual(result.stdout.count(b"\n"), 1)
        report = json.loads(result.stdout)
        self.assertEqual((report["schema_version"], report["task"], report["target"]),
                         (1, "M0E", target))
        self.assertEqual(report["baseline_commit"], COMMIT)
        provenance = report["provenance"]
        self.assertEqual(provenance["source_identity"], "verified_pinned_workspace")
        self.assertTrue(provenance["baseline_root_explicit"])
        self.assertEqual(Path(provenance["baseline_root"]), self.baseline.resolve())
        self.assertRegex(provenance["baseline_tree_sha"], r"^[0-9a-f]{40}$")
        for artifact in (provenance["bun"],):
            self.assertTrue(Path(artifact["path"]).is_absolute())
            self.assertEqual(Path(artifact["path"]), self.bun.resolve())
            self.assertTrue(artifact["version"])
            self.assertRegex(artifact["sha256"], r"^[0-9a-f]{64}$")
        for artifact in (provenance["rust"], provenance["host"]):
            if target == "baseline":
                self.assertIsNone(artifact)
            else:
                self.assertTrue(Path(artifact["path"]).is_absolute())
                self.assertRegex(artifact["sha256"], r"^[0-9a-f]{64}$")
        if target != "baseline":
            expected_rust = rust_artifact or (self.rust, None)
            self.assertEqual(Path(provenance["rust"]["path"]), Path(expected_rust[0]).resolve())
            if expected_rust[1]:
                self.assertEqual(provenance["rust"]["sha256"], expected_rust[1])
            self.assertEqual(Path(provenance["host"]["path"]), self.host.resolve())
        imports = provenance["workspace_imports"]
        self.assertTrue(imports)
        for item in imports:
            path = Path(item["path"])
            self.assertTrue(path.is_absolute())
            self.assertEqual(path, Path(item["realpath"]))
            self.assertTrue(path.is_relative_to(self.baseline.resolve()))
            self.assertRegex(item["sha256"], r"^[0-9a-f]{64}$")
        import_paths = [item["path"] for item in imports]
        self.assertEqual(import_paths, sorted(set(import_paths)))

        cases = report["cases"]
        self.assertEqual([case["id"] for case in cases], expected_cases)
        selected_specs = [item for item in self.spec["cases"] if item[0] in expected_cases]
        expected_total = sum(len(clauses) for _, clauses in selected_specs)
        if expected_cases == [case_id for case_id, _ in self.spec["cases"]]:
            self.assertEqual(expected_total, 34)
        self.assertEqual(report["summary"]["cases"]["total"], len(expected_cases))
        self.assertEqual(report["summary"]["clauses"]["total"], expected_total)
        for label in ("pass", "fail", "blocked"):
            self.assertEqual(report["summary"]["cases"][label],
                             sum(case["status"] == label for case in cases))
        self.assertEqual(report["cleanup"], {
            "workers_stopped": True, "streams_closed": True, "temp_removed": True
        })
        self.assertTrue(report["limitations"])
        limitation_text = " ".join(report["limitations"]).lower()
        for phrase in ("partial", "api", "cli", "plugins", "media", "execution",
                       "instructions", "compaction", "controls", "jobs", "platform",
                       "performance"):
            self.assertIn(phrase, limitation_text)
        self.assertTrue(all(isinstance(op["index"], int) for op in report["operations"]))
        self.assertEqual([op["index"] for op in report["operations"]],
                         list(range(len(report["operations"]))))
        for op in report["operations"]:
            self.assertIn(op["target"], ("baseline", "rust"))
            self.assertIn(op["kind"], ("http", "jsonl", "lifecycle"))
            self.assertIsInstance(op["request"], dict)
            self.assertTrue(op["case_id"])
            if op["kind"] != "lifecycle":
                self.assertTrue(op["response"] is None or isinstance(op["response"], dict))
            if op["kind"] == "lifecycle":
                if op["request"].get("op") == "start":
                    if op["response"] is not None and op["target"] == "baseline":
                        self.assertIs(op["response"].get("ready"), True)
                    elif op["response"] is not None:
                        self.assertEqual(op["response"], {
                            "event": "ready", "protocol": "m2a/2"
                        })
                if op["request"].get("op") == "reopen":
                    if op["response"] is not None and op["target"] == "baseline":
                        self.assertEqual(op["response"].get("ready"), True)
                    elif op["response"] is not None:
                        self.assertEqual(op["response"], {
                            "event": "ready", "protocol": "m2a/2"
                        })
                if op["request"].get("op") == "close":
                    response = op["response"] or {}
                    acknowledgement = response.get("acknowledgement")
                    if acknowledgement is not None:
                        self.assertIsInstance(acknowledgement.get("ok"), bool)
                        self.assertTrue(acknowledgement.get("id"))
                        if "exit_code" in response:
                            self.assertIsInstance(response["exit_code"], int)
                    else:
                        self.assertEqual(report["status"], "fail")
        operation_groups = {}
        for op in report["operations"]:
            operation_groups.setdefault((op["target"], op["case_id"]), []).append(op)
        for grouped in operation_groups.values():
            starts = [op["index"] for op in grouped if op["kind"] == "lifecycle"
                      and op["request"].get("op") == "start"]
            closes = [op["index"] for op in grouped if op["kind"] == "lifecycle"
                      and op["request"].get("op") == "close"]
            runtime = [op["index"] for op in grouped if op["kind"] != "lifecycle"]
            if runtime and starts:
                self.assertLess(min(starts), min(runtime))
            if runtime and closes:
                self.assertGreater(max(closes), max(runtime))
        self.validate_profiles(report)
        self.validate_session_order(report)

        clause_statuses = []
        for case, (case_id, suffixes) in zip(cases, selected_specs):
            expected_ids = [case_id + "." + suffix for suffix in suffixes]
            self.assertEqual([clause["id"] for clause in case["clauses"]], expected_ids)
            self.assertEqual(len(case["clauses"]), len(suffixes))
            for clause in case["clauses"]:
                clause_statuses.append(clause["status"])
                for side in ("baseline", "rust"):
                    observation = clause[side]
                    should_execute = (side == "baseline" or
                                      side == "rust" and clause["id"] not in self.spec["rust_blocked"])
                    if side == "rust" and target == "baseline":
                        should_execute = False
                    if side == "baseline" and target == "rust":
                        should_execute = False
                    if not should_execute:
                        self.assertIsNone(observation)
                        continue
                    reason = clause.get("reason") or ""
                    if observation is None and clause["status"] == "fail" \
                            and any(code in reason for code in ("OPERATION_ERROR", "CASE_ABORTED")):
                        continue
                    if clause["status"] == "blocked" and side == "rust":
                        self.assertIsNone(observation)
                        continue
                    self.assertIsInstance(observation, dict)
                    self.assertTrue(observation["raw_operation_indexes"])
                    self.assertTrue(all(isinstance(i, int) and 0 <= i < len(report["operations"])
                                        for i in observation["raw_operation_indexes"]))
                    self.assertIn("normalized", observation)
                    self.assertTrue(self.valid_json_value(observation["normalized"]))
                    for index in observation["raw_operation_indexes"]:
                        operation = report["operations"][index]
                        self.assertEqual(operation["case_id"], case_id)
                        self.assertEqual(operation["target"], side)
                        if operation["kind"] == "http":
                            self.assertIn(operation["request"].get("method"),
                                          ("GET", "POST", "PATCH", "DELETE"))
                            self.assertTrue(operation["request"].get("path", "").startswith("/"))
                            if operation["response"] is not None:
                                status = operation["response"].get("status")
                                self.assertIn(status, (200, 204, 409))
                                if status == 204:
                                    self.assertIn(operation["response"].get("body"),
                                                  (None, "", b""))
                        if operation["kind"] == "jsonl":
                            request = operation["request"]
                            response = operation["response"]
                            self.assertTrue(request.get("id"))
                            self.assertTrue(request.get("op"))
                            if response is None:
                                self.assertEqual(clause["status"], "fail")
                                self.assertTrue(any(code in (clause.get("reason") or "")
                                                    for code in ("OPERATION_ERROR", "CASE_ABORTED")))
                            else:
                                self.assertIsInstance(response, dict)
                                self.assertEqual(response.get("id"), request["id"])
                                if response.get("ok") is False:
                                    self.assertTrue(response.get("error", {}).get("code"))
                if clause["status"] == "blocked":
                    self.assertTrue(clause["reason"])
                elif clause["status"] == "pass":
                    self.assertIsNone(clause["reason"])
                else:
                    self.assertEqual(clause["status"], "fail")
                    self.assertTrue(clause["reason"] is None or isinstance(clause["reason"], str))

        summary = report["summary"]["clauses"]
        self.assertEqual(sum(summary[key] for key in ("pass", "fail", "blocked")), expected_total)
        self.assertEqual(summary["pass"], clause_statuses.count("pass"))
        self.assertEqual(summary["fail"], clause_statuses.count("fail"))
        self.assertEqual(summary["blocked"], clause_statuses.count("blocked"))
        cleanup_failed = any("CLEANUP_FAILED" in error for error in report["errors"])
        expected_exit = 1 if summary["fail"] or cleanup_failed or not all(report["cleanup"].values()) else (
            3 if summary["blocked"] else 0)
        self.assertEqual(result.returncode, expected_exit)
        self.assertEqual(report["status"], {0: "pass", 1: "fail", 3: "blocked"}[result.returncode])
        return report

    def linked_operations(self, report, clause, side):
        indexes = clause[side]["raw_operation_indexes"]
        operations = [report["operations"][index] for index in indexes]
        self.assertTrue(operations)
        self.assertTrue(all(op["case_id"] == clause["id"].split(".", 1)[0]
                            and op["target"] == side for op in operations))
        return operations

    def valid_json_value(self, value):
        if value is None or isinstance(value, (str, bool, int)):
            return True
        if isinstance(value, float):
            return math.isfinite(value)
        if isinstance(value, list):
            return all(self.valid_json_value(item) for item in value)
        if isinstance(value, dict):
            return all(isinstance(key, str) and self.valid_json_value(item)
                       for key, item in value.items())
        return False

    def validate_profiles(self, report):
        if report["target"] == "rust":
            return
        operations = report["operations"]
        for case_number in range(1, 10):
            case_id = next(case[0] for case in self.spec["cases"]
                           if case[0].startswith(f"C{case_number:02d}-"))
            lifecycle = [op for op in operations if op["target"] == "baseline"
                         and op["case_id"] == case_id and op["kind"] == "lifecycle"
                         and op["request"].get("op") in ("start", "reopen")]
            for op in lifecycle:
                options = op["request"].get("options")
                self.assertIsInstance(options, dict)
                events = options.get("events")
                self.assertFalse(isinstance(events, dict) and "persist" in events)

        c10 = [op for op in operations if op["target"] == "baseline"
               and op["case_id"] == "C10-log-replay" and op["kind"] == "lifecycle"
               and op["request"].get("op") in ("start", "reopen")]
        if not any(case["id"] == "C10-log-replay" for case in report["cases"]):
            return
        self.assertTrue(c10)
        for op in c10:
            options = op["request"].get("options")
            self.assertIsInstance(options, dict)
            self.assertIsInstance(options.get("events"), dict)
            self.assertIs(options["events"].get("persist"), True)
        creates = [op for op in operations if op["target"] == "baseline"
                   and op["case_id"] == "C10-log-replay" and op["kind"] == "http"
                   and op["request"].get("method") == "POST"
                   and op["request"].get("path") == "/api/session"]
        admissions = self.admission_inputs([op for op in operations
                                            if op["case_id"] == "C10-log-replay"])
        self.assertTrue(creates)
        initial_start = next((op for op in c10 if op["request"].get("op") == "start"), None)
        self.assertIsNotNone(initial_start)
        first_session_create = min(op["index"] for op in creates)
        first_admission = min((item["op"]["index"] for item in admissions), default=first_session_create)
        self.assertLess(initial_start["index"], first_session_create)
        self.assertLess(initial_start["index"], first_admission)
        option_paths = [self.path_values(op["request"]["options"]) for op in c10]
        present_path_sets = [paths for paths in option_paths if paths]
        if present_path_sets:
            self.assertEqual(len(present_path_sets), len(option_paths))
            self.assertTrue(set.intersection(*present_path_sets))

    def path_values(self, value):
        found = set()
        if isinstance(value, str) and Path(value).is_absolute():
            found.add(value)
        elif isinstance(value, dict):
            for item in value.values():
                found.update(self.path_values(item))
        elif isinstance(value, list):
            for item in value:
                found.update(self.path_values(item))
        return found

    def validate_session_order(self, report):
        grouped = {}
        for operation in report["operations"]:
            grouped.setdefault((operation["target"], operation["case_id"]), []).append(operation)
        for (target, _), operations in grouped.items():
            creates = []
            admissions = []
            for operation in operations:
                request = operation["request"]
                if target == "baseline" and operation["kind"] == "http":
                    if request.get("method") == "POST" and request.get("path") == "/api/session":
                        creates.append((operation["index"], request.get("body", {}).get("id")))
                if target == "rust" and operation["kind"] == "jsonl":
                    if request.get("op") == "session.create":
                        creates.append((operation["index"], request.get("sessionID")))
            for admission in self.admission_requests(operations):
                operation = next(op for op in operations if op["request"] is admission["request"])
                matching = [index for index, session_id in creates
                            if session_id == admission["sessionID"] and index < operation["index"]]
                self.assertTrue(matching)
                request = admission["request"]
                if operation["kind"] == "http":
                    self.assertIs(request.get("body", {}).get("resume"), False)
                elif request.get("op") == "session.prompt":
                    self.assertIs(request.get("resume"), False)
                else:
                    self.assertNotIn("resume", request)

    def response_tree(self, operations):
        return [op["response"] for op in operations if op["response"] is not None]

    def contains_value(self, tree, expected):
        if tree == expected:
            return True
        if isinstance(tree, dict):
            return any(self.contains_value(value, expected) for value in tree.values())
        if isinstance(tree, list):
            return any(self.contains_value(value, expected) for value in tree)
        return False

    def baseline_invisible(self, operations):
        filtered = {}
        for op in operations:
            if op["kind"] != "http" or op["response"] is None:
                continue
            path = op["request"].get("path", "")
            query = parse_qs(urlparse(path).query)
            if path.split("?", 1)[0].endswith("/message") and query.get("type") in (
                    ["user"], ["synthetic"]):
                filtered[query["type"][0]] = (
                    op["response"].get("status") == 200
                    and op["response"].get("body", {}).get("data") == []
                )
        return filtered.get("user", False) and filtered.get("synthetic", False)

    def rust_invisible(self, operations):
        histories = [op for op in operations if op["kind"] == "jsonl"
                     and op["request"].get("op") == "session.history"]
        return any(isinstance(op["response"], dict)
                   and op["response"].get("id") == op["request"].get("id")
                   and op["response"].get("ok") is True
                   and op["response"].get("result", {}).get("messages") == []
                   for op in histories)

    def empty_inbox_for(self, operations, session_id):
        for op in operations:
            if op["kind"] == "http":
                path = urlparse(op["request"].get("path", "")).path
                if path == f"/api/session/{session_id}/inbox" and op["response"] \
                        and op["response"].get("status") == 200 \
                        and op["response"].get("body", {}).get("data") == []:
                    return True
            if op["kind"] == "jsonl" and op["request"].get("op") == "session.inbox.list" \
                    and op["request"].get("sessionID") == session_id:
                if op["response"] and op["response"].get("ok") is True \
                        and op["response"].get("result") == []:
                    return True
        return False

    def admission_requests(self, operations):
        output = []
        for op in operations:
            request = op["request"]
            if op["kind"] == "http" and request.get("method") == "POST":
                path = urlparse(request.get("path", "")).path
                kind = path.rsplit("/", 1)[-1]
                if kind in ("prompt", "synthetic"):
                    parts = path.split("/")
                    body = request.get("body", {})
                    output.append({"sessionID": parts[-2], "itemID": body.get("id"),
                                   "type": "user" if kind == "prompt" else "synthetic",
                                   "request": request})
            elif op["kind"] == "jsonl" and request.get("op") in ("session.prompt", "session.enqueue"):
                output.append({"sessionID": request.get("sessionID"),
                               "itemID": request.get("itemID"), "type": "user",
                               "request": request})
        return output

    def admission_delivery_shape(self, admissions):
        if len(admissions) != 2 or admissions[0]["sessionID"] != admissions[1]["sessionID"]:
            return False
        first = admissions[0]["request"]
        second = admissions[1]["request"]
        if "method" in first and "method" in second:
            return "delivery" not in first.get("body", {}) \
                and second.get("body", {}).get("delivery") == "queue"
        return first.get("op") == "session.prompt" and second.get("op") == "session.enqueue"

    def cancel_requests(self, operations):
        output = []
        for op in operations:
            if op["kind"] == "http" and op["request"].get("method") == "DELETE":
                output.append((op, urlparse(op["request"].get("path", "")).path.rsplit("/", 1)[-1]))
            if op["kind"] == "jsonl" and op["request"].get("op") == "session.inbox.cancel":
                output.append((op, op["request"].get("itemID")))
        return output

    def cancel_succeeded(self, operation):
        if operation["kind"] == "http":
            return operation["response"] is not None and operation["response"].get("status") == 204
        response = operation["response"]
        return isinstance(response, dict) and response.get("id") == operation["request"].get("id") \
            and response.get("ok") is True and response.get("result") is None

    def admission_acknowledgements(self, operations):
        output = {}
        for op in operations:
            if op["kind"] == "http":
                body = op["response"].get("body", {}) if op["response"] else {}
                item = body.get("data") if isinstance(body, dict) else None
                record = self.public_record(item)
                if record:
                    output[record["id"]] = record["text"]
            if op["kind"] == "jsonl":
                request = op["request"]
                response = op["response"]
                result = response.get("result", {}) if isinstance(response, dict) else {}
                if request.get("op") == "session.enqueue" and isinstance(result, dict) \
                        and result.get("itemID") == request.get("itemID"):
                    output[result["itemID"]] = request.get("text")
        return output

    def admission_ack_ids(self, operations):
        values = []
        for op in operations:
            if op["kind"] == "http" and op["request"].get("method") == "POST" \
                    and urlparse(op["request"].get("path", "")).path.rsplit("/", 1)[-1] \
                    in ("prompt", "synthetic"):
                data = op["response"].get("body", {}).get("data", {}) if op["response"] else {}
                if isinstance(data, dict) and isinstance(data.get("id"), str):
                    values.append(data["id"])
            if op["kind"] == "jsonl" and op["request"].get("op") in (
                    "session.prompt", "session.enqueue"):
                response = op["response"]
                result = response.get("result", {}) if isinstance(response, dict) else {}
                if isinstance(result, dict) and isinstance(result.get("itemID"), str):
                    values.append(result["itemID"])
        return values

    def lifecycle_actions(self, operations):
        return [(op["index"], str(op["request"].get("op", "")).lower())
                for op in operations if op["kind"] == "lifecycle"]

    def final_record_operation(self, operations):
        return next((op for op in reversed(operations)
                     if self.record_lists(op["response"])), None)

    def has_conflict(self, operations):
        return any(
            op["kind"] == "http" and op["request"].get("method") == "POST"
            and urlparse(op["request"].get("path", "")).path.rsplit("/", 1)[-1]
            in ("prompt", "synthetic")
            and op["response"] is not None and op["response"].get("status") == 409
            for op in operations
        ) or any(
            op["target"] == "rust" and op["kind"] == "jsonl"
            and op["request"].get("op") in ("session.prompt", "session.enqueue")
            and isinstance(op["response"], dict)
            and op["response"].get("ok") is False
            and isinstance(op["response"].get("error"), dict)
            and bool(op["response"]["error"].get("code"))
            for op in operations
        )

    def operation_conflicts(self, operation):
        if operation["kind"] == "http":
            return operation["response"] is not None \
                and operation["response"].get("status") == 409
        response = operation["response"]
        return isinstance(response, dict) and response.get("ok") is False \
            and isinstance(response.get("error"), dict) \
            and bool(response["error"].get("code"))

    def public_record(self, value):
        if not isinstance(value, dict):
            return None
        if isinstance(value.get("itemID"), str) and isinstance(value.get("text"), str):
            return {"id": value["itemID"], "text": value["text"],
                    "delivery": value.get("delivery"), "type": "user",
                    "sessionID": value.get("sessionID")}
        payload = value.get("payload")
        if isinstance(value.get("id"), str) and isinstance(payload, dict) \
                and isinstance(payload.get("text"), str):
            return {"id": value["id"], "text": payload["text"],
                    "delivery": value.get("delivery"),
                    "type": value.get("type"), "sessionID": value.get("sessionID"),
                    "metadata": payload.get("metadata"),
                    "description": payload.get("description")}
        return None

    def record_lists(self, tree):
        found = []
        if isinstance(tree, list):
            records = [self.public_record(value) for value in tree]
            if records and all(record is not None for record in records):
                found.append(records)
            for value in tree:
                found.extend(self.record_lists(value))
        elif isinstance(tree, dict):
            for value in tree.values():
                found.extend(self.record_lists(value))
        return found

    def operation_record_lists(self, operations):
        found = []
        for operation in operations:
            session_id = operation["request"].get("sessionID")
            if not session_id:
                path = urlparse(operation["request"].get("path", "")).path.split("/")
                if len(path) > 4 and path[1:3] == ["api", "session"]:
                    session_id = path[3]
            for records in self.record_lists(operation["response"]):
                for record in records:
                    if record["sessionID"] is None:
                        record["sessionID"] = session_id
                found.append(records)
        return found

    def inbox_snapshots(self, operations, session_id):
        snapshots = []
        for operation in operations:
            request = operation["request"]
            if operation["kind"] == "http":
                path = urlparse(request.get("path", "")).path
                if request.get("method") != "GET" or path != f"/api/session/{session_id}/inbox":
                    continue
                values = operation["response"].get("body", {}).get("data", []) \
                    if operation["response"] else []
            elif operation["kind"] == "jsonl" and request.get("op") == "session.inbox.list" \
                    and request.get("sessionID") == session_id:
                response = operation["response"]
                values = response.get("result", []) if isinstance(response, dict) \
                    and response.get("ok") is True else []
            else:
                continue
            records = [self.public_record(value) for value in values]
            if all(record is not None for record in records):
                for record in records:
                    if record["sessionID"] is None:
                        record["sessionID"] = session_id
                snapshots.append((operation, records))
        return snapshots

    def has_record_texts(self, tree, texts):
        return any([record["text"] for record in records] == texts
                   for records in self.record_lists(tree))

    def last_operation_record_list(self, operations):
        groups = self.operation_record_lists(operations)
        return groups[-1] if groups else []

    def has_queue_records(self, tree, count):
        return any(len(records) == count and all(record["delivery"] == "queue" for record in records)
                   and len({record["id"] for record in records}) == count
                   for records in self.record_lists(tree))

    def request_texts(self, tree):
        values = []
        if isinstance(tree, dict):
            if isinstance(tree.get("text"), str):
                values.append(tree["text"])
            for value in tree.values():
                values.extend(self.request_texts(value))
        elif isinstance(tree, list):
            for value in tree:
                values.extend(self.request_texts(value))
        return list(dict.fromkeys(values))

    def log_reads(self, operations):
        reads = []
        for op in operations:
            if op["kind"] != "http" or "/log" not in op["request"].get("path", ""):
                continue
            body = op["response"].get("body", {}) if op["response"] else {}
            original = body.get("text")
            frames = body.get("frames")
            query = parse_qs(urlparse(op["request"].get("path", "")).query)
            self.assertEqual(query.get("follow"), ["false"])
            self.assertIsInstance(original, str)
            self.assertIsInstance(frames, list)
            events = []
            for frame in frames:
                self.assertIsInstance(frame, dict)
                data = frame.get("data")
                events.append(json.loads(data) if isinstance(data, str) else data)
            self.assertTrue(all(isinstance(event, dict) for event in events))
            self.assertEqual(self.sse_events(original), events)
            reads.append((op, events))
        return reads

    def sse_events(self, text):
        events = []
        for chunk in text.replace("\r\n", "\n").split("\n\n"):
            data = [line[5:].lstrip() for line in chunk.splitlines() if line.startswith("data:")]
            if data:
                events.append(json.loads("\n".join(data)))
        return events

    def read_cursor(self, operation):
        query = parse_qs(urlparse(operation["request"].get("path", "")).query)
        values = query.get("after", [])
        return int(values[0]) if len(values) == 1 and values[0].isdigit() else None

    def event_seq(self, event):
        durable = event.get("durable")
        seq = durable.get("seq") if isinstance(durable, dict) else None
        return seq if isinstance(seq, int) and not isinstance(seq, bool) else None

    def admission_inputs(self, operations):
        output = []
        for op in operations:
            request = op["request"]
            if op["kind"] == "http" and request.get("method") == "POST" \
                    and request.get("path", "").endswith("/prompt"):
                parts = urlparse(request["path"]).path.split("/")
                body = request.get("body", {})
                output.append({"sessionID": parts[-2], "itemID": body.get("id"),
                               "text": body.get("text"), "op": op})
            if op["kind"] == "jsonl" and request.get("op") == "session.enqueue":
                output.append({"sessionID": request.get("sessionID"),
                               "itemID": request.get("itemID"),
                               "text": request.get("text"), "op": op})
        return output

    def admission_ack_matches(self, admission):
        op = admission["op"]
        if op["kind"] == "http":
            data = op["response"].get("body", {}).get("data", {}) if op["response"] else {}
            return data.get("id") == admission["itemID"] \
                and data.get("sessionID") == admission["sessionID"]
        response = op["response"]
        result = response.get("result", {}) if isinstance(response, dict) else {}
        return isinstance(response, dict) and response.get("id") == op["request"].get("id") \
            and response.get("ok") is True and result.get("sessionID") == admission["sessionID"] \
            and result.get("itemID") == admission["itemID"]

    def semantic_evidence(self, report, clause, side):
        operations = self.linked_operations(report, clause, side)
        responses = self.response_tree(operations)
        requests = [op["request"] for op in operations]
        cid = clause["id"]
        checks = []
        if cid in ("C01-user-first.text", "C02-user-options.text"):
            final = self.last_operation_record_list(operations)
            admissions = self.admission_requests(operations)
            checks = [[record["text"] for record in final] == ["first"],
                      self.contains_value(requests, "replacement"),
                      bool(admissions) and all(record["id"] == admissions[0]["itemID"]
                                               for record in final)]
        elif cid == "C01-user-first.identity":
            records = self.last_operation_record_list(operations)
            admissions = self.admission_requests(operations)
            ack_ids = self.admission_ack_ids(operations)
            checks = [self.contains_value(responses, "first"),
                      bool(records) and len({record["id"] for record in records}) == 1,
                      len(admissions) >= 2
                      and len({item["itemID"] for item in admissions}) == 1
                      and all(record["id"] == admissions[0]["itemID"] for record in records),
                      len(ack_ids) >= 2 and len(set(ack_ids)) == 1
                      and all(record["id"] == ack_ids[0] for record in records)]
        elif cid == "C02-user-options.metadata":
            records = self.last_operation_record_list(operations)
            checks = [any(record["metadata"] == {"tag": "first", "nested": {"n": 1}}
                          for record in records)]
        elif cid == "C02-user-options.delivery":
            records = self.last_operation_record_list(operations)
            admissions = self.admission_requests(operations)
            ack_ids = self.admission_ack_ids(operations)
            checks = [len(records) == 1 and records[0]["delivery"] == "queue",
                      len(admissions) >= 2
                      and all(record["id"] == admissions[0]["itemID"] for record in records),
                      len(ack_ids) >= 2 and len(set(ack_ids)) == 1,
                      len(admissions) >= 2
                      and "delivery" not in admissions[-1]["request"].get("body", {}),
                      side != "baseline" or bool(admissions)
                      and admissions[0]["request"].get("body", {}).get("delivery") == "queue"]
        elif cid.startswith("C03-synthetic-first."):
            records = self.last_operation_record_list(operations)
            key = cid.rsplit(".", 1)[1]
            if key == "text":
                checks = [any(record["text"] == "first" for record in records)]
            elif key == "description":
                checks = [any(record["description"] == "first description" for record in records)]
            elif key == "metadata":
                admissions = [op for op in operations if op["kind"] == "http"
                              and op["request"].get("method") == "POST"
                              and urlparse(op["request"].get("path", "")).path.endswith("/synthetic")]
                admission_metadata = [op["request"].get("body", {}).get("metadata")
                                      for op in admissions]
                acknowledgements = [op["response"].get("body", {}).get("data", {})
                                    for op in admissions if op["response"]]
                checks = [any(record["metadata"] == {"tag": "first"} for record in records),
                          len(admission_metadata) >= 2
                          and admission_metadata[:2] == [{"tag": "first"}, {"tag": "second"}],
                          len(acknowledgements) >= 2
                          and all(item.get("payload", {}).get("metadata") == {"tag": "first"}
                                  for item in acknowledgements[:2])]
            elif key == "delivery":
                checks = [any(record["delivery"] == "queue" for record in records)]
            else:
                ack_ids = self.admission_ack_ids(operations)
                checks = [bool(records) and len({record["id"] for record in records}) == 1,
                          len(ack_ids) >= 2 and len(set(ack_ids)) == 1
                          and all(record["id"] == ack_ids[0] for record in records)]
        elif cid == "C04-cross-session.user":
            groups = self.operation_record_lists(operations)
            admissions = self.admission_requests(operations)
            original = admissions[0] if admissions else {}
            destination = admissions[1] if len(admissions) > 1 else {}
            original_records = groups[0] if groups else []
            checks = [self.has_conflict(operations), len(admissions) >= 2,
                      original.get("itemID") == destination.get("itemID"),
                      original.get("sessionID") != destination.get("sessionID"),
                      original.get("type") == "user",
                      bool(original_records) and all(record["id"] == original["itemID"]
                                                     and record["sessionID"] == original["sessionID"]
                                                     and record["type"] == "user"
                                                     for record in original_records),
                      self.empty_inbox_for(operations, destination.get("sessionID")),
                      len(groups) >= 2 and groups[0] == groups[-1]]
        elif cid in ("C05-cross-type.user-synthetic", "C05-cross-type.synthetic-user"):
            all_admissions = self.admission_requests(operations)
            expected_types = ["user", "synthetic"] if cid.endswith("user-synthetic") \
                else ["synthetic", "user"]
            by_session = {}
            for item in all_admissions:
                by_session.setdefault(item["sessionID"], []).append(item)
            matching_scenarios = [items for items in by_session.values()
                                  if [item["type"] for item in items] == expected_types]
            admissions = matching_scenarios[0] if matching_scenarios else []
            admission_ops = [next((op for op in operations if op["request"] is item["request"]), None)
                            for item in admissions]
            conflict = admission_ops[1] if len(admission_ops) > 1 else None
            first = admissions[0] if admissions else {}
            second = admissions[1] if len(admissions) > 1 else {}
            first_op = admission_ops[0] if admission_ops else None
            snapshots = self.inbox_snapshots(operations, first.get("sessionID")) \
                if first.get("sessionID") else []
            original_before = [records for op, records in snapshots
                               if first_op and op["index"] > first_op["index"]
                               and conflict and op["index"] < conflict["index"]]
            original_after = [records for op, records in snapshots
                              if conflict and op["index"] > conflict["index"]]
            original_records = original_before[-1] if original_before else []
            original_after_records = original_after[-1] if original_after else []
            conflict_index = conflict["index"] if conflict else -1
            checks = [bool(conflict) and self.operation_conflicts(conflict), len(admissions) == 2,
                      [item["type"] for item in admissions] == expected_types,
                      len({item["itemID"] for item in admissions}) == 1,
                      len({item["sessionID"] for item in admissions}) == 1,
                      first_op is not None and conflict is not None
                      and first_op["index"] < conflict_index,
                      first_op is not None and first_op["response"] is not None,
                      bool(original_records) and all(record["id"] == first["itemID"]
                                                     and record["type"] == expected_types[0]
                                                     for record in original_records),
                      bool(original_after_records)
                      and original_after_records == original_records]
        elif cid == "C04-cross-session.synthetic":
            admissions = [item for item in self.admission_requests(operations)
                          if item["type"] == "synthetic"]
            admission_ops = [next((op for op in operations if op["request"] is item["request"]), None)
                            for item in admissions]
            original = admissions[0] if admissions else {}
            destination = admissions[1] if len(admissions) > 1 else {}
            first_op = admission_ops[0] if admission_ops else None
            conflict = admission_ops[1] if len(admission_ops) > 1 else None
            original_snapshots = self.inbox_snapshots(operations, original.get("sessionID")) \
                if original.get("sessionID") else []
            destination_snapshots = self.inbox_snapshots(operations, destination.get("sessionID")) \
                if destination.get("sessionID") else []
            before = [records for op, records in original_snapshots
                      if first_op and op["index"] > first_op["index"]
                      and conflict and op["index"] < conflict["index"]]
            after = [records for op, records in original_snapshots
                     if conflict and op["index"] > conflict["index"]]
            destination_after = [records for op, records in destination_snapshots
                                 if conflict and op["index"] > conflict["index"]]
            original_records = before[-1] if before else []
            original_after_records = after[-1] if after else []
            destination_records = destination_after[-1] if destination_after else None
            checks = [bool(conflict) and self.operation_conflicts(conflict), len(admissions) == 2,
                      original.get("itemID") == destination.get("itemID"),
                      original.get("sessionID") != destination.get("sessionID"),
                      original.get("type") == "synthetic",
                      first_op is not None and first_op["response"] is not None,
                      bool(original_records) and all(record["id"] == original["itemID"]
                                                     and record["sessionID"] == original["sessionID"]
                                                     and record["type"] == "synthetic"
                                                     for record in original_records),
                      bool(original_after_records) and original_after_records == original_records,
                      destination_records == []]
        elif cid == "C06-cancel-batch.order":
            checks = [self.has_record_texts(responses, ["a", "b", "c"])]
        elif cid == "C06-cancel-batch.middle":
            checks = [self.has_record_texts(responses, ["a", "c"])]
        elif cid in ("C06-cancel-batch.repeat", "C06-cancel-batch.missing"):
            groups = self.operation_record_lists(operations)
            cancels = self.cancel_requests(operations)
            cancel_ids = [item_id for _, item_id in cancels]
            admitted_ids = {item["itemID"] for item in self.admission_requests(operations)}
            checks = [bool(cancels)]
            if cid.endswith(".repeat"):
                checks.extend([all(self.cancel_succeeded(op) for op, _ in cancels),
                               len(groups) >= 2 and groups[-1] == groups[-2],
                               [record["text"] for record in groups[-1]] == ["a", "c"]
                               if groups else False,
                               len(cancel_ids) >= 2 and len(set(cancel_ids)) == 1
                               and cancel_ids[0] in admitted_ids])
            else:
                missing = [(op, item_id) for op, item_id in cancels
                           if item_id not in admitted_ids]
                missing_op, missing_id = missing[-1] if missing else (None, None)
                snapshots = self.inbox_snapshots(operations, next((item["sessionID"]
                                                                   for item in self.admission_requests(operations)),
                                                                  None))
                before_missing = [records for op, records in snapshots
                                  if missing_op and op["index"] < missing_op["index"]]
                after_missing = [records for op, records in snapshots
                                 if missing_op and op["index"] > missing_op["index"]]
                before_records = before_missing[-1] if before_missing else []
                after_records = after_missing[-1] if after_missing else []
                prior_cancel_ids = cancel_ids[:-1]
                checks.extend([len(missing) == 1 and missing_id is not None
                               and cancel_ids[-1] == missing_id
                               and self.cancel_succeeded(missing_op) if missing_op else False,
                               len(prior_cancel_ids) == 2
                               and prior_cancel_ids[0] == prior_cancel_ids[1]
                               and prior_cancel_ids[0] in admitted_ids
                               and all(self.cancel_succeeded(op) for op, _ in cancels[:-1]),
                               [record["text"] for record in before_records] == ["a", "c"],
                               before_records == after_records])
        elif cid == "C07-delivery-default.default":
            admissions = self.admission_requests(operations)
            snapshots = self.inbox_snapshots(operations, admissions[0]["sessionID"]
                                             if admissions else None)
            records = snapshots[-1][1] if snapshots else []
            checks = [len(admissions) == 2 and len(records) == 2,
                      [record["id"] for record in records]
                      == [item["itemID"] for item in admissions],
                      [record["delivery"] for record in records] == ["steer", "queue"],
                      bool(admissions) and self.admission_delivery_shape(admissions)]
        elif cid == "C07-delivery-default.queue":
            admissions = self.admission_requests(operations)
            snapshots = self.inbox_snapshots(operations, admissions[0]["sessionID"]
                                             if admissions else None)
            records = snapshots[-1][1] if snapshots else []
            checks = [len(admissions) == 2 and len(records) == 2,
                      [record["id"] for record in records]
                      == [item["itemID"] for item in admissions],
                      [record["delivery"] for record in records] == ["steer", "queue"],
                      bool(admissions) and self.admission_delivery_shape(admissions)]
        elif cid == "C07-delivery-default.pending":
            expected = self.request_texts(requests)
            checks = [bool(expected), self.has_record_texts(responses, expected)]
        elif cid == "C07-delivery-default.invisible" or cid.endswith(".invisible"):
            checks = [self.baseline_invisible(operations) if side == "baseline"
                      else self.rust_invisible(operations)]
        elif cid == "C08-requeue.delivery":
            checks = [self.has_queue_records(responses, 2)]
        elif cid == "C08-requeue.identity":
            groups = self.operation_record_lists(operations)
            admissions = self.admission_requests(operations)
            checks = [len(admissions) == 2,
                      any(len({record["id"] for record in records}) == len(records) == 2
                          and {record["id"] for record in records}
                          == {item["itemID"] for item in admissions} for records in groups)]
        elif cid == "C08-requeue.payload":
            expected = self.request_texts(requests)
            checks = [bool(expected), self.has_record_texts(responses, expected)]
        elif cid == "C08-requeue.order":
            expected = self.request_texts(requests)
            checks = [bool(expected), self.has_record_texts(responses, expected)]
        elif cid in ("C09-reopen.graceful", "C09-reopen.sigkill"):
            groups = self.operation_record_lists(operations)
            final = groups[-1] if groups else []
            acknowledgements = self.admission_acknowledgements(operations)
            actions = self.lifecycle_actions(operations)
            final_operation = self.final_record_operation(operations)
            required_action = "close" if cid.endswith(".graceful") else "sigkill"
            has_shutdown = any(action == required_action for _, action in actions)
            shutdown_index = next((index for index, action in actions if action == required_action), -1)
            reopen_indexes = [index for index, action in actions
                              if action in ("reopen", "start") and index > shutdown_index]
            checks = [bool(final) and all(record["delivery"] == "queue" for record in final),
                      bool(acknowledgements) and all(record["id"] in acknowledgements
                                                     and acknowledgements[record["id"]] == record["text"]
                                                     for record in final),
                      has_shutdown and bool(reopen_indexes) and final_operation is not None
                      and final_operation["index"] > reopen_indexes[-1]]
        elif cid == "C10-log-replay.enqueued":
            reads = self.log_reads(operations)
            initial_reads = [(op, frames) for op, frames in reads if self.read_cursor(op) == 0]
            events = [event for _, frames in initial_reads for event in frames
                      if event.get("type") == "session.inbox.enqueued"]
            admissions = self.admission_inputs(operations)
            checks = [bool(events), bool(admissions), all(self.admission_ack_matches(item)
                                                            for item in admissions),
                      all(isinstance(event.get("data"), dict)
                          and isinstance(event.get("durable"), dict)
                          and any(event["data"].get("sessionID") == item["sessionID"]
                                  and event["data"].get("inboxID") == item["itemID"]
                                  and isinstance(event["data"].get("item"), dict)
                                  and event["data"]["item"].get("type") == "user"
                                  and event["data"]["item"].get("delivery") == "queue"
                                  and self.contains_value(event["data"]["item"], item["text"])
                                  for item in admissions)
                          for event in events), bool(initial_reads)]
        elif cid == "C10-log-replay.ordered":
            reads = [(op, events) for op, events in self.log_reads(operations)
                     if self.read_cursor(op) == 0]
            sequences = [[self.event_seq(event) for event in events
                          if event.get("type") == "session.inbox.enqueued"]
                         for _, events in reads]
            checks = [bool(reads), any(sequences),
                      all(all(value is not None and value >= 0 for value in seqs)
                          and all(a < b for a, b in zip(seqs, seqs[1:])) for seqs in sequences)]
        elif cid == "C10-log-replay.synced":
            reads = self.log_reads(operations)
            all_events = [event for _, events in reads for event in events]
            aggregate = next((event.get("durable", {}).get("aggregateID")
                              for event in all_events
                              if event.get("type") == "session.inbox.enqueued"), None)
            checks = [bool(reads), all(len([event for event in events
                                            if event.get("type") == "log.synced"]) == 1
                                      for _, events in reads)]
            for _, events in reads:
                sync = next(event for event in events if event.get("type") == "log.synced")
                durable = [event for event in events if event.get("type") == "session.inbox.enqueued"]
                seqs = [self.event_seq(event) for event in durable]
                watermark = sync.get("seq")
                checks.extend([isinstance(watermark, int) and not isinstance(watermark, bool),
                               isinstance(watermark, int) and not isinstance(watermark, bool)
                               and watermark >= 0,
                               all(seq is not None for seq in seqs)
                               and isinstance(watermark, int) and not isinstance(watermark, bool)
                               and (not seqs or watermark >= max(seqs)),
                               isinstance(aggregate, str) and sync.get("aggregateID") == aggregate,
                               all(event.get("durable", {}).get("aggregateID")
                                   == sync.get("aggregateID") for event in durable)])
        elif cid == "C10-log-replay.exclusive":
            reads = self.log_reads(operations)
            initial = [(op, events) for op, events in reads if self.read_cursor(op) == 0]
            exclusive = [(op, events) for op, events in reads
                          if self.read_cursor(op) not in (None, 0)]
            initial_events = [event for _, events in initial for event in events
                              if event.get("type") == "session.inbox.enqueued"]
            checks = [bool(initial), bool(exclusive)]
            for operation, events in exclusive:
                cursor = self.read_cursor(operation)
                cursor_valid = isinstance(cursor, int) and not isinstance(cursor, bool)
                prior_initial = [(op, events) for op, events in initial if op["index"] < operation["index"]]
                observed = prior_initial[-1][1] if prior_initial else []
                observed_events = [event for event in observed
                                   if event.get("type") == "session.inbox.enqueued"]
                expected = [event for event in observed_events
                            if cursor_valid and self.event_seq(event) is not None
                            and self.event_seq(event) > cursor]
                actual = [event for event in events if event.get("type") == "session.inbox.enqueued"]
                markers = [event for event in events if event.get("type") == "log.synced"]
                observed_seqs = {self.event_seq(event) for event in observed_events}
                checks.extend([cursor_valid and cursor in observed_seqs, actual == expected,
                               events == expected + markers, len(markers) == 1,
                               bool(markers) and isinstance(markers[0].get("seq"), int)
                               and not isinstance(markers[0].get("seq"), bool)
                               and markers[0]["seq"] >= 0
                               and markers[0].get("aggregateID") == next(
                                   (event.get("durable", {}).get("aggregateID")
                                    for event in observed_events), None),
                               bool(markers) and (not expected or markers[0].get("seq", -1)
                                                  >= max(self.event_seq(event) for event in expected))])
        elif cid == "C10-log-replay.reopen":
            reads = [(op, events) for op, events in self.log_reads(operations)
                     if self.read_cursor(op) == 0]
            checks = [len(reads) >= 2]
            if len(reads) >= 2:
                first_events = reads[0][1]
                last_events = reads[-1][1]
                reopen_actions = [index for index, action in self.lifecycle_actions(operations)
                                  if action in ("reopen", "start")
                                  and reads[0][0]["index"] < index < reads[-1][0]["index"]]
                checks.extend([first_events == last_events,
                               bool(reopen_actions),
                               len([event for event in first_events
                                    if event.get("type") == "log.synced"]) == 1,
                               len([event for event in last_events
                                    if event.get("type") == "log.synced"]) == 1])
        else:
            checks = [False]
        if cid.startswith("C10-log-replay."):
            checks.append(bool(self.log_reads(operations)))
        return all(checks)

    def test_describe_is_artifact_free_public_schema(self):
        result = invoke(["--describe"])
        self.assertEqual((result.returncode, result.stderr), (0, b""))
        self.assertTrue(result.stdout.endswith(b"\n"))
        self.assertEqual(result.stdout.count(b"\n"), 1)
        doc = json.loads(result.stdout)
        self.assertEqual(doc["schema_version"], 1)
        self.assertEqual(doc["task"], "M0E")
        self.assertEqual(doc["requirements"], [f"M0E0{i}" for i in range(1, 8)])
        self.assertEqual(doc["baseline_commit"], COMMIT)
        self.assertEqual([case["id"] for case in doc["cases"]],
                         [case_id for case_id, _ in self.spec["cases"]])
        for described, (case_id, suffixes) in zip(doc["cases"], self.spec["cases"]):
            clauses = described["clauses"]
            self.assertEqual([clause["id"] for clause in clauses],
                             [case_id + "." + suffix for suffix in suffixes])
            self.assertTrue(all(clause["expectation"] for clause in clauses))
            self.assertTrue(all(clause["baseline"] == "execute" for clause in clauses))
        self.assertEqual(doc["exit_codes"], {"pass": 0, "fail": 1, "blocked": 3})
        rust_blocked = self.spec["rust_blocked"]
        for case in doc["cases"]:
            for clause in case["clauses"]:
                expected_reason = rust_blocked.get(
                    clause["id"], rust_blocked.get(clause["id"].rsplit(".", 1)[0] + ".*")
                )
                if expected_reason:
                    self.assertEqual(clause["rust"], {"status": "blocked", "reason": expected_reason})
                else:
                    if clause["id"] == "C09-reopen.sigkill":
                        self.assertIn(clause["rust"], (
                            {"status": "execute", "reason": None},
                            {"status": "blocked", "reason": "UNSUPPORTED_SIGKILL_PLATFORM"},
                        ))
                    else:
                        self.assertEqual(clause["rust"], {"status": "execute", "reason": None})

    def test_argument_and_input_failures_do_not_publish(self):
        output = self.tmpdir / "preserved.json"
        output.write_bytes(b"previous-report\n")
        for args in (["--unknown"], ["--target", "baseline"],
                     ["--target", "bogus", "--baseline-root", self.baseline, "--bun", self.bun],
                     ["--target", "baseline", "--baseline-root", "relative", "--bun", self.bun]):
            result = invoke([*args, "--output", output])
            self.assert_no_report(result, 2, "USAGE")
            self.assertEqual(output.read_bytes(), b"previous-report\n")
        missing = self.tmpdir / "absent-baseline"
        result = invoke(["--target", "baseline", "--baseline-root", missing,
                         "--bun", self.bun, "--output", output])
        self.assert_no_report(result, 1, "INPUT_UNAVAILABLE")
        self.assertEqual(output.read_bytes(), b"previous-report\n")
        parent_file = self.tmpdir / "not-a-directory"
        parent_file.write_bytes(b"parent-sentinel")
        failed_publish = invoke([*self.common("baseline"), "--case", "C06-cancel-batch",
                                 "--output", parent_file / "report.json"])
        self.assert_no_report(failed_publish, 1, "OUTPUT_PUBLICATION")
        self.assertEqual(parent_file.read_bytes(), b"parent-sentinel")

    def test_opaque_baseline_variants_reject_before_publication(self):
        variants = ((self.dirty, "BASELINE_DIRTY"),
                    (self.extra, "BASELINE_EXTRA_RUNTIME"),
                    (self.escape, "BASELINE_IMPORT_ESCAPE"))
        for root, category in variants:
            output = self.tmpdir / (category + ".json")
            output.write_bytes(b"old\n")
            rejected = invoke([*self.common("baseline", root), "--output", output])
            self.assert_no_report(rejected, 1, category)
            self.assertEqual(output.read_bytes(), b"old\n")

    def test_baseline_executes_all_public_cases_and_clauses(self):
        cases = [case_id for case_id, _ in self.spec["cases"]]
        report = self.validate_report(invoke(self.common("baseline")), "baseline", cases)
        self.assertEqual(report["summary"]["clauses"]["total"], 34)
        for case in report["cases"]:
            for clause in case["clauses"]:
                self.assertIsNotNone(clause["baseline"])
                self.assertEqual(clause["status"], "pass", clause["id"])
                self.assertTrue(self.semantic_evidence(report, clause, "baseline"), clause["id"])
        self.assertTrue(all(clause["rust"] is None
                            for case in report["cases"] for clause in case["clauses"]))

    def test_rust_and_compare_run_full_corpus_with_supported_split(self):
        cases = [case_id for case_id, _ in self.spec["cases"]]
        rust_args = self.with_rust(self.common("rust"))
        rust_report = self.validate_report(invoke(rust_args), "rust", cases)
        self.assertFalse(any(op["target"] == "baseline" and op["kind"] in ("http", "jsonl")
                             for op in rust_report["operations"]))
        blocked = [clause for case in rust_report["cases"] for clause in case["clauses"]
                   if clause["status"] == "blocked"]
        sigkill_platform_block = any(
            clause["id"] == "C09-reopen.sigkill" and
            clause["reason"] == "UNSUPPORTED_SIGKILL_PLATFORM"
            for clause in blocked
        )
        self.assertEqual(len(blocked), 14 + int(sigkill_platform_block))
        for clause in blocked:
            expected_reason = self.spec["rust_blocked"].get(
                clause["id"], self.spec["rust_blocked"].get(clause["id"].rsplit(".", 1)[0] + ".*")
            )
            if clause["id"] == "C09-reopen.sigkill":
                expected_reason = "UNSUPPORTED_SIGKILL_PLATFORM"
            self.assertEqual(clause["reason"], expected_reason)
        executed = sum(1 for case in rust_report["cases"] for clause in case["clauses"]
                       if clause["rust"] is not None)
        self.assertEqual(executed, 20 - int(sigkill_platform_block))
        for case in rust_report["cases"]:
            for clause in case["clauses"]:
                if clause["rust"] is None:
                    continue
                evidence_passes = self.semantic_evidence(rust_report, clause, "rust")
                self.assertEqual(clause["status"], "pass" if evidence_passes else "fail",
                                 clause["id"])
        compare = invoke(self.with_rust(self.common("compare")))
        compare_report = self.validate_report(compare, "compare", cases)
        for case in compare_report["cases"]:
            for clause in case["clauses"]:
                if clause["rust"] is None:
                    continue
                evidence_passes = self.semantic_evidence(compare_report, clause, "rust")
                if clause["baseline"] is not None:
                    baseline_passes = self.semantic_evidence(compare_report, clause, "baseline")
                    self.assertEqual(baseline_passes, True, clause["id"])
                self.assertEqual(clause["status"], "pass" if evidence_passes else "fail",
                                 clause["id"])

    def test_case_selection_and_atomic_stdout_publication(self):
        output = self.tmpdir / "one-case.json"
        args = self.common("baseline") + ["--case", "C06-cancel-batch", "--output", output]
        result = invoke(args)
        report = self.validate_report(result, "baseline", ["C06-cancel-batch"])
        self.assertEqual(len(report["cases"]), 1)
        self.assertEqual(output.read_bytes(), result.stdout)

    def test_benchmark_explicit_baseline_identity_fields(self):
        output = self.tmpdir / "benchmark-explicit.json"
        result = subprocess.run(
            [str(self.bun), "--no-env-file", str(BENCHMARK), "--baseline-root",
             str(self.baseline), "--bun", str(self.bun), "--rust-bin", str(self.rust),
             "--host", str(self.host), "--samples", "1", "--warmups", "0",
             "--output", str(output)],
            cwd=ROOT, capture_output=True, timeout=360, check=False,
        )
        stderr_line = result.stderr.decode("utf-8", errors="replace").splitlines()[:1]
        category = stderr_line[0].split(":", 2)[1] if stderr_line and ":" in stderr_line[0] else "none"
        self.assertEqual(result.returncode, 0,
                         f"benchmark exit={result.returncode} category={category} "
                         f"stderr={stderr_line[0][:240] if stderr_line else ''}")
        self.assertEqual(result.stderr, b"")
        self.assertEqual(result.stdout.count(b"\n"), 1)
        report = json.loads(result.stdout)
        environment = report["environment"]
        self.assertRegex(environment["baseline_tree_sha"], r"^[0-9a-f]{40}$")
        self.assertTrue(environment["baseline_root_explicit"])
        self.assertEqual(output.read_bytes(), result.stdout)

    def test_operational_failure_preserves_evidence_and_continues_cases(self):
        self.reset_fixture("operational")
        result = invoke(self.with_rust(self.common("compare"), self.operation_rust))
        cases = [case_id for case_id, _ in self.spec["cases"]]
        report = self.validate_report(result, "compare", cases, allow_stderr=True,
                                      rust_artifact=self.fixture_identity("operational"))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(report["status"], "fail")
        self.assertTrue(all(report["cleanup"].values()))
        by_id = {case["id"]: case for case in report["cases"]}
        self.assertEqual(by_id["C01-user-first"]["status"], "pass")
        c02 = by_id["C02-user-options"]
        clauses = {clause["id"]: clause for clause in c02["clauses"]}
        self.assertEqual(clauses["C02-user-options.delivery"]["status"], "fail")
        self.assertIn("OPERATION_ERROR", clauses["C02-user-options.delivery"]["reason"] or "")
        self.assertTrue(all(clause["baseline"] is not None for clause in c02["clauses"]))
        self.assertEqual(clauses["C02-user-options.metadata"]["status"], "blocked")
        self.assertEqual(clauses["C02-user-options.metadata"]["reason"],
                         "UNSUPPORTED_USER_METADATA")
        self.assertEqual(clauses["C02-user-options.text"]["status"], "fail")
        self.assertIn("CASE_ABORTED", clauses["C02-user-options.text"]["reason"] or "")
        delivery_observation = clauses["C02-user-options.delivery"]["rust"]
        self.assertIsNone(delivery_observation)
        failed_operations = [operation for operation in report["operations"]
                             if operation["target"] == "rust"
                             and operation["case_id"] == "C02-user-options"
                             and operation["kind"] == "jsonl"
                             and operation["response"] is None]
        self.assertTrue(failed_operations)
        self.assertTrue(any(operation["kind"] == "jsonl" and
                            operation["target"] == "rust" and
                            operation["case_id"] == "C02-user-options"
                            for operation in failed_operations))
        c02_admissions = [op for op in report["operations"]
                          if op["target"] == "rust" and op["case_id"] == "C02-user-options"
                          and op["kind"] == "jsonl"
                          and op["request"].get("op") == "session.enqueue"]
        self.assertTrue(c02_admissions)
        self.assertTrue(any(self.admission_ack_matches(item)
                            for item in self.admission_inputs(c02_admissions)))
        self.assertTrue(all(clause["baseline"] is not None
                            for case_id in cases for clause in by_id[case_id]["clauses"]))
        for case_id in ("C04-cross-session", "C06-cancel-batch", "C07-delivery-default",
                        "C08-requeue", "C09-reopen"):
            self.assertTrue(any(op["target"] == "rust" and op["case_id"] == case_id
                                for op in report["operations"]))
        self.assertLess(min(op["index"] for op in report["operations"]
                            if op["case_id"] == "C01-user-first"),
                        min(op["index"] for op in report["operations"]
                            if op["case_id"] == "C02-user-options"))
        self.assertTrue(any("C02-user-options" in error and "OPERATION_ERROR" in error
                            for error in report["errors"]))
        for case in report["cases"]:
            for clause in case["clauses"]:
                expected = self.spec["rust_blocked"].get(
                    clause["id"], self.spec["rust_blocked"].get(
                        clause["id"].rsplit(".", 1)[0] + ".*"))
                if clause["id"] == "C09-reopen.sigkill" \
                        and clause["reason"] == "UNSUPPORTED_SIGKILL_PLATFORM":
                    expected = "UNSUPPORTED_SIGKILL_PLATFORM"
                if expected:
                    self.assertIsNone(clause["rust"])
                    self.assertEqual(clause["status"], "blocked")
                    self.assertEqual(clause["reason"], expected)
        self.verify_fixture_ledger("operational")

    def test_cleanup_failure_does_not_rewrite_completed_counts(self):
        self.reset_fixture("cleanup")
        result = invoke(self.with_rust(self.common("compare") + ["--case", "C01-user-first"],
                                       self.cleanup_rust))
        report = self.validate_report(result, "compare", ["C01-user-first"], allow_stderr=True,
                                      rust_artifact=self.fixture_identity("cleanup"))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(report["status"], "fail")
        self.assertEqual(report["summary"]["cases"],
                         {"total": 1, "pass": 1, "fail": 0, "blocked": 0})
        self.assertEqual(report["summary"]["clauses"],
                         {"total": 2, "pass": 2, "fail": 0, "blocked": 0})
        self.assertEqual(report["cases"][0]["status"], "pass")
        self.assertTrue(all(clause["baseline"] and clause["rust"]
                            for clause in report["cases"][0]["clauses"]))
        self.assertTrue(all(report["cleanup"].values()))
        self.assertTrue(any("CLEANUP_FAILED" in error for error in report["errors"]))
        created = [op for op in report["operations"] if op["target"] == "rust"
                   and op["kind"] == "jsonl" and op["request"].get("op") == "session.create"]
        self.assertTrue(created)
        self.assertTrue(any(op["response"].get("ok") is True
                            and op["response"].get("result", {}).get("sessionID")
                            for op in created if op["response"]))
        close = [op for op in report["operations"] if op["target"] == "rust"
                 and op["kind"] == "lifecycle" and op["request"].get("op") == "close"]
        self.assertTrue(close)
        self.assertTrue(any(op["response"].get("acknowledgement", {}).get("ok") is True
                            for op in close if op["response"]))
        self.verify_fixture_ledger("cleanup")


if __name__ == "__main__":
    unittest.main()
