import hashlib
import json
import os
import unittest
from pathlib import Path


TASK = "M0-R1-CLI-DEBUG-REFERENCE"
VERSION = "1.1"
BASELINE = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
HERE = Path(__file__).resolve()
C = HERE.parents[4]
INPUT_PATH = Path(os.environ.get("DEBUG_REFERENCE_INPUTS", C / "specs/rust-m0r1-debug-reference-inputs.json"))
EXPECTED_PATH = Path(os.environ.get("DEBUG_REFERENCE_EXPECTED", C / "specs/rust-m0r1-debug-reference-expected.json"))
REPORT_PATH = Path(os.environ.get("DEBUG_REFERENCE_REPORT", "/home/btnt51/ai/opencode/rust/target/qualification/m0r1-debug-reference-v11-r1.report.json"))
AUDIT_PATH = Path(os.environ.get("DEBUG_REFERENCE_AUDIT", "/home/btnt51/ai/opencode/rust/target/qualification/m0r1-debug-reference-v11-r1.public-audit.json"))
INPUT_SHA256 = "968f014f47fe544888777d2ab25ed6014a179a8978dcdf0cfcda96b7d467b1a3"
EXPECTED_SHA256 = "c1c3172fe1b20a2b5817a40bea6c4d900451499b601f59650a032f02a8f26594"
PRIOR_EXPECTATIONS_SHA256 = "db6b76e0a8cffa71f88d1a3932c0e8b8fc6f5bb94216dc27f7311ff25e4fae34"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def same(actual, expected):
    return all(actual.get(key) == value for key, value in expected.items())


def logical_http_id(value):
    return value.split("-attempt-", 1)[0]


class DebugReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = read_json(INPUT_PATH)
        cls.expected = read_json(EXPECTED_PATH)
        cls.report = read_json(REPORT_PATH)
        cls.audit = read_json(AUDIT_PATH)
        cls.inputs_by_id = {group["id"]: group for group in cls.inputs["groups"]}
        cls.expected_by_id = {group["id"]: group for group in cls.expected["groups"]}
        cls.report_by_id = {group["id"]: group for group in cls.report["groups"]}

    def check_contract(self, assertion):
        report = self.report
        self.assertEqual((report.get("task"), report.get("schema_version"), report.get("contract_version")), (TASK, VERSION, VERSION), "public report identity")
        self.assertEqual((report.get("profile"), report.get("mode"), report.get("status")), ("reference", "qualify", "complete"), "qualification capture status")
        self.assertTrue(report.get("reference_only") and report.get("external_audit_pending") and report.get("final_accepted") is False, "producer cannot self-accept")
        self.assertIsNone(report.get("failure_code"), "complete capture has no failure code")
        expected_identity = dict(self.expected["identity"])
        expected_identity["verified"] = True
        self.assertEqual(report.get("identity"), expected_identity, "pinned runtime identity")
        self.assertEqual(report.get("inputs", {}).get("input_manifest_path"), str(INPUT_PATH), "input fixture path binding")
        self.assertEqual(report.get("inputs", {}).get("input_manifest_sha256"), INPUT_SHA256, "input fixture binding")
        self.assertEqual(report.get("inputs", {}).get("expected_fixture_path"), str(EXPECTED_PATH), "expected fixture path binding")
        self.assertEqual(report.get("inputs", {}).get("expected_fixture_sha256"), EXPECTED_SHA256, "expected fixture binding")
        self.assertEqual(hashlib.sha256(INPUT_PATH.read_bytes()).hexdigest(), INPUT_SHA256, "frozen input fixture hash")
        self.assertEqual(hashlib.sha256(EXPECTED_PATH.read_bytes()).hexdigest(), EXPECTED_SHA256, "frozen expected fixture hash")
        self.assertTrue(report.get("identity", {}).get("verified"), "runtime identity verified")
        self.assertTrue(report.get("infrastructure_complete"), "capture infrastructure complete")
        self.assertIs(report.get("native_parity"), False, "reference profile has no native parity claim")
        self.assertTrue(report.get("cleanup", {}).get("complete"), "producer-owned cleanup complete")
        self.assertEqual(report.get("preservation"), {"verified": True, "unchanged": True, "input_manifest_sha256": INPUT_SHA256, "expected_fixture_sha256": EXPECTED_SHA256}, "protected input preservation summary")
        raw = report.get("raw_capture", {})
        self.assertTrue(raw.get("path") and len(raw.get("sha256", "")) == 64, "raw capture bound without opening it")
        self.assertTrue(report.get("inputs", {}).get("prepared_manifest_path", "").startswith("/"), "prepared manifest path bound")
        self.assertEqual(len(report.get("inputs", {}).get("prepared_manifest_sha256", "")), 64, "prepared manifest hash bound")
        self.assertEqual([g["id"] for g in report["groups"]], [g["id"] for g in self.inputs["groups"]], "ordered 15-group catalog")
        self.assertEqual([a["id"] for a in report["assertions"]], [a["id"] for a in self.expected["assertions"]], "ordered 21-assertion catalog")
        self.assertEqual(len(self.inputs["groups"]), 15, "frozen input group count")
        self.assertEqual([g["id"] for g in self.expected["groups"]], [g["id"] for g in self.inputs["groups"]], "expected group catalog")
        self.assertEqual(len(self.expected["assertions"]), 21, "frozen assertion count")
        self.assertEqual(sum(action["kind"] == "cli" for group in self.inputs["groups"] for action in group["actions"]), 26, "frozen CLI action count")
        self.assertEqual(sum(action["kind"] == "server_launch" for group in self.inputs["groups"] for action in group["actions"]), 13, "frozen server action count")
        self.assertEqual(sum(action["kind"] == "http" for group in self.inputs["groups"] for action in group["actions"]), 66, "frozen HTTP logical action count")
        boundary_groups = {group["id"] for group in self.inputs["groups"] if any(action.get("activation_boundary") for action in group["actions"])}
        self.assertEqual(boundary_groups, {"P02", "P03", "E01", "E02-new", "E02-legacy", "E02-precedence", "E03", "V01", "V02", "V03"}, "all ten activation boundary groups declared")
        group_id = assertion["group"]
        inputs = self.inputs_by_id[group_id]
        frozen = self.expected_by_id[group_id]
        actual = self.report_by_id[group_id]
        self.assertEqual(actual.get("server_launch_environment"), inputs["server_launch_environment"], group_id + " launch environment")
        self.assertEqual(actual.get("environment_absent"), inputs["environment_absent"], group_id + " absent environment")
        self.assertEqual(actual.get("files"), [{k: f[k] for k in ("sandbox_path", "mode", "sha256")} for f in inputs["files"]], group_id + " input file bindings")
        logical_actions = []
        for action in actual.get("ordered_actions", []):
            logical_id = logical_http_id(action["id"])
            if not logical_actions or logical_actions[-1]["id"] != logical_id:
                logical_actions.append({"id": logical_id, "kind": action.get("kind")})
        self.assertEqual([action["id"] for action in logical_actions], [action["id"] for action in inputs["actions"]], group_id + " ordered logical actions")
        self.assertEqual([action["kind"] for action in logical_actions], ["server" if action["kind"] == "server_launch" else action["kind"] for action in inputs["actions"]], group_id + " logical action kinds")
        self.assertTrue(all(a.get("status") == "captured" for a in actual["ordered_actions"]), group_id + " complete action outcomes")
        self.assertEqual([r["id"] for r in actual.get("cli", [])], [r["id"] for r in frozen["cli"]], group_id + " ordered CLI captures")
        http_ids = [record["id"] for record in actual.get("http", [])]
        self.assertEqual(len(http_ids), len(set(http_ids)), group_id + " unique HTTP attempt IDs")
        declared_hashes = {item["sandbox_path"]: item["sha256"] for item in inputs["files"]}
        self.assertEqual(actual.get("input_hashes_before"), declared_hashes, group_id + " before hashes cover declared fixtures")
        self.assertEqual(actual.get("input_hashes_after"), declared_hashes, group_id + " after hashes preserve declared fixtures")
        if "expectation_sources" in frozen:
            expected_http_ids = {record["id"] for record in frozen["http"]}
            self.assertTrue(all(source.get("report_sha256") == PRIOR_EXPECTATIONS_SHA256 for source in frozen["expectation_sources"].values()), group_id + " frozen historical report binding")
            self.assertTrue(all(source.get("source_action_id") in expected_http_ids for source in frozen["expectation_sources"].values()), group_id + " frozen source action binding")
        cli_by_id = {record["id"]: record for record in actual.get("cli", [])}
        http_by_id = {record["id"]: record for record in actual.get("http", [])}
        frozen_cli = {record["id"]: record for record in frozen["cli"]}
        self.assertTrue(set(assertion.get("cli_ids", [])).issubset(cli_by_id), assertion["id"] + " linked CLI captures present")
        for cli_id, expected in frozen_cli.items():
            observed = cli_by_id[cli_id]
            if assertion["id"] == "C11":
                self.assertTrue(same({key: value for key, value in observed.items() if key not in ("raw_stderr_sha256", "raw_stderr_bytes")}, {key: value for key, value in expected.items() if key not in ("raw_stderr_sha256", "raw_stderr_bytes")}), assertion["id"] + " public CLI diagnostic")
                self.assertEqual(len(observed.get("raw_stderr_sha256", "")), 64, assertion["id"] + " bounded raw stderr hash")
                self.assertGreater(observed.get("raw_stderr_bytes", 0), 0, assertion["id"] + " raw stderr byte count")
            else:
                self.assertTrue(same(observed, expected), assertion["id"] + " complete frozen CLI record")
            self.assertFalse(observed.get("timed_out") or observed.get("output_limited"), assertion["id"] + " bounded CLI capture")
            self.assertIsNone(observed.get("signal"), assertion["id"] + " signal")
            if "stdout_json" in observed:
                self.assertEqual(observed["stdout_json"], json.loads(expected["stdout_text"]), assertion["id"] + " stdout JSON/text consistency")
                formatted = json.dumps(observed["stdout_json"], indent=2, ensure_ascii=False) + "\n"
                self.assertEqual(observed.get("two_space_JSON_with_final_LF"), observed["stdout_text"] == formatted, assertion["id"] + " actual JSON formatting flag")
        integration_ids = set()
        for expected in frozen["http"]:
            if expected.get("path", "").startswith("/api/integration?"):
                logical = logical_http_id(expected["id"])
                integration_ids.add(logical)
                attempts = [record for record in actual.get("http", []) if logical_http_id(record["id"]) == logical]
                self.assertTrue(attempts, assertion["id"] + " integration attempts retained")
                self.assertLessEqual(len(attempts), 5, assertion["id"] + " integration attempts bounded")
                terminal = attempts[-1]
                self.assertEqual((terminal.get("method"), terminal.get("path"), terminal.get("status")), ("GET", expected["path"], expected["status"]), assertion["id"] + " terminal integration response")
                self.assertEqual(expected["status"], 200, assertion["id"] + " frozen integration success")
                self.assertTrue(all(record.get("status") != 200 for record in attempts[:-1]), assertion["id"] + " prior integration attempts are failures")
                self.assertTrue(all(not record.get("timed_out") and not record.get("output_limited") for record in attempts), assertion["id"] + " bounded integration attempts")
                self.assertTrue(all(record.get("method") == "GET" and record.get("path") == expected["path"] for record in attempts), assertion["id"] + " integration attempt request identity")
                continue
            observed = http_by_id.get(expected["id"])
            if observed is None:
                candidates = [record for record in actual.get("http", []) if logical_http_id(record["id"]) == logical_http_id(expected["id"]) and record.get("status") == 200]
                self.assertTrue(candidates, assertion["id"] + " successful retry captured")
                observed = candidates[-1]
                if expected.get("path", "").startswith(("/api/integration?", "/api/plugin?")):
                    self.assertTrue(same({key: value for key, value in observed.items() if key not in ("id", "attempt", "body_text", "body_json")}, {key: value for key, value in expected.items() if key not in ("id", "attempt", "body_text", "body_json")}), assertion["id"] + " complete HTTP metadata")
                else:
                    expected_public = {key: value for key, value in expected.items() if key not in ("id", "attempt")}
                    observed_public = {key: value for key, value in observed.items() if key not in ("id", "attempt")}
                    self.assertTrue(same(observed_public, expected_public), assertion["id"] + " complete frozen HTTP response")
            else:
                if expected.get("path", "").startswith(("/api/integration?", "/api/plugin?")):
                    self.assertTrue(same({key: value for key, value in observed.items() if key not in ("body_text", "body_json")}, {key: value for key, value in expected.items() if key not in ("body_text", "body_json")}), assertion["id"] + " complete HTTP metadata")
                else:
                    self.assertTrue(same(observed, expected), assertion["id"] + " complete frozen HTTP record")
            if "body_json" in observed:
                self.assertEqual(json.loads(observed["body_text"]), observed["body_json"], assertion["id"] + " complete HTTP body text/JSON")
            self.assertEqual(observed.get("method"), "GET", assertion["id"] + " HTTP method")
            self.assertFalse(observed.get("timed_out") or observed.get("output_limited"), assertion["id"] + " bounded HTTP capture")
        for observed in actual.get("http", []):
            self.assertEqual(observed.get("method"), "GET", assertion["id"] + " HTTP method")
            self.assertTrue(observed.get("path"), assertion["id"] + " HTTP path")
            self.assertIsNotNone(observed.get("status"), assertion["id"] + " HTTP status")
            self.assertFalse(observed.get("timed_out") or observed.get("output_limited"), assertion["id"] + " every HTTP attempt bounded")
            if "body_json" in observed:
                self.assertEqual(json.loads(observed["body_text"]), observed["body_json"], assertion["id"] + " retained HTTP body text/JSON")
        expected_http_ids = {record["id"] for record in frozen["http"]}
        for index, observed in enumerate(actual.get("http", [])):
            if observed["id"] in expected_http_ids or logical_http_id(observed["id"]) in integration_ids:
                continue
            logical = logical_http_id(observed["id"])
            related = [record for record in frozen["http"] if logical_http_id(record["id"]) == logical]
            self.assertTrue(related and observed.get("status") != 200, assertion["id"] + " additional HTTP attempt is a retained failure")
            later_successes = [i for i, record in enumerate(actual["http"]) if logical_http_id(record["id"]) == logical and record.get("status") == 200]
            self.assertTrue(later_successes and index < max(later_successes), assertion["id"] + " failed attempt precedes final success")
            self.assertFalse(observed.get("timed_out") or observed.get("output_limited"), assertion["id"] + " bounded failed HTTP attempt")
        for action in actual["ordered_actions"]:
            if action.get("kind") != "http":
                continue
            linked = [record for record in actual["http"] if logical_http_id(record["id"]) == logical_http_id(action["id"])]
            self.assertTrue(linked, assertion["id"] + " HTTP action linked by logical ID")
        self.check_special(assertion["id"], actual, cli_by_id, http_by_id, inputs, frozen)
        self.check_audit()
        self.assertEqual(report["assertions"][[item["id"] for item in report["assertions"]].index(assertion["id"])].get("result"), "pass", assertion["id"] + " producer assertion result")
        self.assertEqual(report.get("functional_pass"), True, "all public functional checks pass")

    def check_audit(self):
        audit = self.audit
        self.assertEqual((audit.get("schema_version"), audit.get("task"), audit.get("status")), (VERSION, TASK, "pass"), "independent public audit identity")
        self.assertEqual(audit.get("capture_report_sha256"), hashlib.sha256(REPORT_PATH.read_bytes()).hexdigest(), "audit report binding")
        self.assertEqual(audit.get("input_manifest_sha256"), INPUT_SHA256, "audit input binding")
        self.assertEqual(audit.get("expected_fixture_sha256"), EXPECTED_SHA256, "audit expected fixture binding")
        process = audit.get("owned_process_generations", {})
        paths = audit.get("owned_paths", {})
        mappings = audit.get("external_mappings", {})
        required = sum(action["kind"] in ("cli", "server_launch") for group in self.inputs["groups"] for action in group["actions"])
        self.assertGreater(process.get("checked_count", 0), 0, "owned process generations checked")
        self.assertGreaterEqual(process.get("checked_count", 0), required, "required process mappings checked")
        self.assertEqual(process.get("remaining_count"), 0, "no owned process generations remain")
        self.assertGreater(paths.get("checked_count", 0), 0, "owned paths checked")
        self.assertEqual(paths.get("remaining_count"), 0, "no owned paths remain")
        self.assertGreaterEqual(mappings.get("required_count", 0), required, "mandatory external mappings present")
        self.assertEqual(mappings.get("matched_count"), mappings.get("required_count"), "all external mappings matched")
        self.assertGreater(audit.get("protected_inputs", {}).get("checked_count", 0), 0, "protected inputs checked")
        self.assertTrue(audit.get("protected_inputs", {}).get("unchanged"), "protected inputs unchanged")
        self.assertEqual(audit.get("errors"), [], "audit has no errors")

    def check_special(self, assertion_id, group, cli, http, inputs, frozen):
        if any(action.get("activation_boundary") for action in inputs["actions"]):
            http_records = group["http"]
            integration_indices = [index for index, record in enumerate(http_records) if "/api/integration?" in record.get("path", "")]
            plugin_indices = [index for index, record in enumerate(http_records) if "/api/plugin?" in record.get("path", "")]
            config_agent_indices = [index for index, record in enumerate(http_records) if "/api/config?" in record.get("path", "") or "/api/agent?" in record.get("path", "")]
            self.assertTrue(integration_indices and plugin_indices and config_agent_indices, "activation boundary captures integration, plugin, config, and agent")
            integration_id = http_records[integration_indices[-1]]["id"]
            plugin_id = http_records[plugin_indices[0]]["id"]
            config_id = http_records[config_agent_indices[0]]["id"]
            self.assertLess(integration_indices[-1], plugin_indices[0], "terminal integration succeeds before plugin read")
            self.assertLess(plugin_indices[0], config_agent_indices[0], "plugin read precedes all config and agent reads")
            self.assertEqual((http[integration_id]["status"], http[plugin_id]["status"]), (200, 200), "integration and plugin reads succeed")
            plugins = http[plugin_id]["body_json"]["data"]
            required = {"opencode.agent", "opencode.config.agent", "opencode.config.reference", "opencode.config.compatibility", "opencode.config.worktree"}
            by_plugin = {item["id"]: item for item in plugins}
            self.assertTrue(required.issubset(by_plugin), "required plugin registrations present")
            self.assertTrue(all(by_plugin[plugin]["state"]["status"] == "active" for plugin in required), "required plugins active")
            self.assertFalse(any(item.get("state", {}).get("status") == "failed" for item in plugins), "no failed plugin state")
            self.assertEqual(http[config_id]["status"], 200, "config read follows plugin success")
            agent_records = [record for record in http_records if "/api/agent?" in record.get("path", "")]
            self.assertGreaterEqual(len(agent_records), 2, "initial and final agent observations present")
            self.assertEqual(agent_records[0]["body_text"], agent_records[-1]["body_text"], "complete initial/final agent HTTP bodies unchanged")
            expected_agent_records = [record for record in frozen["http"] if "/api/agent?" in record.get("path", "")]
            self.assertGreaterEqual(len(expected_agent_records), 2, "frozen initial and final agent expectations present")
            self.assertEqual(expected_agent_records[0]["body_text"], expected_agent_records[-1]["body_text"], "frozen initial/final agent expectations agree")
            agent_body = agent_records[0]["body_json"]
            agent_data = agent_body["data"] if isinstance(agent_body, dict) else agent_body
            cli_agent_id = next(action["id"] for action in inputs["actions"] if action["kind"] == "cli" and action["argv"][:2] == ["debug", "agents"])
            cli_agents = json.loads(cli[cli_agent_id]["stdout_text"])
            self.assertEqual(cli_agents, sorted(agent_data, key=lambda item: item["id"]), "agent CLI follows sorted HTTP data")
        if assertion_id == "D03":
            agents = json.loads(cli["P02-005"]["stdout_text"])
            self.assertEqual([item["id"] for item in agents], ["build", "compaction", "explore", "general", "plan", "summary", "title"], "default agent order")
        if assertion_id == "C11":
            self.assertEqual(cli["P06-missing-file-003"]["stderr_public"], "ClientError: UnexpectedStatus: 500\n", "public diagnostic")
            self.assertTrue(all(record["status"] == 500 and record["body_text"] == "" for record in http.values()), "both failed config HTTP reads")
        if assertion_id == "A01":
            self.assertEqual(len(json.loads(cli["V02-007"]["stdout_text"])), 8, "complete eight-agent JSON listing")
        if assertion_id == "A02":
            self.assertEqual(len(json.loads(cli["V03-007"]["stdout_text"])), 10, "complete ten-agent listing")
        if assertion_id == "R01":
            config = json.loads(cli["P04-003"]["stdout_text"])[0]["info"]["providers"]["owned"]["body"]
            for path in (("apiKey",), ("API_KEY",), ("clientSecret",), ("private_key",), ("authorization",), ("cookie",), ("nested", "password"), ("items", 1, "token"), ("headers", "plain"), ("headers", "nested", "plain"), ("headers", "items", 1, "plain"), ("urls", "user"), ("urls", "query"), ("urls", "bad")):
                value = config
                for key in path:
                    value = value[key]
                self.assertEqual(value, "***", "redaction path " + "/".join(map(str, path)))
            self.assertEqual((config["password"], config["token"], config["credential"], config["headers"]["number"]), (7, False, None, 9), "non-string sensitive values retained")
            self.assertEqual((config["tokenCount"], config["plain"], config["urls"]["other"], config["urls"]["inline"]), ("owned-safe", "owned-safe", "ftp://owned-user:owned-pass@127.0.0.1/", "prefix http://owned:owned@127.0.0.1/"), "safe and unsupported URL values retained")
        if assertion_id == "R02":
            config = json.loads(cli["V02-006"]["stdout_text"])
            agent_output = json.loads(cli["V02-007"]["stdout_text"])
            http_agents = http["V02-005"]["body_json"]["data"]
            self.assertEqual(agent_output, sorted(http_agents, key=lambda item: item["id"]), "agents preserve original request strings in ID order")
            self.assertNotEqual(config, http["V02-004"]["body_json"], "config output applies presentation redaction")
        if assertion_id in ("F01", "F02"):
            record = cli["P07-005" if assertion_id == "F01" else "P07-006"]
            self.assertEqual(record["exit_code"], 1, assertion_id + " unsupported option exit")


def make_test(assertion):
    def test(self):
        self.check_contract(assertion)
    test.__name__ = "test_" + assertion["id"].lower()
    return test


for _assertion in json.loads(EXPECTED_PATH.read_text(encoding="utf-8"))["assertions"]:
    setattr(DebugReferenceTests, "test_" + _assertion["id"].lower(), make_test(_assertion))


if __name__ == "__main__":
    unittest.main()
