"""Public black-box qualification for the M0G execution restart corpus CLI."""
from __future__ import annotations

import json
import os
import signal
from pathlib import Path
import subprocess
import tempfile
import time
import unittest

BUN = Path(os.environ.get("OPENCODE_M0G_REAL_BUN", os.environ.get("OPENCODE_M0G_BUN", "/home/btnt51/.bun/bin/bun")))
BASELINE = Path(os.environ.get("OPENCODE_M0G_BASELINE_ROOT", os.environ.get("OPENCODE_M0G_BASELINE", "/home/btnt51/ai/opencode/rust/target/v2-baseline")))
CLI = Path(os.environ.get("OPENCODE_M0G_CLI", "/home/btnt51/ai/opencode/rust/target/continuation-worktree/rust/tools/run-execution-corpus.ts"))
PIN = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
EXPECTED = {
    "G01": ["G01.admission", "G01.completion", "G01.reopen"],
    "G02": ["G02.requests", "G02.step", "G02.ordering"],
    "G03": ["G03.kill", "G03.recovery", "G03.identity", "G03.terminal"],
}


def invoke(*args: str, env: dict[str, str] | None = None, timeout: int = 360) -> subprocess.CompletedProcess[str]:
    command = [str(BUN), "--no-env-file", str(CLI), *args]
    return subprocess.run(command, text=True, capture_output=True, timeout=timeout, env=env)


def parse_report(result: subprocess.CompletedProcess[str]) -> dict:
    return json.loads(result.stdout)


def failure_manifest() -> dict:
    path = Path(os.environ["OPENCODE_M0G_FAILURE_MANIFEST"])
    return json.loads(path.read_text())


def fixture_entry(name: str) -> dict:
    return failure_manifest()["fixtures"][name]


def ledger_rows(name: str) -> list[dict]:
    path = Path(fixture_entry(name)["ledger"])
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def process_identity_running(pid: int, expected: dict) -> bool:
    try:
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        stat = Path(f"/proc/{pid}/stat").read_text()
    except FileNotFoundError:
        return False
    fields = stat[stat.rfind(")") + 2 :].split()
    return boot == expected["boot_id"] and fields[19] == expected["start_ticks"]




def operations(report: dict, case_id: str, kind: str | None = None) -> list[dict]:
    return [op for op in report["operations"] if op["case_id"] == case_id and (kind is None or op["kind"] == kind)]


def durable_events(report: dict, case_id: str, event_type: str) -> list[dict]:
    events = [op for op in operations(report, case_id, "event") if op["response"].get("type") == event_type]
    return list({event["response"]["id"]: event for event in events}.values())


