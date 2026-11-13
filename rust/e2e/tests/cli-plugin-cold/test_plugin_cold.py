"""Public artifact validator for the M0.25 plugin cold capture."""

import base64
import copy
import hashlib
import json
import os
import tarfile
import unittest
from pathlib import Path


BASELINE = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
REPORT_PATH = os.environ.get("ROOT_PLUGIN_COLD_REPORT_PATH")
BINDINGS_PATH = os.environ.get("ROOT_PLUGIN_COLD_BINDINGS_PATH")
FIXTURE_PATH = os.environ.get("ROOT_PLUGIN_COLD_FIXTURE_PATH")
ORACLES_PATH = os.environ.get("ROOT_PLUGIN_COLD_ORACLES_PATH")
CAPTURE_IDS = ["D01", "C01-cold", "C01-settled", "C02-cold", "C02-settled", "C03-cold", "C03-settled"]
ARGV = {
    "D01": ["plugin", "m0r1-unknown-child"],
    "C01": ["plugin", "list"],
    "C02": ["plugin", "list", "--builtin"],
    "C03": ["plugin", "check"],
}


def read_artifact(env_name):
    value = os.environ.get(env_name)
    if not value:
        raise AssertionError(f"missing {env_name}")
    path = Path(value)
    if not path.is_absolute() or not path.is_file():
        raise AssertionError(f"{env_name} must name an absolute regular file")
    return path, json.loads(path.read_text(encoding="utf-8"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical_json(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


def bind_audit_payload(report, audit):
    payload = {key: report[key] for key in ("baseline_commit", "operations", "captures", "profiles")}
    audit["capture_payload_sha256"] = digest(canonical_json(payload))


def check_ref(ref, actual_path=None):
    assert isinstance(ref, dict)
    assert Path(ref["path"]).is_absolute()
    assert isinstance(ref["bytes"], int) and ref["bytes"] >= 0
    assert len(ref["sha256"]) == 64 and all(char in "0123456789abcdef" for char in ref["sha256"])
    if actual_path is not None:
        raw = actual_path.read_bytes()
        assert ref["path"] == str(actual_path)
        assert ref["bytes"] == len(raw)
        assert ref["sha256"] == digest(raw)


def record(path, present, kind, mode, data):
    if not present:
        return {"path": path, "present": False, "type": None, "mode": None, "bytes_base64": None, "sha256": None}
    return {
        "path": path,
        "present": True,
        "type": kind,
        "mode": mode,
        "bytes_base64": base64.b64encode(data).decode("ascii"),
        "sha256": digest(data),
    }


def repository_records(fixture, profile):
    if profile == "D01":
        return []
    archive_ref = fixture["archive"]
    archive = Path(archive_ref["path"])
    raw = archive.read_bytes()
    assert archive.is_absolute() and len(raw) == archive_ref["bytes"]
    assert digest(raw) == archive_ref["sha256"]
    records = []
    with tarfile.open(archive, "r:") as bundle:
        members = {member.name: member for member in bundle.getmembers() if member.isfile()}
        assert set(members) == {item["archive_member"] for item in fixture["files"]}
        for item in fixture["files"]:
            member = members[item["archive_member"]]
            data = bundle.extractfile(member).read()
            assert member.mode & 0o777 == item["mode"]
            assert digest(data) == item["sha256"]
            records.append(record(item["path"], True, "file", item["mode"], data))
    return records


def check_semantics(report, bindings, fixture, oracles, audit):
    assert report["schema_version"] == 1
    assert report["task"] == "M0.25"
    assert report["contract_version"] == "1.1.3"
    assert report["baseline_commit"] == BASELINE
    assert report["status"] == "complete"
    assert oracles["path_substitutions"] == []
    assert [capture["id"] for capture in report["captures"]] == CAPTURE_IDS
    assert len(report["captures"]) == 7

    operations = {operation["id"]: operation for operation in report["operations"]}
    assert len(operations) == len(report["operations"])
    for op in report["operations"]:
        assert op["profile"] in ("D01", "C01", "C02", "C03")
        assert op["kind"] in ("cli", "http", "cleanup")
        assert all(isinstance(op[k], (int, float)) and op[k] >= 0 for k in ("started_monotonic", "completed_monotonic"))
        assert op["completed_monotonic"] >= op["started_monotonic"]
    assert [op["started_monotonic"] for op in report["operations"]] == sorted(op["started_monotonic"] for op in report["operations"])
    target_operation_ids = {capture["operation_id"] for capture in report["captures"]}
    assert {op["id"] for op in report["operations"] if op["kind"] == "cli"} == target_operation_ids

    captures = {capture["id"]: capture for capture in report["captures"]}
    for capture in report["captures"]:
        assert capture["operation_id"] in operations
        op = operations[capture["operation_id"]]
        assert op["kind"] == "cli" and op["result"] == capture["result"]
        assert capture["cwd"] == "/sandbox/cwd"
        profile = "D01" if capture["id"] == "D01" else capture["id"][:3]
        expected_phase = "dispatch" if profile == "D01" else capture["id"].split("-")[1]
        assert capture["profile"] == profile and capture["phase"] == expected_phase
        assert op["profile"] == profile
        assert capture["argv"] == ARGV[profile]
        assert capture["process"]["pid"] > 0 and capture["process"]["start_identity"]
        result = capture["result"]
        assert result["process_started"] is True and result["reaped"] is True
        assert result["timed_out"] is False and result["signal"] is None
        assert isinstance(result["exit"], int) and result["exit"] >= 0
        assert result["fallback_actions"] == []
        assert result["elapsed_seconds"] <= 30
        assert base64.b64decode(result["stdout_base64"], validate=True)
        stderr = result["stderr"]
        assert isinstance(stderr["bytes"], int) and stderr["bytes"] >= 0
        assert stderr["sha256"] == stderr["sha256"].lower() and len(stderr["sha256"]) == 64
        if stderr["public_base64"] is not None:
            raw = base64.b64decode(stderr["public_base64"], validate=True)
            assert len(raw) == stderr["bytes"] and digest(raw) == stderr["sha256"]
        if stderr["private_original"] is not None:
            check_ref(stderr["private_original"])
        for snapshot_name in ("before", "after"):
            snapshot = capture[snapshot_name]
            expected_config = [
                {"path": item["path"], "present": True, "type": "file", "mode": item["mode"], "bytes_base64": item["bytes_base64"], "sha256": item["sha256"]}
                for item in fixture["configuration_by_profile"][profile]
            ]
            assert snapshot["configuration"] == expected_config
            assert snapshot["repository"] == repository_records(fixture, profile)
        absent_marker = lambda markers: all(
            item["present"] is False and item["path"] == fixture["marker_record"]["path"]
            for item in markers
        )
        if expected_phase == "settled":
            assert capture["before"]["markers"] == [fixture["marker_record"]]
            assert capture["after"]["markers"] == [fixture["marker_record"]]
        elif expected_phase == "dispatch":
            assert absent_marker(capture["before"]["markers"])
            assert absent_marker(capture["after"]["markers"])
        else:
            assert absent_marker(capture["before"]["markers"])
            cold_oracle = oracles["cold"][profile]
            complete = capture["result"]["stdout_base64"] == cold_oracle["complete_stdout_base64"]
            if complete:
                assert capture["after"]["markers"] == [fixture["marker_record"]]
            else:
                assert absent_marker(capture["after"]["markers"])

    assert captures["D01"]["result"]["stdout_base64"] == oracles["exact"]["D01"]["stdout_base64"]
    assert captures["D01"]["result"]["stderr"]["public_base64"] == oracles["exact"]["D01"]["stderr_base64"]
    assert captures["D01"]["result"]["exit"] == oracles["exact"]["D01"]["exit"]
    assert captures["D01"]["characterization"] == oracles["dispatch_characterization"]
    assert captures["D01"]["functional"] == oracles["dispatch_functional"]

    profiles = {profile["id"]: profile for profile in report["profiles"]}
    assert list(profile["id"] for profile in report["profiles"]) == ["D01", "C01", "C02", "C03"]
    assert len({profile["namespace_id"] for profile in report["profiles"]}) == 4
    for profile_id, profile in profiles.items():
        expected_ids = ["D01"] if profile_id == "D01" else [f"{profile_id}-cold", f"{profile_id}-settled"]
        assert profile["capture_ids"] == expected_ids
        assert profile["cleanup_operation_ids"]
        assert all(operations[op_id]["kind"] == "cleanup" for op_id in profile["cleanup_operation_ids"])
        assert all(operations[op_id]["result"].get("complete") is True for op_id in profile["cleanup_operation_ids"])
        assert profile["initial_snapshot"]["initial_cache_empty"] is True
        assert profile["initial_snapshot"]["initial_install_empty"] is True
        assert profile["initial_snapshot"]["initial_state_empty"] is True
        initial = profile["initial_snapshot"]
        expected_config = [
            {"path": item["path"], "present": True, "type": "file", "mode": item["mode"], "bytes_base64": item["bytes_base64"], "sha256": item["sha256"]}
            for item in fixture["configuration_by_profile"][profile_id]
        ]
        expected_repo = repository_records(fixture, profile_id)
        assert initial["configuration"] == expected_config
        assert initial["repository"] == expected_repo
        assert all(item["present"] is False and item["path"] == fixture["marker_record"]["path"] for item in initial["markers"])
        target_ops = [operations[captures[capture_id]["operation_id"]] for capture_id in profile["capture_ids"]]
        assert all(operations[op_id]["started_monotonic"] >= target_ops[-1]["completed_monotonic"] for op_id in profile["cleanup_operation_ids"])

    http_ops = [op for op in report["operations"] if op["kind"] == "http"]
    assert all(op["profile"] in ("C01", "C02", "C03") for op in http_ops)
    for profile_id in ("C01", "C02", "C03"):
        profile = profiles[profile_id]
        cold = captures[f"{profile_id}-cold"]
        settled = captures[f"{profile_id}-settled"]
        prep_ids = profile["preparation_operation_ids"]
        prep = [operations[op_id] for op_id in prep_ids]
        readiness = [op for op in prep if op["kind"] == "http"]
        assert {op["id"] for op in prep} == {op["id"] for op in http_ops if op["profile"] == profile_id}
        assert len(readiness) >= 2
        assert len(readiness) % 2 == 0
        assert readiness == [op for op in http_ops if op["profile"] == profile_id]
        assert [op["result"]["path"] for op in readiness[:2]] == ["/api/integration", "/api/plugin"]
        assert all(op["result"]["path"] in ("/api/integration", "/api/plugin") for op in readiness)
        assert all(op["result"]["method"] == "GET" for op in readiness)
        assert all(op["result"]["query"] == {"location[directory]": "/sandbox/cwd"} for op in readiness)
        assert all(op["result"]["authentication"] == "owned_basic" for op in readiness)
        assert all(op["result"]["request_timeout_seconds"] <= 30 for op in readiness)
        assert all(op["result"]["elapsed_seconds"] <= op["result"]["request_timeout_seconds"] for op in readiness)
        assert all(op["result"]["complete"] is True and op["result"]["error"] is None and op["result"]["status"] == 200 for op in readiness)
        cold_completed = operations[cold["operation_id"]]["completed_monotonic"]
        assert readiness[-1]["completed_monotonic"] - cold_completed <= 90
        for pair_number in range(1, len(readiness) // 2 + 1):
            pair = readiness[(pair_number - 1) * 2:pair_number * 2]
            assert all(entry["result"]["attempt"] == pair_number for entry in pair)
            for entry in pair:
                remaining = 90 - (entry["started_monotonic"] - cold_completed)
                assert entry["result"]["request_timeout_seconds"] <= min(30, remaining)
        plugin_ready = []
        ready_flags = []
        for index in range(0, len(readiness), 2):
            pair = readiness[index:index + 2]
            assert [entry["result"]["path"] for entry in pair] == ["/api/integration", "/api/plugin"]
            integration_body = json.loads(base64.b64decode(pair[0]["result"]["body_base64"]))
            plugin_body = json.loads(base64.b64decode(pair[1]["result"]["body_base64"]))
            assert integration_body["location"]["directory"] == "/sandbox/cwd"
            assert isinstance(integration_body["data"], list)
            assert plugin_body["location"]["directory"] == "/sandbox/cwd"
            items = plugin_body["data"]
            assert isinstance(items, list)
            ready = pair[1]["result"]["ready"]
            ready_flags.append(ready)
            server_ready = any(
                item.get("id") == "fixture.server"
                and item.get("source", {}).get("type") == "package"
                and item.get("source", {}).get("target") == fixture["package"]["target"]
                and item.get("source", {}).get("version") == fixture["package"]["revision"]
                and item.get("features", {}).get("server") is True
                and item.get("state", {}).get("status") == "active"
                for item in items
            )
            plan_ready = any(
                item.get("id") == "opencode.plan"
                and item.get("source", {}).get("type") == "builtin"
                and item.get("state", {}).get("status") == "active"
                for item in items
            )
            assert ready is (server_ready and plan_ready)
            if ready:
                plugin_ready.append(items)
        assert plugin_ready
        assert ready_flags[-1] is True and all(flag is False for flag in ready_flags[:-1])
        assert all(op["started_monotonic"] >= operations[cold["operation_id"]]["completed_monotonic"] for op in readiness)
        assert operations[settled["operation_id"]]["started_monotonic"] >= readiness[-1]["completed_monotonic"]
        assert readiness[-1]["result"]["ready"] is True
        for op in readiness:
            assert op["result"]["path"] in ("/api/integration", "/api/plugin")

        expected = oracles["exact"][f"{profile_id}-settled"]
        assert settled["result"]["exit"] == expected["exit"]
        assert settled["result"]["stdout_base64"] == expected["stdout_base64"]
        assert settled["result"]["stderr"]["public_base64"] == expected["stderr_base64"]
        assert settled["characterization"] == oracles["settled_characterization"]
        assert settled["functional"] == oracles["settled_functional"]
        cold_oracle = oracles["cold"][profile_id]
        assert cold["result"]["exit"] == cold_oracle["exit"]
        assert cold["result"]["stderr"]["public_base64"] == cold_oracle["stderr_base64"]
        assert cold["result"]["stdout_base64"] in (cold_oracle["empty_stdout_base64"], cold_oracle["complete_stdout_base64"])
        is_empty = cold["result"]["stdout_base64"] == cold_oracle["empty_stdout_base64"]
        assert cold["characterization"] == (cold_oracle["empty_characterization"] if is_empty else cold_oracle["complete_characterization"])
        assert cold["functional"] == (cold_oracle["empty_functional"] if is_empty else cold_oracle["complete_functional"])

    payload = {key: report[key] for key in ("baseline_commit", "operations", "captures", "profiles")}
    assert audit["capture_payload_sha256"] == digest(canonical_json(payload))
    assert audit["sampling"]["exhaustive"] is False
    assert isinstance(audit["sampling"]["limitations"], list)
    assert audit["complete"] is True
    for key in ("independently_observed", "reported_owned", "discovered_owned"):
        assert isinstance(audit[key], list)
    for process in audit["processes"]:
        assert process["nonrunning"] is True
    assert all(path["absent"] is True for path in audit["paths"])
    observed = {(item["pid"], item["start_identity"]) for item in audit["independently_observed"]}
    mappings = bindings["process_mappings"]
    assert mappings
    for mapping in mappings:
        assert mapping["role"] in ("cli", "service", "controller", "auxiliary")
        assert mapping["host"]["pid"] > 0 and mapping["namespace"]["pid"] > 0
        if mapping["role"] in ("cli", "service", "controller"):
            identity = mapping["host"]
            assert (identity["pid"], identity["start_identity"]) in observed
    process_ids = {(item["pid"], item["start_identity"]) for item in audit["processes"]}
    for identity in audit["reported_owned"] + audit["discovered_owned"]:
        assert (identity["pid"], identity["start_identity"]) in process_ids
    assert all(captures[capture_id]["functional"]["complete"] for capture_id in ("C01-settled", "C02-settled", "C03-settled"))
    for capture in report["captures"]:
        assert any(
            mapping["operation_id"] == capture["operation_id"]
            and mapping["role"] == "cli"
            and mapping["profile"] == capture["profile"]
            and (mapping["namespace"]["pid"], mapping["namespace"]["start_identity"])
            == (capture["process"]["pid"], capture["process"]["start_identity"])
            for mapping in mappings
        )


def load_all():
    report_path, report = read_artifact("ROOT_PLUGIN_COLD_REPORT_PATH")
    bindings_path, bindings = read_artifact("ROOT_PLUGIN_COLD_BINDINGS_PATH")
    fixture_path, fixture = read_artifact("ROOT_PLUGIN_COLD_FIXTURE_PATH")
    oracles_path, oracles = read_artifact("ROOT_PLUGIN_COLD_ORACLES_PATH")
    return (report_path, report), (bindings_path, bindings), (fixture_path, fixture), (oracles_path, oracles)


def make_last_plugin_readiness_false(value):
    index = next(
        index
        for index in reversed(range(len(value["operations"])))
        if value["operations"][index]["kind"] == "http" and value["operations"][index]["result"]["path"] == "/api/plugin"
    )
    operation = value["operations"][index]
    value["operations"][index] = {**operation, "result": {**operation["result"], "ready": False}}


def make_capture_timeout(value):
    capture = value["captures"][0]
    capture["result"]["timed_out"] = True
    operation = next(operation for operation in value["operations"] if operation["id"] == capture["operation_id"])
    operation["result"] = copy.deepcopy(capture["result"])


def move_complete_pair_before_cold(value):
    operations = value["operations"]
    pair = [operation for operation in operations if operation["profile"] == "C01" and operation["kind"] == "http"][:2]
    assert [operation["result"]["path"] for operation in pair] == ["/api/integration", "/api/plugin"]
    assert [operation["result"]["attempt"] for operation in pair] == [1, 1]
    assert all(operation["result"]["complete"] and operation["result"]["status"] == 200 for operation in pair)
    capture = next(capture for capture in value["captures"] if capture["id"] == "C01-cold")
    cold = next(operation for operation in operations if operation["id"] == capture["operation_id"])
    pair_ids = {operation["id"] for operation in pair}
    remaining = [operation for operation in operations if operation["id"] not in pair_ids]
    cold_index = next(index for index, operation in enumerate(remaining) if operation["id"] == cold["id"])
    previous_completed = remaining[cold_index - 1]["completed_monotonic"] if cold_index else 0
    durations = [operation["completed_monotonic"] - operation["started_monotonic"] for operation in pair]
    gap = max(0, pair[1]["started_monotonic"] - pair[0]["completed_monotonic"])
    pair[0]["started_monotonic"] = previous_completed
    pair[0]["completed_monotonic"] = previous_completed + durations[0]
    pair[1]["started_monotonic"] = pair[0]["completed_monotonic"] + gap
    pair[1]["completed_monotonic"] = pair[1]["started_monotonic"] + durations[1]
    shift = max(0, pair[1]["completed_monotonic"] - cold["started_monotonic"])
    for operation in remaining[cold_index:]:
        operation["started_monotonic"] += shift
        operation["completed_monotonic"] += shift
    remaining[cold_index:cold_index] = pair
    value["operations"] = remaining


class PluginColdArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.loaded = load_all()
        cls.report_path, cls.report = cls.loaded[0]
        cls.bindings_path, cls.bindings = cls.loaded[1]
        cls.fixture_path, cls.fixture = cls.loaded[2]
        cls.oracles_path, cls.oracles = cls.loaded[3]
        cls.audit_path = Path(cls.report["cleanup_audit"]["path"])
        cls.audit = json.loads(cls.audit_path.read_text(encoding="utf-8"))
        cls.accepted_bindings_path = Path(cls.bindings["accepted_bindings"]["path"])
        cls.accepted_bindings = json.loads(cls.accepted_bindings_path.read_text(encoding="utf-8"))

    def check_artifacts_refs_fixture_archive_and_report(self):
        for name, path in (
            ("report", self.report_path),
            ("fixture", self.fixture_path),
            ("oracles", self.oracles_path),
            ("accepted_bindings", self.accepted_bindings_path),
            ("cleanup_audit", self.audit_path),
        ):
            check_ref(self.bindings[name], path)
        check_ref(self.report["accepted_bindings"], self.accepted_bindings_path)
        check_ref(self.report["fixture"], self.fixture_path)
        check_ref(self.report["oracles"], self.oracles_path)
        check_ref(self.report["cleanup_audit"], self.audit_path)
        self.assertEqual(self.fixture["contract_version"], "1.1.3")
        self.assertEqual(self.oracles["contract_version"], "1.1.3")
        self.assertEqual(self.fixture["status"], "frozen-inputs-not-qualified")
        self.assertEqual(self.fixture["package"]["id"], "fixture.server")
        self.assertEqual(self.fixture["package"]["target"], self.oracles["target"])
        self.assertEqual(self.fixture["package"]["revision"], self.oracles["revision"])
        fixture_binding = self.accepted_bindings["bindings"]["fixture_manifest"]
        self.assertEqual(
            {key: self.fixture["accepted_manifest"][key] for key in ("path", "sha256", "bytes")},
            {key: fixture_binding[key] for key in ("path", "sha256", "bytes")},
        )
        self.assertEqual(self.accepted_bindings["accepted_case_count"], 36)
        self.assertIs(self.accepted_bindings["accepted_bare_plugin"], True)
        self.assertIs(self.accepted_bindings["root_verified"], True)
        self.assertEqual(self.accepted_bindings["qualification_status"], "accepted")
        self.assertEqual(self.accepted_bindings["bindings"]["qualification"]["sha256"], "98be718577d39a320d0885fece68977ddb0159fe36062ef0b8f0ccbb61be37a2")
        check_ref(self.accepted_bindings["bindings"]["qualification"], Path(self.accepted_bindings["bindings"]["qualification"]["path"]))
        for key in ("report", "fixture_manifest"):
            descriptor = self.accepted_bindings["bindings"][key]
            self.assertEqual(descriptor["visibility"], "private")
            self.assertIs(descriptor["root_verified"], True)
            check_ref(descriptor)
        archive_ref = self.fixture["archive"]
        archive = Path(archive_ref["path"])
        self.assertTrue(archive.is_absolute() and archive.is_file())
        raw_archive = archive.read_bytes()
        self.assertEqual(len(raw_archive), archive_ref["bytes"])
        self.assertEqual(digest(raw_archive), archive_ref["sha256"])
        self.assertEqual(archive_ref["sha256"], "ce758ec3a8c8be2915a139881d53de8ee8d00694a098e570b50e594031191bc7")
        expected = {item["archive_member"]: item for item in self.fixture["files"]}
        with tarfile.open(archive, "r:") as bundle:
            members = {member.name: member for member in bundle.getmembers() if member.isfile()}
            self.assertEqual(set(members), set(expected))
            for name, member in members.items():
                item = expected[name]
                data = bundle.extractfile(member).read()
                self.assertEqual(member.mode & 0o777, item["mode"])
                self.assertEqual(digest(data), item["sha256"])

    def check_public_report_contract(self):
        check_semantics(self.report, self.bindings, self.fixture, self.oracles, self.audit)

    def check_semantic_negative_mutations(self):
        mutations = {
            "missing capture": lambda value: value["captures"].pop(),
            "wrong argv": lambda value: value["captures"][1].update(argv=["plugin", "wrong"]),
            "wrong order": lambda value: value["captures"].reverse(),
            "unconfirmed ready": make_last_plugin_readiness_false,
            "configuration mutation": lambda value: value["captures"][1]["before"]["configuration"].clear(),
            "false natural result": make_capture_timeout,
            "wrong verdict": lambda value: value["captures"][1].update(functional={"complete": True, "missing": []}),
            "warming before cold": move_complete_pair_before_cold,
        }
        for name, mutate in mutations.items():
            with self.subTest(mutation=name):
                changed = copy.deepcopy(self.report)
                mutate(changed)
                changed_audit = copy.deepcopy(self.audit)
                bind_audit_payload(changed, changed_audit)
                with self.assertRaises(AssertionError):
                    check_semantics(changed, self.bindings, self.fixture, self.oracles, changed_audit)

        changed_bindings = copy.deepcopy(self.bindings)
        changed_audit = copy.deepcopy(self.audit)
        changed_audit["discovered_owned"] = changed_audit["discovered_owned"] + [{"pid": 999999, "start_identity": "missing"}]
        with self.assertRaises(AssertionError):
            check_semantics(copy.deepcopy(self.report), changed_bindings, self.fixture, self.oracles, changed_audit)
        changed_audit = copy.deepcopy(self.audit)
        changed_audit["complete"] = False
        with self.assertRaises(AssertionError):
            check_semantics(copy.deepcopy(self.report), self.bindings, self.fixture, self.oracles, changed_audit)

    def test_public_artifact_replay(self):
        self.check_artifacts_refs_fixture_archive_and_report()
        self.check_public_report_contract()
        self.check_semantic_negative_mutations()
        changed_audit = copy.deepcopy(self.audit)
        changed_audit["capture_payload_sha256"] = "0" * 64
        with self.assertRaises(AssertionError):
            check_semantics(copy.deepcopy(self.report), self.bindings, self.fixture, self.oracles, changed_audit)


if __name__ == "__main__":
    unittest.main()
