"""Public-contract checks for M0-R1 startup qualification reports.

The root coordinator runs this suite after producing a sanitized report and
independent public audit. These tests intentionally inspect no raw capture.
"""

import hashlib
import json
import os
import re
import unittest
from pathlib import Path


SPECS = Path("/home/btnt51/ai/opencode/rust/target/continuation-worktree/specs")
INPUT_SHA = "7d8cd91d6052f147d3526def671a5fba10d54bd19d5743b372998a3f1e6de305"
EXPECTED_SHA = "9884ec961d97ee0977b0a5bcb740cf0d03ad1db3d6d0c202588b0ce5495f51d2"
REPORT_PATH = Path(os.environ.get("DEBUG_STARTUP_REPORT", "/home/btnt51/ai/opencode/rust/target/qualification/m0r1-debug-startup-v101-r1.report.json"))
INPUT_PATH = Path(os.environ.get("DEBUG_STARTUP_INPUTS", str(SPECS / "rust-m0r1-debug-startup-inputs.json")))
EXPECTED_PATH = Path(os.environ.get("DEBUG_STARTUP_EXPECTED", str(SPECS / "rust-m0r1-debug-startup-expected.json")))
AUDIT_PATH = Path(os.environ.get("DEBUG_STARTUP_AUDIT", "/home/btnt51/ai/opencode/rust/target/qualification/m0r1-debug-startup-v101-r1.public-audit.json"))


def load_json(path):
    return json.loads(path.read_text())


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def body_json(record):
    if "body_json" in record:
        return record["body_json"]
    return json.loads(record["body_text"])


def http_body_consistent(record):
    try:
        parsed = json.loads(record["body_text"])
    except json.JSONDecodeError:
        return "body_json" not in record
    return record.get("body_json") == parsed


def matching_http_ranks(http, phases):
    observed = {"status": http["status"], "body_text": http["body_text"], "body_json": body_json(http)}
    return [phase["rank"] for phase in phases if observed == phase["http"]]


def matching_cli_ranks(cli, phases):
    fields = ("stdout_text", "stdout_json", "stderr_public", "exit_code", "signal")
    observed = {key: cli[key] for key in fields}
    return [phase["rank"] for phase in phases if observed == {key: phase["cli"][key] for key in fields}]


def cli_capture_matches(actual, expected):
    fields = ("stdout_text", "stdout_json", "stderr_public", "exit_code", "signal")
    formatted = json.dumps(actual["stdout_json"], indent=2, ensure_ascii=False) + "\n"
    return ({key: actual[key] for key in fields} == {key: expected[key] for key in fields}
            and actual["stdout_text"] == formatted
            and actual["two_space_JSON_with_final_LF"] is True)


def assert_cli_capture(testcase, actual, expected):
    testcase.assertEqual({key: actual[key] for key in ("stdout_text", "stdout_json", "stderr_public", "exit_code", "signal")}, {key: expected[key] for key in ("stdout_text", "stdout_json", "stderr_public", "exit_code", "signal")})
    testcase.assertEqual(actual["stdout_text"], json.dumps(actual["stdout_json"], indent=2, ensure_ascii=False) + "\n")
    testcase.assertIs(actual["two_space_JSON_with_final_LF"], True)


def has_nondecreasing_assignment(records):
    possible = {0, 1, 2, 3}
    for record in records:
        ranks = record["matching_phase_ranks"]
        if record["id"].endswith(("final-http", "final-cli")):
            ranks = [3]
        possible = {rank for rank in ranks if any(previous <= rank for previous in possible)}
        if not possible:
            return False
    return True


