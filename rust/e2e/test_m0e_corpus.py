import json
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

    def with_rust(self, args):
        return [*args, "--rust-bin", self.rust, "--host", self.host]

    def assert_no_report(self, result, code, category=None):
        self.assertEqual(result.returncode, code)
        self.assertEqual(result.stdout, b"")
        if category:
            self.assertEqual(result.stderr.count(category.encode()), 1)
            self.assertTrue(result.stderr.startswith((category + ": ").encode()))
            self.assertEqual(result.stderr.count(b"\n"), 1)
        else:
            self.assertTrue(result.stderr)

    def validate_report(self, result, target, expected_cases):
        self.assertIn(result.returncode, (0, 1, 3))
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
            self.assertEqual(Path(provenance["rust"]["path"]), self.rust.resolve())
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
                    if clause["status"] == "blocked" and side == "rust":
                        self.assertIsNone(observation)
                        continue
                    self.assertIsInstance(observation, dict)
                    self.assertTrue(observation["raw_operation_indexes"])
                    self.assertTrue(all(isinstance(i, int) and 0 <= i < len(report["operations"])
                                        for i in observation["raw_operation_indexes"]))
                    self.assertIsInstance(observation["normalized"], (dict, list, str, int, bool))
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
                            self.assertIsInstance(response, dict)
                            self.assertEqual(response.get("id"), request["id"])
                            if response.get("ok") is False:
                                self.assertTrue(response.get("error", {}).get("code"))
                if clause["status"] == "blocked":
                    self.assertTrue(clause["reason"])
                else:
                    self.assertIsNone(clause["reason"])

        summary = report["summary"]["clauses"]
        self.assertEqual(sum(summary[key] for key in ("pass", "fail", "blocked")), expected_total)
        self.assertEqual(summary["pass"], clause_statuses.count("pass"))
        self.assertEqual(summary["fail"], clause_statuses.count("fail"))
        self.assertEqual(summary["blocked"], clause_statuses.count("blocked"))
        expected_exit = 1 if summary["fail"] or not all(report["cleanup"].values()) else (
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

    def has_empty_data(self, tree):
        if isinstance(tree, dict):
            if tree.get("data") == []:
                return True
            return any(self.has_empty_data(value) for value in tree.values())
        if isinstance(tree, list):
            return any(self.has_empty_data(value) for value in tree)
        return False

    def has_status(self, operations, status):
        return any(op["kind"] == "http" and op["response"] is not None
                   and op["response"].get("status") == status for op in operations)

    def has_conflict(self, operations):
        return self.has_status(operations, 409) or any(
            op["target"] == "rust" and isinstance(op["response"], dict)
            and op["response"].get("ok") is False
            and isinstance(op["response"].get("error"), dict)
            and bool(op["response"]["error"].get("code"))
            for op in operations
        )

    def public_record(self, value):
        if not isinstance(value, dict):
            return None
        if isinstance(value.get("itemID"), str) and isinstance(value.get("text"), str):
            return {"id": value["itemID"], "text": value["text"],
                    "delivery": value.get("delivery")}
        payload = value.get("payload")
        if isinstance(value.get("id"), str) and isinstance(payload, dict) \
                and isinstance(payload.get("text"), str):
            return {"id": value["id"], "text": payload["text"],
                    "delivery": value.get("delivery"),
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

    def has_record_texts(self, tree, texts):
        return any([record["text"] for record in records] == texts
                   for records in self.record_lists(tree))

    def last_record_list(self, tree):
        groups = self.record_lists(tree)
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

    def protocol_events(self, tree):
        values = []
        if isinstance(tree, dict):
            if tree.get("type") in ("session.inbox.enqueued", "log.synced"):
                values.append(tree)
            for value in tree.values():
                values.extend(self.protocol_events(value))
        elif isinstance(tree, list):
            for value in tree:
                values.extend(self.protocol_events(value))
        return values

    def semantic_evidence(self, report, clause, side):
        operations = self.linked_operations(report, clause, side)
        responses = self.response_tree(operations)
        requests = [op["request"] for op in operations]
        cid = clause["id"]
        checks = []
        if cid in ("C01-user-first.text", "C02-user-options.text"):
            checks = [[record["text"] for record in self.last_record_list(responses)] == ["first"],
                      self.contains_value(requests, "replacement")]
        elif cid == "C01-user-first.identity":
            records = self.last_record_list(responses)
            checks = [self.contains_value(responses, "first"),
                      bool(records) and len({record["id"] for record in records}) == 1]
        elif cid == "C02-user-options.metadata":
            records = self.last_record_list(responses)
            checks = [any(record["metadata"] == {"tag": "first", "nested": {"n": 1}}
                          for record in records)]
        elif cid == "C02-user-options.delivery":
            records = self.last_record_list(responses)
            checks = [len(records) == 1 and records[0]["delivery"] == "queue"]
        elif cid.startswith("C03-synthetic-first."):
            records = self.last_record_list(responses)
            key = cid.rsplit(".", 1)[1]
            if key == "text":
                checks = [any(record["text"] == "first" for record in records)]
            elif key == "description":
                checks = [any(record["description"] == "first description" for record in records)]
            elif key == "metadata":
                checks = [any(record["metadata"] == {"tag": "first", "nested": {"n": 1}}
                              for record in records)]
            elif key == "delivery":
                checks = [any(record["delivery"] == "queue" for record in records)]
            else:
                checks = [bool(records) and len({record["id"] for record in records}) == 1]
        elif cid == "C04-cross-session.user":
            records = [record for group in self.record_lists(responses) for record in group]
            groups = self.record_lists(responses)
            checks = [self.has_conflict(operations), self.has_empty_data(responses),
                      bool(records) and len({record["id"] for record in records}) == 1,
                      len(groups) >= 2 and groups[0] == groups[-1]]
        elif cid in ("C05-cross-type.user-synthetic", "C05-cross-type.synthetic-user"):
            records = [record for group in self.record_lists(responses) for record in group]
            groups = self.record_lists(responses)
            checks = [self.has_conflict(operations),
                      bool(records) and len({record["id"] for record in records}) == 1,
                      len(groups) >= 2 and groups[0] == groups[-1]]
        elif cid == "C04-cross-session.synthetic":
            records = [record for group in self.record_lists(responses) for record in group]
            groups = self.record_lists(responses)
            checks = [self.has_conflict(operations), self.has_empty_data(responses),
                      len(groups) >= 2 and groups[0] == groups[-1],
                      bool(records) and len({record["id"] for record in records}) == 1]
        elif cid == "C06-cancel-batch.order":
            checks = [self.has_record_texts(responses, ["a", "b", "c"])]
        elif cid == "C06-cancel-batch.middle":
            checks = [self.has_record_texts(responses, ["a", "c"])]
        elif cid in ("C06-cancel-batch.repeat", "C06-cancel-batch.missing"):
            groups = self.record_lists(responses)
            checks = [self.contains_value(responses, None) or self.has_status(operations, 204),
                      len(groups) >= 2 and groups[-1] == groups[-2],
                      [record["text"] for record in groups[-1]] == ["a", "c"] if groups else False]
        elif cid == "C07-delivery-default.default":
            checks = [self.contains_value(responses, "steer")]
        elif cid == "C07-delivery-default.queue":
            checks = [self.contains_value(responses, "queue")]
        elif cid == "C07-delivery-default.pending":
            expected = self.request_texts(requests)
            checks = [bool(expected), self.has_record_texts(responses, expected)]
        elif cid == "C07-delivery-default.invisible" or cid.endswith(".invisible"):
            checks = [self.empty_data_count(responses) >= 2]
        elif cid == "C08-requeue.delivery":
            checks = [self.has_queue_records(responses, 2)]
        elif cid == "C08-requeue.identity":
            groups = self.record_lists(responses)
            checks = [any(len({record["id"] for record in records}) == len(records) == 2
                          for records in groups)]
        elif cid == "C08-requeue.payload":
            expected = self.request_texts(requests)
            checks = [bool(expected), self.has_record_texts(responses, expected)]
        elif cid == "C08-requeue.order":
            expected = self.request_texts(requests)
            checks = [bool(expected), self.has_record_texts(responses, expected)]
        elif cid in ("C09-reopen.graceful", "C09-reopen.sigkill"):
            groups = self.record_lists(responses)
            checks = [len(groups) >= 2 and groups[0] == groups[-1],
                      bool(groups) and all(record["delivery"] == "queue" for record in groups[-1])]
        elif cid == "C10-log-replay.enqueued":
            events = [event for event in self.protocol_events(responses)
                      if event.get("type") == "session.inbox.enqueued"]
            log_responses = [op["response"] for op in operations
                             if op["kind"] == "http" and "/log" in op["request"].get("path", "")]
            checks = [bool(events), all(isinstance(event.get("data"), dict)
                                        and all(key in event["data"] for key in
                                                ("sessionID", "inboxID", "item"))
                                        for event in events),
                      bool(log_responses),
                      all(self.contains_key(log_response, "frames")
                          and isinstance(self.value_for_key(log_response, "originalSSE"), str)
                          for log_response in log_responses)]
        elif cid == "C10-log-replay.ordered":
            seqs = [value for op in operations for value in self.event_sequences(op["response"])]
            checks = [len(seqs) >= 1 and all(isinstance(value, int) and value >= 0
                                              for value in seqs),
                      all(a < b for a, b in zip(seqs, seqs[1:]))]
        elif cid == "C10-log-replay.synced":
            syncs = [event for event in self.protocol_events(responses)
                     if event.get("type") == "log.synced"]
            durable_seqs = [seq for event in self.protocol_events(responses)
                            if event.get("type") == "session.inbox.enqueued"
                            for seq in self.event_sequences(event)]
            checks = [len(syncs) == 1, bool(syncs) and isinstance(syncs[0].get("seq"), int),
                      bool(durable_seqs) and syncs[0].get("seq", -1) >= max(durable_seqs),
                      bool(syncs) and bool(durable_seqs)
                      and syncs[0].get("aggregateID") == next(
                          (event.get("durable", {}).get("aggregateID")
                           for event in self.protocol_events(responses)
                           if event.get("type") == "session.inbox.enqueued"), None)]
        elif cid == "C10-log-replay.exclusive":
            cursor = [value for op in operations for value in self.request_cursor(op["request"])]
            returned = [seq for op in operations for seq in self.event_sequences(op["response"])]
            markers = [event for event in self.protocol_events(responses)
                       if event.get("type") == "log.synced"]
            checks = [bool(cursor), bool(returned), all(seq > cursor[-1] for seq in returned),
                      len(markers) == 1]
        elif cid == "C10-log-replay.reopen":
            events = [event for event in self.protocol_events(responses)
                      if event.get("type") == "session.inbox.enqueued"]
            signatures = {(event.get("data", {}).get("inboxID"),
                           event.get("durable", {}).get("seq")) for event in events
                          if isinstance(event.get("data"), dict)
                          and isinstance(event.get("durable"), dict)}
            watermarks = {event.get("seq") for event in self.protocol_events(responses)
                          if event.get("type") == "log.synced"}
            checks = [len(signatures) == 1 and len(events) >= 2,
                      len(watermarks) == 1 and isinstance(next(iter(watermarks), None), int)]
        else:
            checks = [False]
        if cid.startswith("C10-log-replay."):
            log_responses = [op["response"] for op in operations
                             if op["kind"] == "http" and "/log" in op["request"].get("path", "")]
            checks.append(bool(log_responses) and all(
                self.contains_key(log_response, "frames")
                and isinstance(self.value_for_key(log_response, "originalSSE"), str)
                for log_response in log_responses
            ))
        return all(checks)

    def event_sequences(self, tree):
        values = []
        if isinstance(tree, dict):
            durable = tree.get("durable")
            if isinstance(durable, dict) and isinstance(durable.get("seq"), int):
                values.append(durable["seq"])
            for value in tree.values():
                values.extend(self.event_sequences(value))
        if isinstance(tree, list):
            for value in tree:
                values.extend(self.event_sequences(value))
        return values

    def contains_key(self, tree, key):
        if isinstance(tree, dict):
            return key in tree or any(self.contains_key(value, key) for value in tree.values())
        if isinstance(tree, list):
            return any(self.contains_key(value, key) for value in tree)
        return False

    def value_for_key(self, tree, key):
        if isinstance(tree, dict):
            if key in tree:
                return tree[key]
            for value in tree.values():
                found = self.value_for_key(value, key)
                if found is not None:
                    return found
        if isinstance(tree, list):
            for value in tree:
                found = self.value_for_key(value, key)
                if found is not None:
                    return found
        return None

    def request_cursor(self, tree):
        values = []
        if isinstance(tree, dict):
            path = tree.get("path")
            if isinstance(path, str):
                values.extend(int(value) for value in parse_qs(urlparse(path).query).get("after", [])
                              if value.isdigit())
            if isinstance(tree.get("after"), int):
                values.append(tree["after"])
            for value in tree.values():
                values.extend(self.request_cursor(value))
        elif isinstance(tree, list):
            for value in tree:
                values.extend(self.request_cursor(value))
        return values

    def empty_data_count(self, tree):
        if isinstance(tree, dict):
            return int(tree.get("data") == []) + sum(self.empty_data_count(value) for value in tree.values())
        if isinstance(tree, list):
            return sum(self.empty_data_count(value) for value in tree)
        return 0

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

    def test_clean_baseline_provenance_and_opaque_rejection_categories(self):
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
        self.assertFalse(any(op["target"] == "baseline" for op in rust_report["operations"]))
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
        self.assertEqual(result.returncode, 0)
        self.assertFalse(result.stderr)
        report = json.loads(result.stdout)
        environment = report["environment"]
        self.assertRegex(environment["baseline_tree_sha"], r"^[0-9a-f]{40}$")
        self.assertTrue(environment["baseline_root_explicit"])
        self.assertEqual(output.read_bytes(), result.stdout)


if __name__ == "__main__":
    unittest.main()