def assert_case_evidence(testcase: unittest.TestCase, report: dict, case_id: str) -> None:
    case_ops = operations(report, case_id)
    if case_id in ("G01", "G03"):
        prompts = [op for op in case_ops if op["kind"] == "sdk" and op["request"].get("method") == "session.prompt"]
        prompt_id = prompts[0]["request"]["input"]["id"]
        prompt_text = prompts[0]["request"]["input"]["text"]
        context_ops = [op for op in case_ops if op["kind"] == "sdk" and op["request"].get("method") == "session.context"]
        contexts = [op["response"] for op in context_ops]
        testcase.assertEqual(len(prompts), 1)
        testcase.assertEqual(len(contexts), 2)
        testcase.assertEqual({op["request"]["input"]["sessionID"] for op in context_ops}, {prompts[0]["request"]["input"]["sessionID"]})
        testcase.assertEqual(contexts[0], contexts[1])
        for context in contexts:
            originals = [message for message in context if message.get("type") == "user" and message.get("id") == prompt_id]
            testcase.assertEqual(len(originals), 1)
            testcase.assertEqual(originals[0].get("text"), prompt_text)
    if case_id == "G01":
        prompts = [op for op in case_ops if op["kind"] == "sdk" and op["request"].get("method") == "session.prompt"]
        self_id = prompts[0]["request"]["input"]["id"]
        enqueued = durable_events(report, case_id, "session.inbox.enqueued")
        delivered = durable_events(report, case_id, "session.inbox.delivered")
        self_success = durable_events(report, case_id, "session.execution.succeeded")
        primary = [op for op in case_ops if op["kind"] == "provider" and op["request"].get("phase") == "received" and op["request"].get("kind") == "primary"]
        testcase.assertEqual(len(prompts), 1)
        testcase.assertEqual(len(enqueued), 1)
        testcase.assertEqual(len(delivered), 1)
        testcase.assertEqual(len(self_success), 1)
        testcase.assertEqual(len(primary), 1)
        testcase.assertEqual(enqueued[0]["response"]["data"]["inboxID"], self_id)
        testcase.assertEqual(delivered[0]["response"]["data"]["inboxID"], self_id)
        testcase.assertEqual(primary[0]["request"]["kind"], "primary")
        testcase.assertTrue(any("fixture answer" in str(op["response"].get("body")) for op in case_ops if op["kind"] == "provider"))
    if case_id == "G02":
        primary_requests = [op for op in case_ops if op["kind"] == "provider" and op["request"].get("phase") == "received" and op["request"].get("kind") == "primary"]
        primary_responses = [op for op in case_ops if op["kind"] == "provider" and op["request"].get("phase") == "response" and op["request"].get("kind") == "primary"]
        testcase.assertEqual(len(primary_requests), 2)
        testcase.assertEqual(len(primary_responses), 2)
        testcase.assertEqual([op["response"]["status"] for op in primary_responses], [503, 200])
        testcase.assertEqual(primary_responses[0]["response"]["headers"].get("x-should-retry"), "true")
        testcase.assertIn("fixture retry", str(primary_responses[0]["response"]["body"]))
        testcase.assertIn("fixture answer", str(primary_responses[1]["response"]["body"]))
        started = durable_events(report, case_id, "session.step.started")
        ended = durable_events(report, case_id, "session.step.ended")
        retry = durable_events(report, case_id, "session.retry.scheduled")
        succeeded = durable_events(report, case_id, "session.execution.succeeded")
        testcase.assertEqual(len(started), 2)
        testcase.assertEqual(len(ended), 1)
        testcase.assertEqual(len(retry), 1)
        testcase.assertEqual(len(succeeded), 1)
        assistant_ids = {event["response"]["data"]["assistantMessageID"] for event in started}
        testcase.assertEqual(len(assistant_ids), 1)
        prompt_id = next(op["request"]["input"]["id"] for op in case_ops if op["kind"] == "sdk" and op["request"].get("method") == "session.prompt")
        testcase.assertNotIn(prompt_id, assistant_ids)
        retry_data = retry[0]["response"]["data"]
        testcase.assertEqual(retry_data["attempt"], 2)
        testcase.assertEqual(retry_data["error"]["status"], 503)
        testcase.assertLess(started[0]["ordinal"], retry[0]["ordinal"])
        testcase.assertLess(retry[0]["ordinal"], started[1]["ordinal"])
        testcase.assertLess(started[1]["ordinal"], ended[0]["ordinal"])
        testcase.assertLess(ended[0]["ordinal"], succeeded[0]["ordinal"])
    if case_id == "G03":
        enqueued = durable_events(report, case_id, "session.inbox.enqueued")
        delivered = durable_events(report, case_id, "session.inbox.delivered")
        notices = [event for event in durable_events(report, case_id, "session.synthetic") if event["response"]["data"].get("metadata", {}).get("notice") == "restart"]
        testcase.assertEqual(len(enqueued), 1)
        testcase.assertEqual(len(delivered), 1)
        testcase.assertEqual(len(notices), 1)
        input_id = next(op["request"]["input"]["id"] for op in case_ops if op["kind"] == "sdk" and op["request"].get("method") == "session.prompt")
        testcase.assertEqual(enqueued[0]["response"]["data"]["inboxID"], input_id)
        testcase.assertEqual(delivered[0]["response"]["data"]["inboxID"], input_id)
        testcase.assertTrue(any(op["kind"] == "sdk" and op["request"].get("method") == "session.inbox" and op["response"] == [] for op in case_ops))
        primaries = [op for op in case_ops if op["kind"] == "provider" and op["request"].get("phase") == "received" and op["request"].get("kind") == "primary"]
        testcase.assertEqual(len(primaries), 2)
        crash = [op for op in case_ops if op["kind"] == "lifecycle" and op["request"].get("operation") == "SIGKILL"]
        testcase.assertEqual(len(crash), 1)
        crash = crash[0]
        pid = crash["request"]["pid"]
        testcase.assertIsInstance(pid, int)
        testcase.assertGreater(pid, 0)
        testcase.assertIs(crash["request"]["primary_received"], True)
        testcase.assertIs(crash["request"]["headers_sent"], False)
        testcase.assertEqual(crash["response"]["exit_code"], 137)
        testcase.assertEqual(crash["response"]["signal_code"], "SIGKILL")
        reap = [op for op in case_ops if op["kind"] == "lifecycle" and op["request"].get("operation") == "owner-reaped" and op["request"].get("expected_sigkill") is True and op["request"].get("pid") == pid]
        testcase.assertEqual(len(reap), 1)
        testcase.assertEqual(reap[0]["response"]["exit_code"], 137)
        testcase.assertEqual(reap[0]["response"]["signal_code"], "SIGKILL")
        testcase.assertIs(reap[0]["response"]["graceful"], False)
        recovery_opens = [op for op in case_ops if op["kind"] == "lifecycle" and op["request"].get("operation") == "owner-open"]
        testcase.assertGreaterEqual(len(recovery_opens), 2)
        testcase.assertLess(primaries[0]["ordinal"], crash["ordinal"])
        testcase.assertLess(crash["ordinal"], recovery_opens[1]["ordinal"])
        testcase.assertLess(recovery_opens[1]["ordinal"], primaries[1]["ordinal"])
        testcase.assertEqual(len(durable_events(report, case_id, "session.execution.succeeded")), 1)
        primary_responses = [op for op in case_ops if op["kind"] == "provider" and op["request"].get("phase") == "response" and op["request"].get("kind") == "primary"]
        testcase.assertEqual(len(primary_responses), 1)
        testcase.assertEqual(primary_responses[0]["request"]["received_operation_id"], primaries[1]["id"])
        abandoned_links = [op for op in case_ops if op["kind"] == "lifecycle" and op["request"].get("operation") == "abandon-killed-owner-request" and op["request"].get("received_operation_id") == primaries[0]["id"]]
        testcase.assertEqual(len(abandoned_links), 1)
        testcase.assertIs(abandoned_links[0]["response"]["headers_sent"], False)
        testcase.assertIs(abandoned_links[0]["response"]["body_sent"], False)
        testcase.assertFalse(any(op["kind"] == "provider" and op["request"].get("phase") == "response" and op["request"].get("received_operation_id") == primaries[0]["id"] for op in case_ops))
        prompt_session = next(op["request"]["input"]["sessionID"] for op in case_ops if op["kind"] == "sdk" and op["request"].get("method") == "session.prompt")
        testcase.assertEqual({op["request"].get("sessionID") for op in primaries}, {prompt_session})