def validate_group_capture(source, actual, expected):
    """Validate all public observations and boundaries for one complete group."""
    actions = source["actions"]
    by_logical_id = {action["id"]: action for action in actions}
    observed_ids = [action["id"] for action in actual["ordered_actions"]]
    groups = []
    for action_id in observed_ids:
        logical_id = re.sub(r"-attempt-\d+$", "", action_id)
        if groups and groups[-1][0] == logical_id:
            groups[-1][1].append(action_id)
        else:
            groups.append((logical_id, [action_id]))
    assert [group[0] for group in groups] == [action["id"] for action in actions]
    assert all(record["status"] == "captured" for record in actual["ordered_actions"])

    http_by_id = {record["id"]: record for record in actual["http"]}
    assert len(http_by_id) == len(actual["http"])
    assert set(http_by_id) == {action["id"] for action in actual["ordered_actions"] if action["kind"] == "http"}
    cli_by_id = {record["id"]: record for record in actual["cli"]}
    assert set(cli_by_id) == {action["id"] for action in actual["ordered_actions"] if action["kind"] == "cli"}
    for logical_id, capture_ids in groups:
        action = by_logical_id[logical_id]
        if action["kind"] != "http":
            assert len(capture_ids) == 1 and capture_ids[0] == logical_id
            continue
        is_readiness = action.get("readiness_boundary", False)
        is_activation = action.get("activation_boundary", False)
        if is_readiness or is_activation:
            limit = action["startup_attempts"]
            assert len(capture_ids) <= limit
            assert all(re.fullmatch(re.escape(logical_id) + r"-attempt-\d{2}", capture_id) for capture_id in capture_ids)
            assert [int(capture_id.rsplit("-", 1)[1]) for capture_id in capture_ids] == list(range(1, len(capture_ids) + 1))
        else:
            assert capture_ids == [logical_id]
        records = [http_by_id[capture_id] for capture_id in capture_ids]
        assert all(record["status"] is not None and not record["timed_out"] and not record["output_limited"] for record in records)
        assert all(http_body_consistent(record) for record in records)
        if is_readiness:
            assert all(record["status"] in (200, 503) for record in records)
            assert records[-1]["status"] == 200
            assert all(record["status"] == 503 for record in records[:-1])
            for record in records:
                body = body_json(record)
                assert isinstance(body.get("version"), str)
                assert isinstance(body.get("pid"), int) and not isinstance(body.get("pid"), bool) and body["pid"] > 0
                assert isinstance(body.get("urls"), list) and all(isinstance(url, str) for url in body["urls"])
                assert isinstance(body.get("paths", {}).get("tmp"), str)
                assert record["location_headers"] == []
        elif is_activation:
            assert records[-1]["status"] == 200
            try:
                parsed = json.loads(records[-1]["body_text"])
            except (KeyError, json.JSONDecodeError):
                assert False, "terminal activation must retain valid JSON body_text"
            assert "body_json" in records[-1]
            assert records[-1]["body_json"] == parsed
            for record in records[:-1]:
                assert record["status"] == 503
        else:
            assert all(record["status"] == 200 for record in records)
            if action["path"].startswith("/api/plugin"):
                required = {"opencode.agent", "opencode.config.agent", "opencode.config.reference", "opencode.config.compatibility", "opencode.config.worktree"}
                entries = records[-1]["body_json"]["data"]
                active = {item["id"] for item in entries if item["state"]["status"] == "active"}
                assert required.issubset(active)
                assert all(item["state"]["status"] != "failed" for item in entries)

    agent_http = [record for record in actual["http"] if record["path"].startswith("/api/agent")]
    agent_cli = [record for record in actual["cli"] if record["argv"] == ["debug", "agents"]]
    early_http = next(record for record in agent_http if record["id"].endswith("early-http"))
    final_http = next(record for record in agent_http if record["id"].endswith("final-http"))
    early_cli = next(record for record in agent_cli if record["id"].endswith("early-cli"))
    final_cli = next(record for record in agent_cli if record["id"].endswith("final-cli"))
    config_http = next(record for record in actual["http"] if record["path"].startswith("/api/config"))
    config_cli = next(record for record in actual["cli"] if record["argv"] == ["debug", "config"])
    assert matching_http_ranks(early_http, expected["phases"])
    assert {"status": final_http["status"], "body_text": final_http["body_text"], "body_json": body_json(final_http)} == expected["final_http"]
    assert {"status": config_http["status"], "body_text": config_http["body_text"], "body_json": body_json(config_http)} == expected["config_http"]
    assert any(cli_capture_matches(early_cli, phase["cli"]) for phase in expected["phases"])
    assert cli_capture_matches(config_cli, expected["config_cli"])
    assert cli_capture_matches(final_cli, expected["final_cli"])
    for record in agent_http:
        assert record["matching_phase_ranks"] == matching_http_ranks(record, expected["phases"])
    for record in agent_cli:
        assert record["matching_phase_ranks"] == matching_cli_ranks(record, expected["phases"])
    by_id = {**{record["id"]: record for record in agent_http}, **{record["id"]: record for record in agent_cli}}
    ordered_agent_records = [by_id[action["id"]] for action in actual["ordered_actions"] if action["id"] in by_id]
    assert len(ordered_agent_records) == 4 and has_nondecreasing_assignment(ordered_agent_records)

    activation_action = next(item for item in actions if item.get("activation_boundary"))
    activation_group = next(capture_ids for logical_id, capture_ids in groups if logical_id == activation_action["id"])
    activation_index = next(index for index, action in enumerate(actual["ordered_actions"]) if action["id"] == activation_group[-1])
    plugin_index = next(index for index, action in enumerate(actual["ordered_actions"]) if action["id"].endswith("plugins"))
    final_index = next(index for index, action in enumerate(actual["ordered_actions"]) if action["id"].endswith("final-http"))
    assert activation_index < plugin_index < final_index


