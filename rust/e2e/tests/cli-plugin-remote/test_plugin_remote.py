"""Public artifact replay checks for the M0.26 remote plugin captures."""

import base64
import copy
import hashlib
import json
import os
import tarfile
import tempfile
import unittest
from pathlib import Path


def _json_file(name):
    try:
        path = Path(os.environ[name])
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as error:
        raise _ValidationFailure("input", name, type(error).__name__) from None


def _json_path(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception as error:
        raise _ValidationFailure("input", "public JSON artifact", type(error).__name__) from None


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode()


def _decoded(record):
    value = record.get("bytes_base64")
    return None if value is None else base64.b64decode(value, validate=True)


def _assert_stream(test, actual, expected, label):
    test.assertEqual(actual.get("bytes"), expected.get("bytes"), f"{label}: stream length")
    test.assertEqual(actual.get("sha256"), expected.get("sha256"), f"{label}: stream hash")
    test.assertEqual(actual.get("public_base64"), expected.get("public_base64"), f"{label}: public stream")
    test.assertEqual(actual.get("private_original"), expected.get("private_original"), f"{label}: private descriptor")
    test.assertTrue(actual.get("root_verified"), f"{label}: stream oracle is not verified")


def _file_map(files):
    return {record["path"]: record for record in files}


def _expected_file(source, path=None, mode=None):
    return {
        "path": source.get("path") if path is None else path,
        "present": source["present"],
        "type": source["type"],
        "mode": source["mode"] if mode is None else mode,
        "bytes_base64": source.get("bytes_base64"),
        "sha256": source.get("sha256"),
    }


def _assert_file_set(test, actual, expected, label):
    test.assertEqual(_file_map(actual), _file_map(expected), f"{label}: file records")




class _ValidationFailure(AssertionError):
    def __init__(self, case, predicate, value=None):
        if isinstance(value, bytes):
            raw = value
        else:
            try:
                raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
            except (TypeError, ValueError):
                raw = b""
        digest = hashlib.sha256(raw).hexdigest()
        super().__init__(f"case={case} predicate={predicate} sha256={digest} length={len(raw)}")


class _Checks:
    def fail(self, message, value=None):
        label = str(message)
        case, separator, predicate = label.partition(": ")
        if not separator:
            predicate = case
            case = "artifact"
        if "/" in case or "\\" in case:
            case = "artifact"
        raise _ValidationFailure(case, predicate, value)

    def assertEqual(self, actual, expected, message="equality"):
        if actual != expected:
            self.fail(message, actual)

    def assertNotEqual(self, actual, expected, message="inequality"):
        if actual == expected:
            self.fail(message, actual)

    def assertTrue(self, value, message="truth"):
        if not value:
            self.fail(message, value)

    def assertFalse(self, value, message="falsehood"):
        if value:
            self.fail(message, value)

    def assertIn(self, member, container, message="membership"):
        if member not in container:
            self.fail(message, member)

    def assertLessEqual(self, left, right, message="ordering"):
        if left > right:
            self.fail(message, left)

    def assertIsNone(self, value, message="is-none"):
        if value is not None:
            self.fail(message, value)

    def assertIsNotNone(self, value, message="is-not-none"):
        if value is None:
            self.fail(message, value)

    def assertIsInstance(self, value, expected_type, message="instance"):
        if not isinstance(value, expected_type):
            self.fail(message, value)


def validate_model(report, bindings, fixture, oracles, audit, input_paths):
    check = _Checks()
    try:
        report_path = Path(bindings["report"]["path"])
        fixture_path = Path(bindings["fixture"]["path"])
        oracles_path = Path(bindings["oracles"]["path"])
        accepted_path = Path(bindings["accepted_bindings"]["path"])
        audit_path = Path(bindings["cleanup_audit"]["path"])
        for key, path in (
            ("report", report_path),
            ("fixture", fixture_path),
            ("oracles", oracles_path),
            ("accepted_bindings", accepted_path),
            ("cleanup_audit", audit_path),
        ):
            check.assertEqual(str(path), str(Path(input_paths[key])), f"{key}: declared input path")
        bindings_path = Path(input_paths["bindings"])
        check.assertEqual(json.loads(bindings_path.read_text(encoding="utf-8")), bindings, "bindings: model bytes")
        accepted = json.loads(accepted_path.read_text(encoding="utf-8"))
        evidence_dir = report_path.parent
        common_umask = json.loads((evidence_dir / "umask-common-launcher.json").read_text(encoding="utf-8"))
        direct_umask = json.loads((evidence_dir / "umask-R-direct.json").read_text(encoding="utf-8"))
        for path, model, label in (
            (report_path, report, "report"),
            (fixture_path, fixture, "fixture"),
            (oracles_path, oracles, "oracles"),
            (audit_path, audit, "cleanup audit"),
        ):
            raw = path.read_bytes()
            check.assertEqual(json.loads(raw), model, f"{label}: model bytes")
        for name, path, ref_value in (
            ("report", report_path, bindings["report"]),
            ("fixture", fixture_path, bindings["fixture"]),
            ("oracles", oracles_path, bindings["oracles"]),
            ("accepted bindings", accepted_path, bindings["accepted_bindings"]),
            ("cleanup audit", audit_path, bindings["cleanup_audit"]),
        ):
            raw = path.read_bytes()
            check.assertEqual(ref_value["path"], str(path), f"{name}: bound path")
            check.assertEqual(ref_value["bytes"], len(raw), f"{name}: bound length")
            check.assertEqual(ref_value["sha256"], _sha(raw), f"{name}: bound hash")
        check.assertEqual(report["accepted_bindings"], bindings["accepted_bindings"])
        check.assertEqual(report["fixture"], bindings["fixture"])
        check.assertEqual(report["oracles"], bindings["oracles"])
        check.assertEqual(report["cleanup_audit"], bindings["cleanup_audit"])
        check.assertEqual(report["task"], "M0.26")
        check.assertEqual(report["contract_version"], "1.0.2")
        check.assertEqual(report["status"], "complete")
        check.assertEqual(accepted["task"], "M0.26")
        check.assertEqual(accepted["accepted_cases_reused"], 36)
        check.assertEqual(accepted["cold_captures_reused"], 7)

        # Validate opaque archive integrity and member bytes/modes only.
        archive = fixture["archive"]
        archive_path = Path(archive["path"])
        archive_bytes = archive_path.read_bytes()
        check.assertEqual(len(archive_bytes), archive["bytes"], "fixture archive length")
        check.assertEqual(_sha(archive_bytes), archive["sha256"], "fixture archive hash")
        with tarfile.open(archive_path, "r:") as tar:
            members = {entry.name: entry for entry in tar.getmembers() if entry.isfile()}
            for record in fixture["files"]:
                member = record["archive_member"]
                check.assertIn(member, members, f"fixture archive member {member}")
                payload = tar.extractfile(members[member]).read()
                check.assertEqual(len(payload), record["bytes"], f"fixture member length {member}")
                check.assertEqual(_sha(payload), record["sha256"], f"fixture member hash {member}")
                check.assertEqual(members[member].mode & 0o777, record["mode"], f"fixture member mode {member}")
                if "bytes_base64" in record:
                    check.assertEqual(payload, base64.b64decode(record["bytes_base64"], validate=True), f"fixture member bytes {member}")
        for profile in ("R", "G"):
            for version in ("A", "B"):
                package = fixture["packages"][profile][version]
                for file_record in package["files"]:
                    payload = base64.b64decode(file_record["bytes_base64"], validate=True)
                    check.assertEqual(len(payload), file_record["bytes"], f"{profile}{version} package length {file_record['path']}")
                    check.assertEqual(_sha(payload), file_record["sha256"], f"{profile}{version} package hash {file_record['path']}")
                    check.assertEqual(members[file_record["archive_member"]].mode & 0o777, file_record["mode"])
        check.assertEqual(common_umask["umask"], 0o077, "inherited common launcher umask")
        check.assertTrue(direct_umask["samples"], "direct R umask observations present")
        check.assertTrue(all(sample["umask"] == 0o077 for sample in direct_umask["samples"]), "direct R umask samples")
        mandatory_r_hosts = {
            (mapping["host"]["pid"], mapping["host"]["start_identity"])
            for mapping in bindings["process_mappings"]
            if mapping["profile"] == "R" and mapping["role"] in ("controller", "endpoint", "service", "cli")
        }
        direct_r_hosts = {(sample["pid"], sample["start_identity"]) for sample in direct_umask["samples"]}
        check.assertTrue(direct_r_hosts <= mandatory_r_hosts, "direct R umask samples match mandatory host generations")

        # Audit payload is acyclic and covers exactly the public captured evidence.
        payload = {key: report[key] for key in ("baseline_commit", "operations", "captures", "profiles", "transport_requests", "transitions")}
        check.assertEqual(audit["capture_payload_sha256"], _sha(_canonical(payload)), "cleanup audit payload binding")
        check.assertTrue(audit["complete"], "cleanup audit completion")
        check.assertFalse(audit["sampling"]["exhaustive"], "cleanup sampling declaration")
        check.assertTrue(all(isinstance(path["path"], str) and path["path"] and path["absent"] for path in audit["paths"]), "cleanup path absence")
        process_generations = {(item["pid"], item["start_identity"]) for item in audit["processes"]}
        independently_observed = {(item["pid"], item["start_identity"]) for item in audit["independently_observed"]}
        check.assertTrue(independently_observed)
        check.assertTrue(all(item["nonrunning"] for item in audit["processes"]), "cleanup process generations")
        check.assertTrue(independently_observed <= process_generations, "independently observed cleanup generations")
        reported_generations = {(item["pid"], item["start_identity"]) for item in audit["reported_owned"]}
        discovered_generations = {(item["pid"], item["start_identity"]) for item in audit["discovered_owned"]}
        check.assertTrue(reported_generations <= process_generations, "reported owned cleanup generations")
        check.assertTrue(discovered_generations <= process_generations, "discovered owned cleanup generations")
        check.assertTrue(audit["listeners_absent_by_namespace_teardown"], "namespace teardown removes listeners")
        check.assertFalse(audit["remaining_namespace_processes"], "no remaining namespace processes")
        check.assertEqual(len(audit["network_namespaces"]), 2, "both profile network namespaces audited")
        for mapping in bindings["process_mappings"]:
            if mapping["role"] in ("cli", "service", "controller", "endpoint"):
                host = mapping["host"]
                check.assertIn((host["pid"], host["start_identity"]), independently_observed, "mandatory host generation observation")
                namespace = mapping["namespace"]
                check.assertNotEqual((host["pid"], host["start_identity"]), (namespace["pid"], namespace["start_identity"]), "host/namespace identity distinction")

        # Corpus and captures must retain the exact twenty commands and order.
        corpus = fixture["corpus"]
        expected_order = [entry["id"] for entry in corpus]
        check.assertEqual(expected_order, oracles["capture_order"], "oracle capture order")
        check.assertEqual(len(expected_order), 20, "public target capture corpus size")
        check.assertEqual(len(expected_order), len(set(expected_order)), "unique target capture IDs")
        check.assertEqual([capture["id"] for capture in report["captures"]], expected_order, "captured target order")
        capture_by_id = {capture["id"]: capture for capture in report["captures"]}
        operation_by_id = {operation["id"]: operation for operation in report["operations"]}
        check.assertEqual(len(capture_by_id), 20, "unique target capture IDs")
        check.assertEqual(len(operation_by_id), len(report["operations"]), "unique operation IDs")
        for entry in corpus:
            capture_id = entry["id"]
            capture = capture_by_id[capture_id]
            oracle = oracles["exact"][capture_id]
            check.assertEqual(capture["profile"], entry["profile"], f"{capture_id}: profile")
            check.assertEqual(capture["argv"], entry["argv"], f"{capture_id}: literal argv")
            check.assertEqual(capture["cwd"], "/sandbox/cwd", f"{capture_id}: cwd")
            check.assertEqual(capture["result"]["complete_argv"], fixture["source_runtime"]["command_prefix"] + entry["argv"], f"{capture_id}: complete argv")
            result = capture["result"]
            check.assertTrue(result["process_started"], f"{capture_id}: natural process start")
            check.assertTrue(result["reaped"], f"{capture_id}: process reaped")
            check.assertFalse(result["timed_out"], f"{capture_id}: natural process completion")
            check.assertIsNone(result["signal"], f"{capture_id}: natural exit")
            check.assertLessEqual(result["elapsed_seconds"], 180, f"{capture_id}: CLI duration")
            check.assertEqual(result["fallback_actions"], [], f"{capture_id}: no fallback action")
            check.assertEqual(result["exit"], oracle["exit"], f"{capture_id}: exit oracle")
            _assert_stream(check, result["stdout"], oracle["stdout"], f"{capture_id}: stdout")
            _assert_stream(check, result["stderr"], oracle["stderr"], f"{capture_id}: stderr")
            operation = operation_by_id[capture["operation_id"]]
            check.assertEqual(operation["kind"], "cli", f"{capture_id}: operation kind")
            check.assertEqual(operation["profile"], entry["profile"], f"{capture_id}: operation profile")
            check.assertEqual(operation["result"], result, f"{capture_id}: operation result")
            check.assertEqual(capture["process"], next(m["namespace"] for m in bindings["process_mappings"] if m["operation_id"] == capture_id), f"{capture_id}: process mapping")
            if capture_id.endswith("08"):
                check.assertEqual(result["exit"], 1, f"{capture_id}: missing target exit")
                check.assertEqual(result["stdout"]["bytes"], 0, f"{capture_id}: missing target stdout")
                check.assertIsNone(result["stderr"]["public_base64"], f"{capture_id}: private error stream remains opaque")
                check.assertIsNotNone(result["stderr"]["private_original"], f"{capture_id}: private error descriptor")
            if capture_id.endswith(("06", "07")):
                check.assertEqual(result["exit"], 0, f"{capture_id}: controlled unavailable endpoint is successful CLI check")
                check.assertEqual(result["stderr"]["bytes"], 0, f"{capture_id}: controlled failure stderr")

        # Each profile follows the independently frozen after-checkpoint state.
        profiles = {profile["id"]: profile for profile in report["profiles"]}
        check.assertEqual(set(profiles), {"R", "G"}, "isolated profile set")
        check.assertNotEqual(profiles["R"]["namespace_id"], profiles["G"]["namespace_id"], "profile namespace isolation")
        for profile_id in ("R", "G"):
            profile = profiles[profile_id]
            check.assertEqual(profile["capture_ids"], [f"{profile_id}{i:02}" for i in range(1, 11)], f"{profile_id}: profile capture sequence")
            initial = profile["initial_snapshot"]
            for flag in ("initial_cache_empty", "initial_install_empty", "initial_state_empty"):
                check.assertTrue(initial[flag], f"{profile_id}: {flag}")
            check.assertEqual(len(initial["installed"]), 1, f"{profile_id}: initial target record")
            initial_install = initial["installed"][0]
            check.assertEqual(initial_install["target"], fixture["targets"][profile_id], f"{profile_id}: initial target identity")
            check.assertIsNone(initial_install["version"], f"{profile_id}: initial resolved version")
            check.assertIsNone(initial_install["package_version"], f"{profile_id}: initial package version")
            check.assertIsNone(initial_install["active_generation_path"], f"{profile_id}: initial active generation")
            check.assertEqual(initial_install["files"], [], f"{profile_id}: initial target files")
            check.assertEqual(initial["configuration"], fixture["configuration_templates"], f"{profile_id}: initial configuration templates")
            for index in range(1, 11):
                capture_id = f"{profile_id}{index:02}"
                capture = capture_by_id[capture_id]
                phase = oracles["profiles"][profile_id]["phases"][capture_id]
                snapshot = capture["after"]
                if index == 1:
                    check.assertEqual(capture["before"]["configuration"], initial["configuration"], f"{capture_id}: fresh configuration")
                    check.assertEqual(capture["before"]["installed"], initial["installed"], f"{capture_id}: fresh installation state")
                    check.assertEqual(capture["before"]["sentinel_files"], initial["sentinel_files"], f"{capture_id}: fresh sentinel state")
                installed = snapshot["installed"]
                if index == 1:
                    check.assertEqual(len(installed), 1, f"{capture_id}: installed target")
                else:
                    check.assertEqual(len(installed), 1, f"{capture_id}: retained installed target")
                actual_install = installed[0]
                check.assertEqual(actual_install["target"], oracles["profiles"][profile_id]["target"], f"{capture_id}: installed target")
                check.assertEqual(actual_install["version"], phase["installed_version"], f"{capture_id}: resolved version/ref")
                check.assertEqual(actual_install["package_version"], phase["installed_package_version"], f"{capture_id}: package version")
                check.assertEqual(actual_install["version"], oracles["profiles"][profile_id]["source_versions"]["A" if index <= 3 else "B"], f"{capture_id}: current source version")
                installed_phase_files = []
                if phase["installed_version"] is not None:
                    chosen = next(v for v in ("A", "B") if fixture["packages"][profile_id][v]["resolved_version"] == phase["installed_version"])
                    for item in fixture["packages"][profile_id][chosen]["files"]:
                        installed_phase_files.append({key: item[key] for key in ("path", "present", "type", "bytes_base64", "sha256")} | {"mode": item["mode"] & ~0o077})
                check.assertEqual(phase["installed_files"], installed_phase_files, f"{capture_id}: oracle package bytes and projected mode")
                _assert_file_set(check, actual_install["files"], phase["installed_files"], f"{capture_id}: installed files")
                expected_marker = phase["marker"]
                check.assertEqual(_file_map(snapshot["markers"]).get(expected_marker["path"]), expected_marker, f"{capture_id}: remote setup marker")
                _assert_file_set(check, snapshot["sentinel_files"], phase["sentinel_files"], f"{capture_id}: sentinel file preservation")
                check.assertEqual(_file_map(snapshot["markers"]).get(phase["sentinel_marker"]["path"]), phase["sentinel_marker"], f"{capture_id}: sentinel marker preservation")
                config = _file_map(snapshot["configuration"])
                opencode_config = config.get("/sandbox/config/opencode.json")
                exact = phase["configuration_exact"]
                check.assertIsNotNone(opencode_config, f"{capture_id}: opencode configuration")
                check.assertEqual(opencode_config["bytes_base64"], exact["public_base64"], f"{capture_id}: configured entries bytes")
                check.assertEqual(opencode_config["sha256"], exact["sha256"], f"{capture_id}: configured entries hash")
                check.assertEqual(opencode_config["mode"], 0o600, f"{capture_id}: configuration mode")
                for template in fixture["configuration_templates"]:
                    if template["path"] != "/sandbox/config/opencode.json":
                        check.assertEqual(config.get(template["path"]), template, f"{capture_id}: unchanged configuration template")
                check.assertEqual(phase["inventory"]["expectation"], "remote_absent" if index >= 9 else "remote_active", f"{capture_id}: phase inventory expectation")
                if index < 9:
                    check.assertEqual(actual_install["version"], phase["inventory"]["remote_version"], f"{capture_id}: active inventory resolved version")
                if index >= 9:
                    check.assertEqual(actual_install["version"], oracles["profiles"][profile_id]["source_versions"]["B"], f"{capture_id}: removed plugin cache retained at B")
                if phase["preservation_from"]:
                    prior = capture_by_id[phase["preservation_from"]]["after"]
                    check.assertEqual(snapshot["configuration"], prior["configuration"], f"{capture_id}: configuration preservation")
                if index < 10:
                    check.assertEqual(capture_by_id[f"{profile_id}{index + 1:02}"]["before"], snapshot, f"{capture_id}: snapshot continuity")

        # All records are ordered, linked and bounded; no unsaved retry or external request.
        timeline = []
        for operation in report["operations"]:
            check.assertLessEqual(operation["started_monotonic"], operation["completed_monotonic"], f"{operation['id']}: operation chronology")
            timeline.append((operation["started_monotonic"], operation["completed_monotonic"], operation["id"]))
        check.assertEqual(timeline, sorted(timeline), "global operation chronology")
        transport_by_id = {request["id"]: request for request in report["transport_requests"]}
        check.assertEqual(len(transport_by_id), len(report["transport_requests"]), "unique transport observation IDs")
        operation_transport_refs = []
        for operation in report["operations"]:
            if operation["kind"] == "transport_request":
                ref = operation["result"].get("transport_request_id")
                check.assertIn(ref, transport_by_id, f"{operation['id']}: transport receipt link")
                operation_transport_refs.append(ref)
        check.assertEqual(len(operation_transport_refs), len(set(operation_transport_refs)), "unique transport receipt references")
        check.assertEqual(set(operation_transport_refs), set(transport_by_id), "all transport records linked")
        rules = oracles["transport_rules"]
        archive_files = {record["archive_member"]: record for record in fixture["files"]}
        for request in report["transport_requests"]:
            check.assertEqual(request["protocol"], "http", f"{request['id']}: HTTP transport")
            check.assertIsNotNone(request["method"], f"{request['id']}: actual HTTP method")
            check.assertIsNotNone(request["status"], f"{request['id']}: actual HTTP status")
            check.assertLessEqual(request["started_monotonic"], request["completed_monotonic"], f"{request['id']}: request chronology")
            body = base64.b64decode(request["response_base64"], validate=True)
            check.assertEqual(len(body), request["response_bytes"], f"{request['id']}: transport response length")
            check.assertEqual(_sha(body), request["response_sha256"], f"{request['id']}: transport response hash")
            check.assertTrue(request["complete"], f"{request['id']}: complete transport response")
            check.assertIsNone(request["error"], f"{request['id']}: transport response error")
            if request["profile"] == "R":
                missing_name = fixture["missing_targets"]["R"].split("@", 1)[0]
                known_paths = {fixture["routes"]["registry_package"], f"/{missing_name}"}
                known_paths.update(fixture["routes"]["registry_tarball"].replace("VERSION", version) for version in ("1.0.0", "1.1.0"))
                check.assertIn(request["path"], known_paths, f"{request['id']}: registry request route")
            else:
                missing_path = "/" + fixture["missing_targets"]["G"].split("#", 1)[0].rsplit("/", 1)[-1]
                check.assertTrue(request["path"].startswith((fixture["routes"]["git_prefix"], missing_path)), f"{request['id']}: Git request route")
            capture_id = request.get("capture_id")
            if request.get("capture_id"):
                capture = capture_by_id[request["capture_id"]]
                cli_operation = operation_by_id[capture["operation_id"]]
                check.assertLessEqual(cli_operation["started_monotonic"], request["started_monotonic"], f"{request['id']}: capture interval start")
                check.assertLessEqual(request["completed_monotonic"], cli_operation["completed_monotonic"], f"{request['id']}: capture interval end")
            else:
                activation_id = request.get("activation_operation_id")
                check.assertIn(activation_id, operation_by_id, f"{request['id']}: activation operation link")
                activation = operation_by_id[activation_id]
                check.assertEqual(activation["kind"], "http", f"{request['id']}: activation operation kind")
                check.assertLessEqual(activation["started_monotonic"], request["started_monotonic"], f"{request['id']}: activation interval start")
                check.assertLessEqual(request["completed_monotonic"], activation["completed_monotonic"], f"{request['id']}: activation interval end")
                capture_id = activation["result"]["capture_id"]
            unavailable = capture_id.endswith(("06", "07"))
            missing = capture_id.endswith("08")
            capture_number = int(capture_id[-2:])
            check.assertEqual(request["phase"], "A" if capture_number <= 2 else "B", f"{request['id']}: fixture phase at capture")
            allowed_optional_404 = (request["profile"], request["path"], request.get("query", "")) in {tuple(item) for item in rules["healthy_git_optional_404"]}
            expected_status = 503 if unavailable else 404 if missing else 200
            check.assertTrue(request["status"] == expected_status or (request["status"] == 404 and allowed_optional_404), f"{request['id']}: route status for capture phase")
            if request["status"] == 200 and request["profile"] == "R":
                metadata = fixture["registry_metadata"].get(request["phase"])
                if request["path"] == fixture["routes"]["registry_package"]:
                    check.assertIsNotNone(metadata, f"{request['id']}: metadata phase")
                    check.assertEqual((request["response_bytes"], request["response_sha256"]), (metadata["bytes"], metadata["sha256"]), f"{request['id']}: frozen registry metadata")
                else:
                    tarballs = [fixture["packages"]["R"][version]["tarball"] for version in ("A", "B")]
                    expected_tarball = next((item for item in tarballs if item["bytes"] == request["response_bytes"] and item["sha256"] == request["response_sha256"]), None)
                    check.assertIsNotNone(expected_tarball, f"{request['id']}: frozen registry tarball")
            if request["status"] == 200 and request["profile"] == "G":
                member_name = "git" + request["path"]
                record = archive_files.get(member_name)
                check.assertIsNotNone(record, f"{request['id']}: frozen Git route member")
                with tarfile.open(archive_path, "r:") as tar:
                    expected_body = tar.extractfile(members[member_name]).read()
                    if request["path"] == "/plugin.git/info/refs" and request["phase"] == "B":
                        expected_body = expected_body.replace(
                            fixture["git_transition"]["from"].encode(),
                            fixture["git_transition"]["to"].encode(),
                        )
                    fetched = base64.b64decode(request["response_base64"], validate=True)
                    check.assertEqual((request["response_bytes"], request["response_sha256"]), (len(expected_body), _sha(expected_body)), f"{request['id']}: frozen Git response receipt")
                    check.assertEqual(fetched, expected_body, f"{request['id']}: frozen Git response bytes")
        for capture_id, requirement in {**rules["failure_phases"], **rules["missing_phases"]}.items():
            status = requirement["required_status"]
            matching = [request for request in report["transport_requests"] if request.get("capture_id") == capture_id]
            check.assertTrue(any(request["status"] == status for request in matching), f"{capture_id}: required transport status {status}")
        for request in report["transport_requests"]:
            if request["status"] == 404:
                allowed = (request["profile"], request["path"], request.get("query", "")) in {tuple(item) for item in rules["healthy_git_optional_404"]}
                check.assertTrue(allowed or request.get("capture_id", "").endswith("08"), f"{request['id']}: unexpected HTTP 404")
        initial_r = [r for r in report["transport_requests"] if r.get("capture_id") == "R01"]
        check.assertTrue(any(r["path"] == rules["initial_install"]["R"]["metadata_path"] for r in initial_r), "R01 remote registry metadata fetch")
        check.assertTrue(any(r["path"] == rules["initial_install"]["R"]["tarball_path"] for r in initial_r), "R01 remote package tarball fetch")
        metadata_request = next(r for r in initial_r if r["path"] == rules["initial_install"]["R"]["metadata_path"])
        tarball_request = next(r for r in initial_r if r["path"] == rules["initial_install"]["R"]["tarball_path"])
        metadata_ref = fixture["registry_metadata"]["A"]
        tarball_ref = fixture["packages"]["R"]["A"]["tarball"]
        check.assertEqual(metadata_request["method"], "GET", "R01 registry metadata method")
        check.assertEqual(metadata_request["status"], 200, "R01 registry metadata status")
        check.assertEqual((metadata_request["response_bytes"], metadata_request["response_sha256"]), (metadata_ref["bytes"], metadata_ref["sha256"]), "R01 registry metadata bytes")
        check.assertEqual(tarball_request["method"], "GET", "R01 package tarball method")
        check.assertEqual(tarball_request["status"], 200, "R01 package tarball status")
        check.assertEqual((tarball_request["response_bytes"], tarball_request["response_sha256"]), (tarball_ref["bytes"], tarball_ref["sha256"]), "R01 package tarball bytes")
        initial_g = [r for r in report["transport_requests"] if r.get("capture_id") == "G01"]
        check.assertTrue(any(r["method"] == "GET" and r["path"].startswith(rules["initial_install"]["G"]["object_prefix"]) and r["response_bytes"] > 0 for r in initial_g), "G01 remote Git object fetch")
        with tarfile.open(archive_path, "r:") as tar:
            for request in initial_g:
                if not request["path"].startswith(rules["initial_install"]["G"]["object_prefix"]):
                    continue
                member_name = "git" + request["path"]
                check.assertIn(member_name, members, f"{request['id']}: fetched Git object is in frozen repository")
                check.assertEqual(base64.b64decode(request["response_base64"], validate=True), tar.extractfile(members[member_name]).read(), f"{request['id']}: fetched Git object bytes")

        # Readiness operations expose the expected public HTTP envelopes and inventory.
        http_operations = [operation for operation in report["operations"] if operation["kind"] == "http"]
        check.assertEqual(len({operation["id"] for operation in http_operations}), len(http_operations), "unique HTTP operation IDs")
        http_by_id = {operation["id"]: operation for operation in http_operations}
        for operation in http_operations:
            result = operation["result"]
            check.assertIn(result["purpose"], ("readiness", "removal-reload"), f"{operation['id']}: declared HTTP purpose")
            check.assertEqual(result["authentication"], "owned_basic", f"{operation['id']}: authenticated HTTP")
            check.assertEqual(result["query"], {"location[directory]": "/sandbox/cwd"}, f"{operation['id']}: encoded location query")
            check.assertTrue(result["complete"], f"{operation['id']}: complete HTTP response")
            check.assertIsNone(result["error"], f"{operation['id']}: HTTP response error")
            check.assertLessEqual(result["elapsed_seconds"], result["request_timeout_seconds"], f"{operation['id']}: request timeout bound")
            check.assertLessEqual(result["request_timeout_seconds"], 30, f"{operation['id']}: maximum request timeout")
        for capture_id, capture in capture_by_id.items():
            ops = [op for op in http_operations if op["result"].get("capture_id") == capture_id]
            reloads = [op for op in ops if op["result"].get("purpose") == "removal-reload"]
            checkpoint_start = min(operation["started_monotonic"] for operation in ops)
            cli_operation = operation_by_id[capture["operation_id"]]
            check.assertLessEqual(cli_operation["completed_monotonic"], checkpoint_start, f"{capture_id}: CLI precedes readiness checkpoint")
            plugin_ready_by_attempt = {}
            for operation in ops:
                remaining = max(0, 90 - (operation["started_monotonic"] - checkpoint_start))
                check.assertLessEqual(operation["result"]["request_timeout_seconds"], min(30, remaining), f"{operation['id']}: checkpoint timeout bound")
            if capture_id.endswith("09"):
                check.assertEqual(len(reloads), 1, f"{capture_id}: removal reload")
                check.assertEqual(reloads[0]["result"]["method"], "POST", f"{capture_id}: reload method")
                check.assertEqual(reloads[0]["result"]["path"], "/api/location/reload", f"{capture_id}: reload path")
                check.assertEqual(reloads[0]["result"]["status"], 204, f"{capture_id}: reload status")
            readiness = [op for op in ops if op["result"].get("purpose") == "readiness"]
            check.assertTrue(readiness, f"{capture_id}: readiness checkpoint")
            if reloads:
                check.assertLessEqual(reloads[0]["completed_monotonic"], min(op["started_monotonic"] for op in readiness), f"{capture_id}: reload precedes readiness")
            ordered_attempts = []
            for operation in readiness:
                result = operation["result"]
                check.assertEqual(result["method"], "GET", f"{operation['id']}: readiness method")
                check.assertIn(result["path"], ("/api/integration", "/api/plugin"), f"{operation['id']}: readiness path")
                check.assertEqual(result["status"], 200, f"{operation['id']}: readiness status")
                check.assertLessEqual(result["request_timeout_seconds"], max(0, 90 - (operation["started_monotonic"] - checkpoint_start)), f"{operation['id']}: timeout uses remaining checkpoint budget")
                ordered_attempts.append((result["attempt"], result["path"]))
                if result["path"] == "/api/integration":
                    envelope = json.loads(base64.b64decode(result["body_base64"], validate=True))
                    check.assertEqual(envelope["location"]["directory"], "/sandbox/cwd", f"{operation['id']}: integration location")
                    check.assertIsInstance(envelope["data"], list, f"{operation['id']}: integration data")
                else:
                    envelope = json.loads(base64.b64decode(result["body_base64"], validate=True))
                    check.assertEqual(envelope["location"]["directory"], "/sandbox/cwd", f"{operation['id']}: plugin location")
                    entries = envelope["data"]
                    check.assertIsInstance(entries, list, f"{operation['id']}: plugin data")
                    active = [entry for entry in entries if entry.get("state", {}).get("status") == "active"]
                    capture_index = int(capture_id[-2:])
                    expected_remote = capture_index < 9
                    phase = oracles["profiles"][capture["profile"]]["phases"][capture_id]
                    plan_entries = [entry for entry in active if entry.get("id") == "opencode.plan"]
                    sentinel_entries = [entry for entry in active if entry.get("id") == fixture["sentinel"]["id"]]
                    remote_candidates = [
                        entry
                        for entry in entries
                        if entry.get("id") == oracles["profiles"][capture["profile"]]["plugin_id"]
                        or entry.get("source", {}).get("target") == oracles["profiles"][capture["profile"]]["target"]
                    ]
                    remote_entries = [entry for entry in remote_candidates if entry.get("state", {}).get("status") == "active"]
                    plan_ready = any(entry.get("source", {}).get("type") == "builtin" for entry in plan_entries)
                    sentinel_ready = any(entry.get("source", {}).get("type") == "local" and entry.get("source", {}).get("path") == fixture["sentinel"]["source"]["path"] for entry in sentinel_entries)
                    remote_ready = not remote_candidates
                    if expected_remote:
                        remote_ready = any(
                            entry.get("source", {}).get("target") == oracles["profiles"][capture["profile"]]["target"]
                            and entry.get("source", {}).get("version") == phase["inventory"]["remote_version"]
                            and entry.get("features", {}).get("server") is True
                            for entry in remote_entries
                        )
                    ready_expected = plan_ready and sentinel_ready and remote_ready
                    check.assertEqual(result["ready"], ready_expected, f"{operation['id']}: readiness predicate")
                    plugin_ready_by_attempt[result["attempt"]] = result["ready"]
                    if result["ready"]:
                        check.assertEqual(len(plan_entries), 1, f"{operation['id']}: unique active plan")
                        check.assertEqual(len(sentinel_entries), 1, f"{operation['id']}: unique active sentinel")
                        check.assertEqual(len(remote_entries), 1 if expected_remote else 0, f"{operation['id']}: remote inventory selection")
            checkpoint_ops = ops
            check.assertLessEqual(sum(op["result"]["elapsed_seconds"] for op in checkpoint_ops), 90, f"{capture_id}: checkpoint request time")
            check.assertLessEqual(max(op["completed_monotonic"] for op in checkpoint_ops) - min(op["started_monotonic"] for op in checkpoint_ops), 90, f"{capture_id}: checkpoint wall budget")
            check.assertTrue(ordered_attempts, f"{capture_id}: readiness attempt records")
            attempts = sorted({item[0] for item in ordered_attempts})
            expected_attempt_order = [(attempt, path) for attempt in attempts for path in ("/api/integration", "/api/plugin")]
            check.assertEqual(ordered_attempts, expected_attempt_order, f"{capture_id}: ordered readiness pairs")
            for number, attempt in enumerate(attempts, 1):
                check.assertEqual([path for value, path in ordered_attempts if value == attempt], ["/api/integration", "/api/plugin"], f"{capture_id}: complete readiness pair {attempt}")
                check.assertEqual(attempt, number, f"{capture_id}: consecutive readiness pair index")
            final_plugin = [op for op in readiness if op["result"]["path"] == "/api/plugin"][-1]
            check.assertTrue(final_plugin["result"]["ready"], f"{capture_id}: final readiness pair")
            ready_attempts = [attempt for attempt, ready in sorted(plugin_ready_by_attempt.items()) if ready]
            check.assertEqual(ready_attempts, [final_plugin["result"]["attempt"]], f"{capture_id}: stop at first joint-ready pair")
            inventory_id = capture["after"]["inventory_operation_id"]
            check.assertIn(inventory_id, http_by_id, f"{capture_id}: inventory operation is a saved HTTP GET")
            check.assertEqual(inventory_id, final_plugin["id"], f"{capture_id}: snapshot inventory operation is final ready read")
            inventory_result = http_by_id[inventory_id]["result"]
            check.assertEqual(http_by_id[inventory_id]["kind"], "http", f"{capture_id}: inventory operation kind")
            check.assertEqual(inventory_result["path"], "/api/plugin", f"{capture_id}: inventory operation path")
            check.assertEqual(inventory_result["method"], "GET", f"{capture_id}: inventory operation method")
            check.assertEqual(inventory_result["purpose"], "readiness", f"{capture_id}: inventory operation purpose")
            check.assertEqual(inventory_result["capture_id"], capture_id, f"{capture_id}: inventory operation checkpoint")
            if int(capture_id[-2:]) < 10:
                next_capture = capture_by_id[f"{capture_id[0]}{int(capture_id[-2:]) + 1:02}"]
                next_cli = operation_by_id[next_capture["operation_id"]]
                check.assertLessEqual(final_plugin["completed_monotonic"], next_cli["started_monotonic"], f"{capture_id}: readiness checkpoint precedes next command")
        check.assertTrue(all(operation["result"].get("capture_id") in capture_by_id for operation in http_operations), "all HTTP operations belong to a target checkpoint")

        transition_ids = {transition["id"] for transition in report["transitions"]}
        check.assertEqual(len(report["transitions"]), 6, "fixture transition count")
        check.assertEqual(transition_ids, {"R-publish_registry_B", "R-resolution_failure", "R-restore_healthy", "G-move_git_ref_B", "G-resolution_failure", "G-restore_healthy"}, "fixture transition set")
        transitions = {transition["id"]: transition for transition in report["transitions"]}
        transition_expectations = {
            "R-publish_registry_B": ("R", "publish_registry_B", {"phase": "A", "failure": False}, {"phase": "B", "failure": False}, "R02", "R03"),
            "R-resolution_failure": ("R", "resolution_failure", {"phase": "B", "failure": False}, {"phase": "B", "failure": True}, "R05", "R06"),
            "R-restore_healthy": ("R", "restore_healthy", {"phase": "B", "failure": True}, {"phase": "B", "failure": False}, "R08", "R09"),
            "G-move_git_ref_B": ("G", "move_git_ref_B", {"phase": "A", "failure": False, "git_ref": fixture["git_transition"]["from"]}, {"phase": "B", "failure": False, "git_ref": fixture["git_transition"]["to"]}, "G02", "G03"),
            "G-resolution_failure": ("G", "resolution_failure", {"phase": "B", "failure": False}, {"phase": "B", "failure": True}, "G05", "G06"),
            "G-restore_healthy": ("G", "restore_healthy", {"phase": "B", "failure": True}, {"phase": "B", "failure": False}, "G08", "G09"),
        }
        linked_transition_ids = {operation["result"].get("transition_id") for operation in report["operations"] if operation["kind"] == "fixture_transition"}
        check.assertEqual(linked_transition_ids, transition_ids, "fixture transition operation coverage")
        for transition in report["transitions"]:
            check.assertLessEqual(transition["started_monotonic"], transition["completed_monotonic"], f"{transition['id']}: transition chronology")
        for transition_id, (profile_id, kind, before, after, previous_id, following_id) in transition_expectations.items():
            transition = transitions[transition_id]
            check.assertEqual(transition["profile"], profile_id, f"{transition_id}: profile")
            check.assertEqual(transition["kind"], kind, f"{transition_id}: transition kind")
            for field, expected in before.items():
                check.assertEqual(transition["before"].get(field), expected, f"{transition_id}: before {field}")
            for field, expected in after.items():
                check.assertEqual(transition["after"].get(field), expected, f"{transition_id}: after {field}")
            operation = next(item for item in report["operations"] if item["result"].get("transition_id") == transition_id)
            check.assertEqual(operation["kind"], "fixture_transition", f"{transition_id}: operation kind")
            check.assertEqual(operation["profile"], profile_id, f"{transition_id}: operation profile")
            previous = operation_by_id[capture_by_id[previous_id]["operation_id"]]
            following = operation_by_id[capture_by_id[following_id]["operation_id"]]
            check.assertLessEqual(previous["completed_monotonic"], transition["started_monotonic"], f"{transition_id}: after prior capture")
            check.assertLessEqual(transition["completed_monotonic"], following["started_monotonic"], f"{transition_id}: before following capture")
    except _ValidationFailure:
        raise
    except Exception as error:
        raise _ValidationFailure("artifact", "public schema or input", type(error).__name__) from None


class PluginRemoteArtifactTest(unittest.TestCase):
    def test_public_capture_contract(self):
        report = _json_file("ROOT_PLUGIN_REMOTE_REPORT_PATH")
        bindings = _json_file("ROOT_PLUGIN_REMOTE_BINDINGS_PATH")
        fixture = _json_file("ROOT_PLUGIN_REMOTE_FIXTURE_PATH")
        oracles = _json_file("ROOT_PLUGIN_REMOTE_ORACLES_PATH")
        audit = _json_path(report["cleanup_audit"]["path"])
        input_paths = {
            "report": os.environ["ROOT_PLUGIN_REMOTE_REPORT_PATH"],
            "bindings": os.environ["ROOT_PLUGIN_REMOTE_BINDINGS_PATH"],
            "fixture": os.environ["ROOT_PLUGIN_REMOTE_FIXTURE_PATH"],
            "oracles": os.environ["ROOT_PLUGIN_REMOTE_ORACLES_PATH"],
            "accepted_bindings": str(Path(os.environ["ROOT_PLUGIN_REMOTE_FIXTURE_PATH"]).parent / "accepted-bindings.json"),
            "cleanup_audit": report["cleanup_audit"]["path"],
        }
        validate_model(report, bindings, fixture, oracles, audit, input_paths)

        accepted_path = Path(bindings["accepted_bindings"]["path"])
        report_path = Path(bindings["report"]["path"])
        fixture_path = Path(bindings["fixture"]["path"])
        oracles_path = Path(bindings["oracles"]["path"])
        evidence_dir = report_path.parent
        source_bytes = {
            "fixture": fixture_path.read_bytes(),
            "oracles": oracles_path.read_bytes(),
            "accepted": accepted_path.read_bytes(),
            "umask_common": (evidence_dir / "umask-common-launcher.json").read_bytes(),
            "umask_direct": (evidence_dir / "umask-R-direct.json").read_bytes(),
        }

        def ref(path, raw):
            return {"path": str(path), "bytes": len(raw), "sha256": _sha(raw)}

        def run_negative(name, change_report=None, change_audit=None, corrupt_binding=False):
            with tempfile.TemporaryDirectory(prefix="m026-public-") as directory:
                root = Path(directory)
                fixture_copy = root / "manifest.json"
                oracles_copy = root / "oracles.json"
                accepted_copy = root / "accepted-bindings.json"
                audit_copy = root / "cleanup-audit.json"
                report_copy = root / "report.json"
                bindings_copy = root / "bindings.json"
                (root / "umask-common-launcher.json").write_bytes(source_bytes["umask_common"])
                (root / "umask-R-direct.json").write_bytes(source_bytes["umask_direct"])
                fixture_copy.write_bytes(source_bytes["fixture"])
                oracles_copy.write_bytes(source_bytes["oracles"])
                accepted_copy.write_bytes(source_bytes["accepted"])
                variant_report = copy.deepcopy(report)
                variant_audit = copy.deepcopy(audit)
                variant_bindings = copy.deepcopy(bindings)
                if change_report:
                    change_report(variant_report)
                if change_audit:
                    change_audit(variant_audit)
                variant_report["fixture"] = ref(fixture_copy, source_bytes["fixture"])
                variant_report["oracles"] = ref(oracles_copy, source_bytes["oracles"])
                variant_report["accepted_bindings"] = ref(accepted_copy, source_bytes["accepted"])
                payload = {key: variant_report[key] for key in ("baseline_commit", "operations", "captures", "profiles", "transport_requests", "transitions")}
                variant_audit["capture_payload_sha256"] = _sha(_canonical(payload))
                audit_bytes = (json.dumps(variant_audit, ensure_ascii=False, indent=2) + "\n").encode()
                audit_copy.write_bytes(audit_bytes)
                variant_report["cleanup_audit"] = ref(audit_copy, audit_bytes)
                report_bytes = (json.dumps(variant_report, ensure_ascii=False, indent=2) + "\n").encode()
                report_copy.write_bytes(report_bytes)
                variant_bindings["report"] = ref(report_copy, report_bytes)
                variant_bindings["fixture"] = ref(fixture_copy, source_bytes["fixture"])
                variant_bindings["oracles"] = ref(oracles_copy, source_bytes["oracles"])
                variant_bindings["accepted_bindings"] = ref(accepted_copy, source_bytes["accepted"])
                variant_bindings["cleanup_audit"] = ref(audit_copy, audit_bytes)
                if corrupt_binding:
                    variant_bindings["report"]["sha256"] = "0" * 64
                bindings_copy.write_bytes((json.dumps(variant_bindings, ensure_ascii=False, indent=2) + "\n").encode())
                try:
                    validate_model(
                        variant_report,
                        variant_bindings,
                        fixture,
                        oracles,
                        variant_audit,
                        {
                            "report": report_copy,
                            "bindings": bindings_copy,
                            "fixture": fixture_copy,
                            "oracles": oracles_copy,
                            "accepted_bindings": accepted_copy,
                            "cleanup_audit": audit_copy,
                        },
                    )
                except _ValidationFailure:
                    return
                self.fail(f"case={name} predicate=mutation rejected sha256={_sha(report_bytes)} length={len(report_bytes)}")

        def mirror_capture_result(data, capture_id):
            capture = next(item for item in data["captures"] if item["id"] == capture_id)
            next(item for item in data["operations"] if item["id"] == capture["operation_id"])["result"] = copy.deepcopy(capture["result"])

        def mutate_missing_fetch(data):
            removed = {request["id"] for request in data["transport_requests"] if request.get("capture_id") == "G01" and request["path"].startswith(oracles["transport_rules"]["initial_install"]["G"]["object_prefix"])}
            data["transport_requests"] = [request for request in data["transport_requests"] if request["id"] not in removed]
            data["operations"] = [operation for operation in data["operations"] if operation.get("result", {}).get("transport_request_id") not in removed]

        def mutate_version(data, capture_id, version):
            profile_id = capture_id[0]
            start = int(capture_id[-2:])
            for capture in data["captures"]:
                capture_number = int(capture["id"][-2:])
                if capture["id"][0] != profile_id or capture_number < start:
                    continue
                snapshot_names = ("after",) if capture_number == start else ("before", "after")
                for snapshot_name in snapshot_names:
                    capture[snapshot_name]["installed"][0]["version"] = version

        def mutate_install_check(data):
            captures = {item["id"]: item for item in data["captures"]}
            installed_b = copy.deepcopy(captures["R04"]["after"]["installed"][0])
            marker_b = copy.deepcopy(oracles["profiles"]["R"]["phases"]["R04"]["marker"])
            for capture_id, snapshot_names in (("R02", ("after",)), ("R03", ("before", "after")), ("R04", ("before",))):
                for snapshot_name in snapshot_names:
                    snapshot = captures[capture_id][snapshot_name]
                    snapshot["installed"][0] = copy.deepcopy(installed_b)
                    markers = snapshot["markers"]
                    marker_index = next(index for index, marker in enumerate(markers) if marker["path"] == marker_b["path"])
                    markers[marker_index] = copy.deepcopy(marker_b)

        def mutate_selection(data):
            capture = next(item for item in data["captures"] if item["id"] == "R03")
            capture["argv"] = ["plugin", "check"]
            capture["result"]["complete_argv"] = fixture["source_runtime"]["command_prefix"] + capture["argv"]
            mirror_capture_result(data, "R03")

        def mutate_sentinel(data):
            captures = {item["id"]: item for item in data["captures"]}
            records = captures["R02"]["after"]["sentinel_files"]
            record = records[0]
            content = base64.b64decode(record["bytes_base64"], validate=True) + b"x"
            record["bytes_base64"] = base64.b64encode(content).decode()
            record["sha256"] = _sha(content)
            captures["R03"]["before"]["sentinel_files"] = copy.deepcopy(records)

        def mutate_hidden_failure(data):
            capture = next(item for item in data["captures"] if item["id"] == "R08")
            capture["result"]["exit"] = 0
            mirror_capture_result(data, "R08")

        run_negative("missing Git fetch", mutate_missing_fetch)
        run_negative("wrong Git ref", lambda data: mutate_version(data, "G04", "not-the-pinned-ref"))
        run_negative("wrong registry version", lambda data: mutate_version(data, "R04", "9.9.9"))
        run_negative("install during check", mutate_install_check)
        run_negative("incorrect selection", mutate_selection)
        run_negative("incorrect order", lambda data: data["captures"].reverse())
        run_negative("changed sentinel", mutate_sentinel)
        run_negative("hidden failure", mutate_hidden_failure)
        run_negative("failed cleanup", change_audit=lambda data: data["processes"][0].update(nonrunning=False))
        run_negative("incorrect binding", corrupt_binding=True)


if __name__ == "__main__":
    unittest.main()