def require_positive_report(result: subprocess.CompletedProcess[str], report: dict) -> None:
    assert result.returncode == 0, result.stderr
    assert report["status"] == "pass"
    assert all(clause["status"] == "pass" for clause in report["clauses"])
    assert report["errors"] == []
    cleanup = report["cleanup"]
    assert cleanup["scopes_closed"] is True
    assert cleanup["processes_stopped"] is True
    assert cleanup["resources_closed"] is True
    assert cleanup["state_removed"] is True
    assert all(identity["stopped"] is True for identity in cleanup["identities"])
    assert all(path["removed"] is True for path in cleanup["paths"])


class M0GExecutionCorpusTests(unittest.TestCase):
    def test_describe_is_deterministic_and_exclusive(self) -> None:
        first = invoke("--describe")
        second = invoke("--describe")
        self.assertEqual(first.returncode, 0)
        self.assertEqual(first.stdout, second.stdout)
        self.assertTrue(first.stdout.endswith("\n"))
        self.assertFalse(first.stdout.endswith("\n\n"))
        report = parse_report(first)
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["task"], "execution-restart-corpus")
        self.assertEqual(report["baseline_commit"], PIN)
        cases = report["cases"]
        self.assertEqual([case["id"] for case in cases], ["G01", "G02", "G03"])
        observed = {case["id"]: [clause["id"] for clause in case["clauses"]] for case in cases}
        self.assertEqual(observed, EXPECTED)
        for case in cases:
            self.assertTrue(all(clause["requirement"].startswith("M0G") for clause in case["clauses"]))
        with tempfile.TemporaryDirectory() as directory:
            unexpected = Path(directory) / "describe-output.json"
            result = invoke("--describe", "--output", str(unexpected))
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertFalse(unexpected.exists())

    def test_invalid_arguments_are_usage_errors(self) -> None:
        invalid = [
            ("--describe", "--describe"),
            ("--unknown",),
            ("--case", "G01", "--case", "G02"),
            ("--case",),
            ("positional",),
            ("--baseline-root", "relative"),
            ("--bun", "relative-bun"),
        ]
        for arguments in invalid:
            with self.subTest(arguments=arguments):
                result = invoke(*arguments)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertTrue(result.stderr.startswith("error: USAGE: "))

    def test_selected_cases_have_public_clause_and_evidence_shapes(self) -> None:
        for case_id, expected_clause_ids in EXPECTED.items():
            with self.subTest(case=case_id):
                result = invoke("--baseline-root", str(BASELINE), "--bun", str(BUN), "--case", case_id)
                report = parse_report(result)
                require_positive_report(result, report)
                self.assertEqual(report["schema_version"], 1)
                self.assertEqual(report["task"], "execution-restart-corpus")
                self.assertEqual(report["baseline_commit"], PIN)
                self.assertEqual(report["selected_cases"], [case_id])
                self.assertEqual(report["status"], "pass" if result.returncode == 0 else "fail")
                clauses = report["clauses"]
                self.assertEqual([clause["id"] for clause in clauses], expected_clause_ids)
                for clause in clauses:
                    self.assertEqual(clause["requirement"], "M0G04")
                    self.assertEqual(clause["lane"], "sdk-http")
                    self.assertEqual(clause["status"], "pass")
                    self.assertTrue(clause["operation_ids"])
                operations = report["operations"]
                self.assertTrue(operations)
                self.assertEqual([op["ordinal"] for op in operations], sorted(op["ordinal"] for op in operations))
                self.assertEqual(len({op["id"] for op in operations}), len(operations))
                operation_ids = {op["id"] for op in operations}
                for clause in clauses:
                    self.assertTrue(set(clause["operation_ids"]).issubset(operation_ids))
                assert_case_evidence(self, report, case_id)
                cleanup = report["cleanup"]
                for field in ("scopes_closed", "processes_stopped", "resources_closed", "state_removed"):
                    self.assertIn(field, cleanup)
                provenance = report["provenance"]
                self.assertEqual(provenance["head"], PIN)
                self.assertTrue(provenance["verified"])
                self.assertTrue(provenance["bun"]["version"])
                self.assertTrue(provenance["bun"]["sha256"])
                self.assertTrue(provenance["loaded"])

    def test_full_corpus_selects_cases_in_catalogue_order(self) -> None:
        result = invoke("--baseline-root", str(BASELINE), "--bun", str(BUN))
        report = parse_report(result)
        require_positive_report(result, report)
        self.assertEqual(report["selected_cases"], ["G01", "G02", "G03"])
        self.assertEqual([clause["id"] for clause in report["clauses"]], sum(EXPECTED.values(), []))
        for case_id in EXPECTED:
            assert_case_evidence(self, report, case_id)

    def test_output_file_is_atomic_copy_of_stdout(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.json"
            result = invoke("--baseline-root", str(BASELINE), "--bun", str(BUN), "--case", "G01", "--output", str(output))
            require_positive_report(result, parse_report(result))
            self.assertTrue(output.is_file())
            self.assertEqual(output.read_bytes(), result.stdout.encode())
            self.assertEqual(list(Path(directory).glob(".*")), [])

    def test_unusable_bun_is_preflight_failure(self) -> None:
        result = invoke("--baseline-root", str(BASELINE), "--bun", "/definitely/unusable/bun", "--case", "G01")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertTrue(result.stderr.startswith("error: "))

    def test_invalid_baseline_preflights_are_empty_stdout(self) -> None:
        variants = [(label, Path(f"/home/btnt51/ai/opencode/rust/target/m0e-variants/{label.lower()}")) for label in ("DIRTY", "EXTRA", "ESCAPE")]
        variants.append(("WORKSPACE_DEPENDENCY", Path(os.environ["OPENCODE_M0G_BASELINE_WORKSPACE_DEPENDENCY"])))
        for label, path in variants:
            with self.subTest(variant=label):
                result = invoke("--baseline-root", str(path), "--bun", str(BUN), "--case", "G01")
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertTrue(result.stderr.startswith("error: "))


    def run_fixture(self, name: str, output: Path) -> tuple[int, str, str, float]:
        real_bun = Path(os.environ["OPENCODE_M0G_REAL_BUN"])
        manifest = failure_manifest()
        fixture = Path(fixture_entry(name)["executable"])
        command = [str(real_bun), "--no-env-file", str(CLI), "--baseline-root", str(BASELINE), "--bun", str(fixture), "--case", "G01", "--output", str(output)]
        started = time.monotonic()
        process = subprocess.Popen(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True, env=os.environ.copy())
        app_bound = (manifest["startup_ms"] + manifest["teardown_ms"]) / 1000
        watchdog = manifest["watchdog_ms"] / 1000
        self.assertLess(app_bound, watchdog)
        try:
            stdout, stderr = process.communicate(timeout=watchdog)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                process.communicate(timeout=manifest["teardown_ms"] / 1000)
            except subprocess.TimeoutExpired:
                pass
            self.fail("external watchdog expired; this is not evidence of application cleanup")
        return process.returncode, stdout, stderr, time.monotonic() - started

    def assert_fixture_processes_stopped(self, name: str) -> None:
        rows = ledger_rows(name)
        starts = [row for row in rows if row["event"] == "start" and row["role"] == "fixture"]
        self.assertTrue(starts)
        self.assertEqual(len({row["token"] for row in starts}), len(starts))
        identities = {}
        for row in rows:
            if row["event"] == "start":
                identities[(row["pid"], row["start_identity"]["boot_id"], row["start_identity"]["start_ticks"])] = row["start_identity"]
            if row["event"] == "spawn":
                identities[(row["child_pid"], row["child_start_identity"]["boot_id"], row["child_start_identity"]["start_ticks"])] = row["child_start_identity"]
        leaked = [(pid, identity) for (pid, _, _), identity in identities.items() if process_identity_running(pid, identity)]
        for pid, identity in leaked:
            if process_identity_running(pid, identity):
                os.kill(pid, signal.SIGKILL)
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline and any(process_identity_running(pid, identity) for pid, identity in leaked):
            time.sleep(0.05)
        self.assertFalse(leaked, "fixture process tree was not stopped by the runner")

    def test_hanging_bun_version_stops_owned_process_tree(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "sentinel.json"
            output.write_bytes(b"preserve-me")
            result = self.run_fixture("hang", output)
            self.assertEqual(result[0], 1)
            self.assertEqual(result[1], "")
            self.assertIn("error", result[2].lower())
            self.assertNotIn("Traceback", result[2])
            self.assertEqual(output.read_bytes(), b"preserve-me")
            self.assertEqual(list(Path(directory).iterdir()), [output])
            self.assert_fixture_processes_stopped("hang")
            descendants = [row for row in ledger_rows("hang") if row.get("role") == "hang-descendant" and row["event"] == "spawn"]
            self.assertEqual(len(descendants), 1)
            self.assertLessEqual(result[3], 85.0, "application exceeded the 75s startup plus 10s teardown bound")

    def test_interrupted_bun_bootstrap_fails_without_publication(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "sentinel.json"
            output.write_bytes(b"preserve-me")
            result = self.run_fixture("interrupted", output)
            self.assertEqual(result[0], 1)
            self.assertEqual(result[1], "")
            self.assertIn("error", result[2].lower())
            self.assertNotIn("Traceback", result[2])
            self.assertEqual(output.read_bytes(), b"preserve-me")
            self.assertEqual(list(Path(directory).iterdir()), [output])
            interrupted = [row for row in ledger_rows("interrupted") if row["role"] == "interrupted-child" and row["event"] == "exit"]
            self.assertEqual(len(interrupted), 1)
            self.assertEqual(interrupted[0]["signal"], "SIGKILL")
            state_paths = {row.get("state_path") for row in ledger_rows("interrupted") if row.get("state_path")}
            self.assertTrue(state_paths)
            self.assertTrue(all(not Path(path).exists() for path in state_paths))
            self.assert_fixture_processes_stopped("interrupted")

    def test_cleanup_failure_is_reported_truthfully(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.json"
            result = self.run_fixture("cleanup", output)
            self.assertEqual(result[0], 1)
            self.assertTrue(result[1].endswith("\n"))
            self.assertTrue(output.is_file())
            self.assertEqual(output.read_bytes(), result[1].encode())
            report = json.loads(result[1])
            self.assertEqual(report["status"], "fail")
            self.assertTrue(all(clause["status"] == "pass" for clause in report["clauses"]))
            assert_case_evidence(self, report, "G01")
            self.assertTrue(any(error["code"] == "CLEANUP_FAILED" for error in report["errors"]))
            self.assertFalse(report["cleanup"]["state_removed"])
            changed = [row for row in ledger_rows("cleanup") if row["event"] == "chmod"]
            self.assertTrue(changed)
            chmod_path = changed[-1]["path"]
            failed_paths = [entry for entry in report["cleanup"]["paths"] if os.path.commonpath([entry["path"], chmod_path]) == entry["path"] and entry["removed"] is False]
            self.assertTrue(failed_paths)
            self.assertTrue(all(clause["status"] == "pass" for clause in report["clauses"]))
            self.assert_fixture_processes_stopped("cleanup")

    def test_publication_failure_preserves_parent_file_and_emits_no_stdout(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory) / "occupied"
            parent.write_bytes(b"owned-publication-fixture")
            before = parent.read_bytes()
            target = parent / "child.json"
            result = invoke("--baseline-root", str(BASELINE), "--bun", str(BUN), "--case", "G01", "--output", str(target))
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, "")
            self.assertEqual(parent.read_bytes(), before)
            self.assertEqual(list(Path(directory).iterdir()), [parent])


if __name__ == "__main__":
    unittest.main()