def synthetic_boundary_group(source, expected, readiness_statuses, activation_statuses, terminal_body="valid"):
    """Build only public capture records needed by the shared group validator."""
    http_records = []
    cli_records = []
    ordered_actions = []
    phase = expected["phases"][3]
    for action in source["actions"]:
        action_id = action["id"]
        if action["kind"] == "server_launch":
            ordered_actions.append({"id": action_id, "kind": "server", "status": "captured"})
            continue
        if action["kind"] == "cli":
            ordered_actions.append({"id": action_id, "kind": "cli", "status": "captured"})
            value = expected["config_cli"] if action_id.endswith("config-cli") else expected["final_cli"] if action_id.endswith("final-cli") else expected["phases"][3]["cli"]
            argv = ["debug", "config"] if action_id.endswith("config-cli") else ["debug", "agents"]
            record = {"id": action_id, "argv": argv, **value}
            record["two_space_JSON_with_final_LF"] = record["stdout_text"] == json.dumps(record["stdout_json"], indent=2, ensure_ascii=False) + "\n"
            if argv == ["debug", "agents"]:
                record["matching_phase_ranks"] = matching_cli_ranks(record, expected["phases"])
            cli_records.append(record)
            continue
        statuses = readiness_statuses if action.get("readiness_boundary") else activation_statuses if action.get("activation_boundary") else [200]
        for attempt, status in enumerate(statuses, 1):
            capture_id = action_id if len(statuses) == 1 and not (action.get("readiness_boundary") or action.get("activation_boundary")) else f"{action_id}-attempt-{attempt:02}"
            ordered_actions.append({"id": capture_id, "kind": "http", "status": "captured"})
            record = {"id": capture_id, "path": action["path"], "status": status, "timed_out": False, "output_limited": False}
            if action.get("readiness_boundary"):
                record.update({"body_json": {"version": "test", "pid": 23, "urls": [], "paths": {"tmp": "/tmp"}}, "location_headers": []})
                record["body_text"] = json.dumps(record["body_json"])
            elif action.get("activation_boundary"):
                if status == 200:
                    record["body_json"] = {"data": []}
                    record["body_text"] = json.dumps(record["body_json"])
                    if terminal_body == "invalid-json":
                        record["body_text"] = "not JSON"
                    if terminal_body == "missing-parsed-json":
                        del record["body_json"]
                    if terminal_body == "inconsistent-json":
                        record["body_json"] = {"data": ["different"]}
                else:
                    record["body_text"] = "activation is still starting"
            elif action["path"].startswith("/api/agent"):
                record.update(phase["http"])
                record["matching_phase_ranks"] = matching_http_ranks(record, expected["phases"])
            elif action["path"].startswith("/api/config"):
                record.update(expected["config_http"])
            elif action["path"].startswith("/api/plugin"):
                required = ("opencode.agent", "opencode.config.agent", "opencode.config.reference", "opencode.config.compatibility", "opencode.config.worktree")
                body = {"data": [{"id": identifier, "state": {"status": "active"}} for identifier in required]}
                record.update({"status": 200, "body_json": body, "body_text": json.dumps(body)})
            http_records.append(record)
    return {"ordered_actions": ordered_actions, "http": http_records, "cli": cli_records}


class StartupReportContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = load_json(INPUT_PATH)
        cls.expected = load_json(EXPECTED_PATH)
        cls.report = load_json(REPORT_PATH)
        cls.audit = load_json(AUDIT_PATH)
        cls.input_groups = {group["id"]: group for group in cls.inputs["groups"]}
        cls.expected_groups = {group["id"]: group for group in cls.expected["groups"]}
        cls.report_groups = {group["id"]: group for group in cls.report["groups"]}

    def test_01_frozen_fixtures_have_accepted_hashes_and_exact_group_catalog(self):
        self.assertEqual(sha256(INPUT_PATH), INPUT_SHA)
        self.assertEqual(sha256(EXPECTED_PATH), EXPECTED_SHA)
        self.assertTrue(self.inputs["frozen_before_candidate_capture"])
        self.assertTrue(self.expected["frozen_before_candidate_capture"])
        self.assertEqual(len(self.inputs["groups"]), 20)
        self.assertEqual(len(self.expected["groups"]), 20)
        self.assertEqual(len(self.expected["assertions"]), 20)
        expected_ids = [f"{source}-{order}" for source in self.inputs["source_groups"] for order in ("H", "C")]
        self.assertEqual([group["id"] for group in self.inputs["groups"]], expected_ids)
        self.assertEqual([group["id"] for group in self.expected["groups"]], expected_ids)
        self.assertEqual([group["id"] for group in self.report["groups"]], expected_ids)

    def test_02_report_contract_and_fixture_bindings(self):
        report = self.report
        self.assertEqual(report["schema_version"], "1.0.1")
        self.assertEqual(report["contract_version"], "1.0.1")
        self.assertEqual(report["task"], "M0-R1-CLI-DEBUG-STARTUP")
        self.assertEqual(report["profile"], "startup")
        self.assertTrue(report["external_audit_pending"])
        self.assertFalse(report["final_accepted"])
        self.assertEqual(report["inputs"]["input_manifest_path"], str(INPUT_PATH))
        self.assertEqual(report["inputs"]["input_manifest_sha256"], INPUT_SHA)
        self.assertEqual(report["inputs"]["expected_fixture_path"], str(EXPECTED_PATH))
        self.assertEqual(report["inputs"]["expected_fixture_sha256"], EXPECTED_SHA)
        self.assertEqual(report["identity"], {**self.expected["identity"], "verified": True})

    def test_03_expected_assertions_have_exact_public_ids_and_pass(self):
        expected = [{"id": f"S{i:02}", "group": self.inputs["groups"][i - 1]["id"]} for i in range(1, 21)]
        assertions = self.report["assertions"]
        self.assertEqual(len(assertions), 20)
        self.assertEqual([{key: item[key] for key in ("id", "group")} for item in assertions], expected)
        self.assertTrue(all(item["result"] == "pass" for item in assertions))

    def test_04_each_group_preserves_fixture_metadata_and_file_inputs(self):
        for group_id, source in self.input_groups.items():
            with self.subTest(group=group_id):
                actual = self.report_groups[group_id]
                self.assertEqual(actual["source_group"], source["source_group"])
                self.assertEqual(actual["ordering"], source["ordering"])
                self.assertEqual(actual["server_launch_environment"], source["server_launch_environment"])
                self.assertEqual(actual["environment_absent"], source["environment_absent"])
                files = [{key: file[key] for key in ("sandbox_path", "mode", "sha256")} for file in source["files"]]
                self.assertEqual(actual["files"], files)
                self.assertEqual(actual["input_hashes_before"], {file["sandbox_path"]: file["sha256"] for file in source["files"]})
                self.assertEqual(actual["input_hashes_after"], actual["input_hashes_before"])

    def test_05_observations_match_complete_public_phase_objects_independently(self):
        """Check observable objects before relying on producer assertion flags."""
        for group_id, expected in self.expected_groups.items():
            with self.subTest(group=group_id):
                actual = self.report_groups[group_id]
                http_records = actual["http"]
                cli_records = actual["cli"]
                early_http = next(item for item in http_records if item["path"].startswith("/api/agent") and item["id"].endswith("early-http"))
                final_http = next(item for item in http_records if item["path"].startswith("/api/agent") and item["id"].endswith("final-http"))
                early_cli = next(item for item in cli_records if item["argv"] == ["debug", "agents"] and "early-cli" in item["id"])
                final_cli = next(item for item in cli_records if item["argv"] == ["debug", "agents"] and "final-cli" in item["id"])
                config_http = next(item for item in http_records if item["path"].startswith("/api/config"))
                config_cli = next(item for item in cli_records if item["argv"] == ["debug", "config"])
                self.assertIn({"status": early_http["status"], "body_text": early_http["body_text"], "body_json": body_json(early_http)}, [phase["http"] for phase in expected["phases"]])
                early_phase = next(phase for phase in expected["phases"] if matching_cli_ranks(early_cli, [phase]))
                assert_cli_capture(self, early_cli, early_phase["cli"])
                self.assertEqual({"status": config_http["status"], "body_text": config_http["body_text"], "body_json": body_json(config_http)}, expected["config_http"])
                assert_cli_capture(self, config_cli, expected["config_cli"])
                self.assertEqual({"status": final_http["status"], "body_text": final_http["body_text"], "body_json": body_json(final_http)}, expected["final_http"])
                assert_cli_capture(self, final_cli, expected["final_cli"])

    def test_06_matching_phase_ranks_are_recomputed_from_complete_capture_objects(self):
        for group_id, expected in self.expected_groups.items():
            with self.subTest(group=group_id):
                actual = self.report_groups[group_id]
                for record in actual["http"]:
                    if record["path"].startswith("/api/agent"):
                        self.assertEqual(record["matching_phase_ranks"], matching_http_ranks(record, expected["phases"]))
                for record in actual["cli"]:
                    if record["argv"] == ["debug", "agents"]:
                        self.assertEqual(record["matching_phase_ranks"], matching_cli_ranks(record, expected["phases"]))

    def test_07_every_group_has_valid_ordered_actions_and_exact_final_rank(self):
        for group_id, source in self.input_groups.items():
            with self.subTest(group=group_id):
                actual = self.report_groups[group_id]
                validate_group_capture(source, actual, self.expected_groups[group_id])
                self.assertEqual(actual["phase_coverage"][-1]["rank"], 3)
                agent_records = [record for record in actual["http"] + actual["cli"] if record.get("matching_phase_ranks") is not None]
                records_by_id = {record["id"]: record for record in agent_records}
                ordered_agent_records = [records_by_id[action["id"]] for action in actual["ordered_actions"] if action["id"] in records_by_id]
                self.assertEqual(len(ordered_agent_records), 4)
                self.assertTrue(has_nondecreasing_assignment(ordered_agent_records))
                self.assertEqual(actual["http"][-1]["body_json"], self.expected_groups[group_id]["final_http"]["body_json"])

    def test_08_coverage_distinguishes_definite_ambiguous_and_fixture_only(self):
        for group_id, expected in self.expected_groups.items():
            with self.subTest(group=group_id):
                actual = self.report_groups[group_id]
                self.assertEqual([item["rank"] for item in actual["phase_coverage"]], [0, 1, 2, 3])
                for phase, coverage in zip(expected["phases"], actual["phase_coverage"]):
                    rank = phase["rank"]
                    agent_records = {record["id"]: record for record in actual["http"] + actual["cli"] if record.get("matching_phase_ranks") is not None}
                    matches = [action["id"] for action in actual["ordered_actions"] if action["id"] in agent_records and rank in agent_records[action["id"]]["matching_phase_ranks"]]
                    self.assertEqual(coverage["matching_capture_ids"], matches)
                    definite = [
                        capture_id
                        for capture_id in matches
                        for record in [agent_records[capture_id]]
                        if rank in record["matching_phase_ranks"]
                        and ((record["id"].endswith("final-http") or record["id"].endswith("final-cli")) and rank == 3
                             or (record["id"].endswith("early-http") or record["id"].endswith("early-cli")) and len(record["matching_phase_ranks"]) == 1)
                    ]
                    self.assertEqual(coverage["definite_capture_ids"], definite)
                    if coverage["definite_capture_ids"]:
                        self.assertEqual(coverage["classification"], "definitely_observed")
                    elif matches:
                        self.assertEqual(coverage["classification"], "ambiguous_match_only")
                    else:
                        self.assertEqual(coverage["classification"], "source_derived_only")

    def test_09_readiness_and_integration_retries_are_complete_and_well_formed(self):
        minimum_servers = minimum_cli = minimum_http = 0
        for group in self.inputs["groups"]:
            actions = group["actions"]
            minimum_servers += sum(action["kind"] == "server_launch" for action in actions)
            minimum_cli += sum(action["kind"] == "cli" for action in actions)
            minimum_http += sum(action["kind"] == "http" for action in actions)
            report_group = self.report_groups[group["id"]]
            for action in actions:
                if action.get("readiness_boundary"):
                    attempts = [item for item in report_group["http"] if item["path"] == "/api/info"]
                    self.assertGreaterEqual(len(attempts), 1)
                    self.assertLessEqual(len(attempts), 25)
                    self.assertEqual([item["attempt"] for item in attempts], list(range(1, len(attempts) + 1)))
                    self.assertTrue(all(item["location_headers"] == [] for item in attempts))
                    self.assertTrue(all(item["status"] in (200, 503) for item in attempts))
                    self.assertTrue(all(item["body_json"]["version"] and isinstance(item["body_json"]["version"], str) for item in attempts))
                    self.assertTrue(all(isinstance(item["body_json"]["pid"], int) and not isinstance(item["body_json"]["pid"], bool) and item["body_json"]["pid"] > 0 for item in attempts))
                    self.assertTrue(all(isinstance(item["body_json"]["urls"], list) and all(isinstance(url, str) for url in item["body_json"]["urls"]) for item in attempts))
                    self.assertTrue(all(isinstance(item["body_json"]["paths"]["tmp"], str) for item in attempts))
                    self.assertEqual(attempts[-1]["status"], 200)
                    self.assertTrue(all(item["status"] == 503 for item in attempts[:-1]))
                if action.get("activation_boundary"):
                    attempts = [item for item in report_group["http"] if item["path"].startswith("/api/integration")]
                    self.assertGreaterEqual(len(attempts), 1)
                    self.assertLessEqual(len(attempts), 5)
                    self.assertEqual(attempts[-1]["status"], 200)
                    self.assertTrue(all(item["status"] == 503 for item in attempts[:-1]))
                    self.assertTrue(all(not item["timed_out"] and not item["output_limited"] for item in attempts))
                    self.assertTrue(all(http_body_consistent(item) for item in attempts))
                    self.assertIn("body_json", attempts[-1])
        self.assertGreaterEqual(sum(len(group["ordered_actions"]) for group in self.report["groups"] if any(a["kind"] == "server_launch" for a in self.input_groups[group["id"]]["actions"])), minimum_servers)
        self.assertGreaterEqual(sum(len(group["cli"]) for group in self.report["groups"]), max(minimum_cli, 60))
        self.assertGreaterEqual(sum(len(group["http"]) for group in self.report["groups"]), max(minimum_http, 120))

    def test_10_final_reads_follow_successful_activation_and_plugins(self):
        required = {"opencode.agent", "opencode.config.agent", "opencode.config.reference", "opencode.config.compatibility", "opencode.config.worktree"}
        for group_id, actual in self.report_groups.items():
            with self.subTest(group=group_id):
                actions = [item["id"] for item in actual["ordered_actions"]]
                activation = max(i for i, value in enumerate(actions) if "activation" in value)
                final = next(i for i, value in enumerate(actions) if value.endswith("final-http"))
                plugin = next(i for i, value in enumerate(actions) if value.endswith("plugins"))
                self.assertLess(activation, plugin)
                self.assertLess(plugin, final)
                activation_record = [item for item in actual["http"] if item["path"].startswith("/api/integration")][-1]
                plugin_record = next(item for item in actual["http"] if item["path"].startswith("/api/plugin"))
                self.assertEqual(activation_record["status"], 200)
                self.assertEqual(plugin_record["status"], 200)
                self.assertEqual(json.loads(plugin_record["body_text"]), plugin_record["body_json"])
                plugin_json = plugin_record["body_json"]
                entries = plugin_json["data"]
                active = {item["id"] for item in entries if item["state"]["status"] == "active"}
                self.assertTrue(required.issubset(active))
                self.assertFalse(any(item["state"]["status"] == "failed" for item in entries))

    def test_11_cli_capture_and_report_completion_require_complete_evidence(self):
        self.assertEqual(self.report["status"], "complete")
        self.assertIsNone(self.report["failure_code"])
        self.assertTrue(self.report["infrastructure_complete"])
        self.assertIs(self.report["functional_pass"], True)
        for group in self.report["groups"]:
            for cli in group["cli"]:
                self.assertEqual(cli["exit_code"], 0)
                self.assertIsNone(cli["signal"])
                self.assertEqual(cli["stderr_public"], "")
                self.assertFalse(cli["timed_out"])
                self.assertFalse(cli["output_limited"])
                self.assertTrue(cli["stdout_text"].endswith("\n"))
                self.assertEqual(cli["stdout_text"], json.dumps(cli["stdout_json"], indent=2, ensure_ascii=False) + "\n")
                self.assertTrue(cli["two_space_JSON_with_final_LF"])
            for http in group["http"]:
                self.assertFalse(http["timed_out"])
                self.assertFalse(http["output_limited"])
                if not http["path"].startswith(("/api/info", "/api/integration")):
                    self.assertEqual(http["status"], 200)
        self.assertTrue(self.report["cleanup"]["complete"])
        self.assertTrue(self.report["preservation"]["verified"])
        self.assertTrue(self.report["preservation"]["unchanged"])

    def test_12_independent_audit_binds_capture_and_acceptance_remains_pending(self):
        audit = self.audit
        self.assertEqual(audit["schema_version"], "1.0.1")
        self.assertEqual(audit["task"], "M0-R1-CLI-DEBUG-STARTUP")
        self.assertEqual(audit["capture_report_sha256"], sha256(REPORT_PATH))
        self.assertEqual(audit["input_manifest_sha256"], INPUT_SHA)
        self.assertEqual(audit["expected_fixture_sha256"], EXPECTED_SHA)
        self.assertEqual(audit["status"], "pass")
        self.assertGreater(audit["owned_process_generations"]["checked_count"], 0)
        self.assertEqual(audit["owned_process_generations"]["remaining_count"], 0)
        self.assertGreater(audit["owned_paths"]["checked_count"], 0)
        self.assertEqual(audit["owned_paths"]["remaining_count"], 0)
        mappings = audit["external_mappings"]
        self.assertGreaterEqual(mappings["required_count"], sum(action["kind"] in ("cli", "server_launch") for group in self.inputs["groups"] for action in group["actions"]))
        self.assertEqual(mappings["matched_count"], mappings["required_count"])
        self.assertGreater(audit["protected_inputs"]["checked_count"], 0)
        self.assertTrue(audit["protected_inputs"]["unchanged"])
        self.assertEqual(audit["errors"], [])


class RetryConformanceVectors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = load_json(INPUT_PATH)
        cls.expected = load_json(EXPECTED_PATH)

    def assert_vector(self, readiness_statuses, activation_statuses, retained_attempt_count, terminal_body="valid"):
        source = next(group for group in self.inputs["groups"] if group["id"] == "P02-H")
        expected = next(group for group in self.expected["groups"] if group["id"] == "P02-H")
        capture = synthetic_boundary_group(source, expected, readiness_statuses, activation_statuses, terminal_body)
        attempts = [item for item in capture["http"] if item["path"].startswith(("/api/info", "/api/integration"))]
        self.assertEqual(len(attempts), retained_attempt_count)
        validate_group_capture(source, capture, expected)

    def test_single_valid_readiness_and_activation_attempts_are_accepted(self):
        self.assert_vector([200], [200], 2)

    def test_valid_503_retries_are_retained_then_logical_boundaries_succeed(self):
        self.assert_vector([503, 200], [503, 200], 4)

    def test_terminal_activation_requires_valid_consistent_json_after_retries(self):
        for terminal_body in ("invalid-json", "missing-parsed-json", "inconsistent-json"):
            with self.subTest(terminal_body=terminal_body):
                with self.assertRaises(AssertionError):
                    self.assert_vector([503, 200], [503, 200], 4, terminal_body)

    def test_unexpected_activation_status_before_terminal_success_is_rejected(self):
        with self.assertRaises(AssertionError):
            self.assert_vector([200], [500, 200], 3)

    def test_terminal_activation_json_failures_are_rejected_without_retries(self):
        for terminal_body in ("invalid-json", "missing-parsed-json", "inconsistent-json"):
            with self.subTest(terminal_body=terminal_body):
                with self.assertRaises(AssertionError):
                    self.assert_vector([200], [200], 2, terminal_body)


if __name__ == "__main__":
    unittest.main()
