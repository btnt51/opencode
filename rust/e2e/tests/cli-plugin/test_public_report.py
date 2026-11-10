"""Independent public-evidence checks for M0-R1 CLI plugins.

This module deliberately consumes serialized public inputs only.  It does not
import or launch the application or controller.
"""

import base64
import hashlib
import json
import os
import re
import stat
import tempfile
import unittest

from semantics import validate_semantics


TASK = "M0-R1-CLI-PLUGIN"
BASELINE = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
FROZEN_FIXTURE_SHA256 = "885b03c8589bbaf40ae904c64f1f73bdf4bfcdf634920724e42eaf8df2783c13"
CASE_COUNTS = {
    "P01": 1, "A01": 3, "A02": 3, "A03": 2, "A04": 1, "A05": 3,
    "A06": 1, "A07": 2,
    **{f"C01-{n:02d}": 1 for n in range(1, 5)}, "C02": 1, "C03": 2,
    **{f"C04-{n:02d}": 1 for n in range(1, 6)}, "C05": 1,
    "R01": 1, "R02": 1, "R03": 2, "R04": 1, "R05": 1,
    "L01": 1, "L02": 1, "L03": 1, "L04": 2,
    "K01": 2, "K02": 4, "K03": 2, "K04": 2,
    "U01": 6, "U02": 6, "E01": 3,
}
CASE_IDS = list(CASE_COUNTS)
SNAPSHOT = lambda: {"files": []}


class ContractError(ValueError):
    pass


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def read_json(path):
    info = os.lstat(path)
    require(stat.S_ISREG(info.st_mode) and not stat.S_ISLNK(info.st_mode),
            "evidence input must be a regular non-symlink file")
    with open(path, "rb") as stream:
        raw = stream.read()
    return json.loads(raw), raw


def require(condition, message):
    if not condition:
        raise ContractError(message)


def validate_namespace_labels(cases):
    labels = [case.get("namespace_id", "") for case in cases]
    require(len(labels) == len(set(labels)), "duplicate case namespace lifetime label")
    require(all(re.fullmatch(re.escape(case.get("id", "")) + r":pid:\[\d+\]", label)
                for case, label in zip(cases, labels)), "case namespace label syntax/prefix mismatch")


def validate_manifest(manifest, raw, expected_sha):
    require(raw == canonical(manifest), "fixture manifest is not canonical indent-two JSON+LF")
    require(list(manifest) == ["schema_version", "task", "baseline_commit", "fixtures", "preparation_operations"],
            "fixture manifest field order mismatch")
    require(digest(raw) == expected_sha, "fixture manifest digest mismatch")
    require(manifest.get("schema_version") == 1 and manifest.get("task") == TASK,
            "fixture manifest identity mismatch")
    require(manifest.get("baseline_commit") == BASELINE, "fixture baseline mismatch")
    fixtures = manifest.get("fixtures")
    require(isinstance(fixtures, list) and len(fixtures) == 36, "fixture case count mismatch")
    require([f.get("case_id") for f in fixtures] == CASE_IDS, "fixture case order mismatch")
    for fixture in fixtures:
        require(list(fixture) == ["case_id", "provenance", "files", "repositories", "packages",
                                  "config_files", "marker_files", "steps"], "fixture schema order mismatch")
        require(fixture.get("provenance") == "owned_synthetic", "unlabelled fixture provenance")
        expected_keys = expected_fixture_package_keys(fixture["case_id"])
        require([package.get("key") for package in fixture.get("packages", [])] == expected_keys,
                f"{fixture['case_id']}: declared package fixture keys mismatch")
        require(all(os.path.isabs(path) for path in fixture.get("config_files", []) + fixture.get("marker_files", [])) and
                len(set(fixture.get("config_files", []))) == len(fixture.get("config_files", [])) and
                len(set(fixture.get("marker_files", []))) == len(fixture.get("marker_files", [])),
                "fixture config/marker path declaration invalid")
        for file in fixture.get("files", []):
            require(list(file) == ["source_path", "sandbox_path", "mode", "sha256", "origin"] and
                    os.path.isabs(file.get("source_path", "")) and os.path.isabs(file.get("sandbox_path", "")) and
                    re.fullmatch(r"[0-9a-f]{64}", file.get("sha256", "")) is not None,
                    "invalid frozen file input declaration")
        for package in fixture.get("packages", []):
            require(list(package) == ["key", "name", "id", "runtime", "target", "preparation",
                                      "repository_key", "version", "revision", "options", "server_path",
                                      "tui_directory"], "package fixture schema order mismatch")
        for step in fixture.get("steps", []):
            require(list(step) == ["id", "argv", "advance_before"], "fixture step schema order mismatch")
        for index, step in enumerate(fixture.get("steps", [])):
            expected_argv_value = expected_argv(fixture["case_id"], fixture, index)
            if expected_argv_value is not None:
                require(step.get("argv") == expected_argv_value,
                        f"{fixture['case_id']}: frozen argv differs from public matrix")
        for repo in fixture.get("repositories", []):
            require(list(repo) == ["key", "source_path", "sandbox_path", "revision_a", "revision_b",
                                   "initial_moving", "files_a", "files_b"], "repository fixture schema order mismatch")
            require(os.path.isabs(repo.get("source_path", "")) and os.path.isabs(repo.get("sandbox_path", "")),
                    "repository fixture path is not absolute")
            for name in ("revision_a", "revision_b", "initial_moving"):
                require(bool(re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", repo.get(name, ""))),
                        "invalid Git object ID")
            require(repo["initial_moving"] == repo["revision_a"], "moving ref does not begin at A")
            require(repo["revision_a"] != repo["revision_b"], "A and B revisions must differ")
            require(repo["initial_moving"] == repo["revision_a"], "moving ref does not begin at A")
            for side in ("files_a", "files_b"):
                require(repo[side] == sorted(repo[side], key=lambda item: item["path"]),
                        "repository content list is not path-sorted")
                require(all(list(item) == ["path", "sha256"] and
                            re.fullmatch(r"[0-9a-f]{64}", item.get("sha256", "")) for item in repo[side]),
                        "invalid frozen repository content digest")
        for package in fixture.get("packages", []):
            require_package_declaration(fixture, package)
        repo_keys = {repo["key"] for repo in fixture.get("repositories", [])}
        require(len(repo_keys) == len(fixture.get("repositories", [])) and
                all(package.get("repository_key") is None or package["repository_key"] in repo_keys
                    for package in fixture.get("packages", [])), "fixture repository/package linkage invalid")
        for step in fixture.get("steps", []):
            advance = step.get("advance_before")
            if advance is not None:
                require(list(advance) == ["repository_key", "from", "to"] and
                        advance.get("repository_key") in repo_keys, "frozen advancement schema/repository invalid")
    operation_ids = [operation.get("id") for operation in manifest.get("preparation_operations", [])]
    require(len(operation_ids) == len(set(operation_ids)), "duplicate preparation Git operation ID")
    for operation in manifest.get("preparation_operations", []):
        validate_git_operation(operation, phase="prepare")
    return fixtures


def validate_git_operation(operation, phase, namespace_id=None):
    require(list(operation) == ["id", "case_id", "phase", "namespace_id", "kind", "argv", "cwd",
                                 "process_identity", "exit_code", "stdout_base64", "stderr_base64",
                                 "elapsed_ms", "repository_key", "before_revision", "after_revision"],
            "Git operation schema order mismatch")
    require(operation.get("phase") == phase and operation.get("kind") == "git" and
            (operation.get("namespace_id") is None if phase == "prepare" else
             operation.get("namespace_id") == namespace_id), "Git operation phase/namespace mismatch")
    require(os.path.isabs(operation.get("cwd", "")) and operation.get("process_identity", {}).get("pid", 0) > 0 and
            operation.get("process_identity", {}).get("start_identity"), "Git operation process identity missing")
    require(operation.get("exit_code") == 0 and isinstance(operation.get("elapsed_ms"), int) and
            operation["elapsed_ms"] >= 0, "Git operation did not complete")
    for stream in ("stdout_base64", "stderr_base64"):
        data = base64.b64decode(operation[stream], validate=True)
        require(base64.b64encode(data).decode() == operation[stream], "Git operation stream base64 noncanonical")


def expected_fixture_package_keys(case_id):
    values = {"A01": ["S"], "A02": ["T"], "A03": ["D"], "A04": ["N"], "A07": ["Q"],
              "C02": ["S"], "C03": ["S"], "C05": ["T"], "L02": ["J", "TS"], "L03": ["T"],
              "K01": ["J"], "K02": ["S", "T"], "K03": ["U"], "U01": ["S"], "U02": ["T"],
              "E01": ["F"]}
    if case_id.startswith("C01-") or case_id.startswith("C04-"):
        return ["S"]
    return values.get(case_id, [])


def require_package_declaration(fixture, package):
    metadata = {"S": ("fixture-server", "fixture.server", "server"),
                "T": ("fixture-tui", None, "tui"), "D": ("fixture-dual", "fixture.dual", "dual"),
                "N": ("fixture-no-entrypoint", None, "none"), "F": ("fixture-invalid", None, "invalid"),
                "Q": ("fixture-seeded", "fixture.seeded", "server"),
                "J": ("fixture-javascript", "fixture.javascript", "server"),
                "TS": ("fixture-typescript", "fixture.typescript", "server"),
                "U": ("fixture-uninstalled", None, "tui")}
    key = package["key"]
    require((package["name"], package["id"], package["runtime"]) == metadata[key],
            f"{fixture['case_id']}: public package declaration mismatch")
    expected_options = ({"tag": "kept"} if fixture["case_id"] == "C03" else
                        {"tag": "js"} if fixture["case_id"] == "L02" and key == "J" else
                        {"tag": "ts"} if fixture["case_id"] == "L02" and key == "TS" else {})
    require(package.get("options") == expected_options, f"{fixture['case_id']}: package options fixture mismatch")
    expected_prep = "seeded_installed" if fixture["case_id"] in {"A07", "C03", "C05", "K02"} else "cold"
    require(package.get("preparation") == expected_prep,
            f"{fixture['case_id']}: cold/seeded installation label mismatch")
    repo = next((item for item in fixture["repositories"] if item["key"] == package.get("repository_key")), None)
    if key in {"S", "T", "D", "N", "F"}:
        if key == "T" and fixture["case_id"] == "L03":
            require(package.get("target") == "/sandbox/config/plugins/owned-tui" and
                    package.get("version") == "local" and package.get("tui_directory") == package["target"],
                    "L03: local TUI directory fixture mismatch")
            return
        require(repo is not None and package.get("revision") == repo["revision_a"],
                f"{fixture['case_id']}: package revision differs from frozen repository A")
        expected = f"git+file:///sandbox/git/{key.lower()}#"
        require(package.get("target", "").startswith(expected) and
                package["target"].split("#", 1)[1] in {repo["revision_a"], "moving"},
                f"{fixture['case_id']}: local Git target/revision mismatch")
    if key == "Q":
        require(package.get("target") == "fixture-seeded@1.0.0" and package.get("version") == "1.0.0" and
                package.get("preparation") == "seeded_installed", "seeded package provenance mismatch")
    if key == "U":
        require(package.get("target") == "fixture-uninstalled@latest" and package.get("version") is None and
                package.get("revision") is None, "uninstalled TUI fixture mismatch")
    if key == "J":
        require(package.get("target") == "/sandbox/fixtures/j" and package.get("version") == "local" and
                package.get("server_path") == "/sandbox/fixtures/j/server.js", "JavaScript local fixture mismatch")
    if key == "TS":
        require(package.get("target") == "/sandbox/fixtures/ts" and package.get("version") == "local" and
                package.get("server_path") == "/sandbox/fixtures/ts/server.ts", "TypeScript local fixture mismatch")
    if key == "T" and fixture["case_id"] != "L03":
        require(package.get("tui_directory") == "/sandbox/git/t", "TUI Git installation path mismatch")
    if key == "T" and fixture["case_id"] == "L03":
        require(package.get("tui_directory") == "/sandbox/config/plugins/owned-tui",
                "local TUI discovery path mismatch")


def validate_report(report, raw, manifest, manifest_raw, bindings, binding_raw):
    require(raw == canonical(report), "report is not canonical indent-two JSON+LF")
    require(list(report) == ["schema_version", "task", "mode", "status", "failure_code", "identity",
                             "isolation", "fixture_manifest", "cases", "cleanup", "limitations"],
            "report top-level field order mismatch")
    require(list(bindings) == ["schema_version", "task", "contract_version", "report", "fixture_manifest",
                               "reference", "artifacts", "git", "cases", "shared_cleanup", "complete"],
            "bindings field order mismatch")
    require(report.get("schema_version") == 1 and report.get("task") == TASK,
            "report identity mismatch")
    require(report.get("mode") == "run" and report.get("status") == "complete"
            and report.get("failure_code") is None, "run report is not complete")
    require("builds" not in report and "artifact_manifest" not in report,
            "plugin report contains unqualified build/artifact records")
    require(report.get("limitations") == [
        "raw_capture_only", "semantic_adjudication_required",
        "thirdparty_transitive_file_content_not_fully_qualified",
        "linux_source_local_owned_fixture_profile_only",
        "seeded_registry_hit_is_not_registry_installation",
        "remote_registry_and_remote_git_resolution_unqualified",
        "legacy_plugin_api_effect_lifecycle_and_tui_rendering_unqualified",
        "rust_cli_parity_unqualified", "full_m0_remains_open"], "limitations mismatch")
    fixtures = manifest["fixtures"]
    require(report.get("fixture_manifest") == {"path": bindings.get("fixture_manifest", {}).get("path"),
                                                 "sha256": digest(manifest_raw)},
            "report fixture manifest binding mismatch")
    cases = report.get("cases")
    require(isinstance(cases, list) and len(cases) == 36, "report case count mismatch")
    require([case.get("id") for case in cases] == CASE_IDS, "report case order mismatch")
    validate_namespace_labels(cases)
    fixture_by_id = {f["case_id"]: f for f in fixtures}
    for index, case in enumerate(cases, 1):
        cid = case["id"]
        require(list(case) == ["id", "fixture", "namespace_id", "steps", "operations"],
                f"{cid}: case schema order mismatch")
        require(case.get("fixture") == cid and case.get("namespace_id"), "case fixture/namespace mismatch")
        captures = case.get("steps")
        require(isinstance(captures, list) and len(captures) == CASE_COUNTS[cid],
                f"{cid}: capture cardinality mismatch")
        require(len(fixture_by_id[cid].get("steps", [])) == CASE_COUNTS[cid] and
                [step.get("id") for step in fixture_by_id[cid]["steps"]] ==
                [f"{cid}-{n:02d}" for n in range(1, CASE_COUNTS[cid] + 1)],
                f"{cid}: frozen step cardinality/IDs mismatch")
        require([c.get("id") for c in captures] == [f"{cid}-{n:02d}" for n in range(1, len(captures)+1)],
                f"{cid}: capture ids mismatch")
        expected_files = sorted(set(fixture_by_id[cid].get("config_files", []) +
                                    fixture_by_id[cid].get("marker_files", [])))
        for capture_index, capture in enumerate(captures):
            require(list(capture) == ["id", "argv", "qualification", "stdout_base64", "stderr_base64",
                                      "exit_code", "signal", "timed_out", "output_limited", "elapsed_ms",
                                      "process_identity", "before", "after"],
                    f"{capture.get('id')}: capture schema order mismatch")
            require(capture.get("qualification") == "unproven", "invented capture qualification")
            require(not capture.get("timed_out") and capture.get("signal") is None
                    and not capture.get("output_limited"), f"{capture['id']}: incomplete stream")
            require(capture.get("exit_code") is not None and
                    isinstance(capture.get("elapsed_ms"), int) and 0 <= capture["elapsed_ms"] <= 180000,
                    "invalid capture duration")
            for stream in ("stdout_base64", "stderr_base64"):
                data = base64.b64decode(capture[stream], validate=True)
                require(base64.b64encode(data).decode() == capture[stream] and len(data) <= 1048576,
                        f"{capture['id']}: stream bytes are noncanonical or over limit")
            require(capture.get("process_identity", {}).get("pid", 0) > 0 and
                    capture["process_identity"].get("start_identity"), "capture process identity missing")
            step = fixture_by_id[cid]["steps"][capture_index]
            require(capture.get("argv") == step.get("argv"), "capture argv differs from frozen step")
            for side in ("before", "after"):
                snap = capture.get(side)
                require(isinstance(snap, dict) and list(snap) == ["files"] and
                        [f.get("path") for f in snap.get("files", [])] == expected_files,
                        f"{capture['id']}: snapshot inventory mismatch")
                for file in snap["files"]:
                    require(list(file) == ["path", "mode", "bytes_base64", "sha256"],
                            "snapshot file schema order mismatch")
                    data = file.get("bytes_base64")
                    if data is None:
                        require(file.get("mode") is None and file.get("sha256") is None,
                                "absent snapshot has metadata")
                    else:
                        decoded = base64.b64decode(data, validate=True)
                        require(file.get("sha256") == digest(decoded), "snapshot bytes digest mismatch")
        validate_initial_inputs(cid, fixture_by_id[cid], captures[0])
        for previous, following in zip(captures, captures[1:]):
            require(paths_to_bytes(previous["after"]) == paths_to_bytes(following["before"]),
                    f"{cid}: snapshots are discontinuous")
        marker_operations = [op for op in case.get("operations", []) if op.get("kind") == "marker_wait"]
        for op in case.get("operations", []):
            if op.get("kind") == "git":
                validate_git_operation(op, phase="run", namespace_id=case["namespace_id"])
            elif op.get("kind") == "marker_wait":
                require(list(op) == ["id", "case_id", "phase", "namespace_id", "kind", "path",
                                     "expected_sha256", "observed_sha256", "elapsed_ms"],
                        "marker observation schema order mismatch")
            else:
                require(False, "unknown run operation kind")
        validate_marker_observations(cid, case, fixture_by_id[cid], marker_operations)
    cleanup = report.get("cleanup", {})
    require(list(cleanup) == ["processes", "owned_paths", "retained_artifacts", "complete"],
            "report cleanup schema order mismatch")
    require(cleanup.get("complete") is True and cleanup.get("retained_artifacts") == [],
            "report cleanup incomplete or unexpected retained artifacts")
    require(all(process.get("namespace_id") is None or process.get("namespace_id") for process in cleanup.get("processes", [])) and
            all(path.get("namespace_id") is None or path.get("namespace_id") for path in cleanup.get("owned_paths", [])),
            "cleanup records have invalid namespace scope")
    require(all(list(process) == ["pid", "start_identity", "stopped", "namespace_id"] and
                process.get("pid", 0) > 0 and process.get("start_identity") and
                isinstance(process.get("stopped"), bool) for process in cleanup.get("processes", [])) and
            all(list(path) == ["path", "removed", "namespace_id"] and os.path.isabs(path.get("path", "")) and
                isinstance(path.get("removed"), bool) for path in cleanup.get("owned_paths", [])),
            "cleanup record schema/path invalid")
    require(all(process.get("stopped") is True for process in cleanup.get("processes", [])) and
            all(path.get("removed") is True for path in cleanup.get("owned_paths", [])),
            "report cleanup did not stop/remove every declared resource")
    known_namespaces = {case["namespace_id"] for case in report.get("cases", [])}
    require(all(resource.get("namespace_id") is None or resource.get("namespace_id") in known_namespaces
                for resource in cleanup.get("processes", []) + cleanup.get("owned_paths", [])),
            "cleanup resource has unknown namespace scope")
    require(bindings.get("schema_version") == 1 and bindings.get("task") == TASK and
            bindings.get("contract_version") == "1.3" and bindings.get("complete") is True,
            "root qualification bindings incomplete")
    require(list(bindings.get("report", {})) == ["path", "sha256"] and
            list(bindings.get("fixture_manifest", {})) == ["path", "sha256"] and
            os.path.isabs(bindings["report"].get("path", "")) and
            os.path.isabs(bindings["fixture_manifest"].get("path", "")),
            "root file binding schema/path invalid")
    require(bindings.get("report", {}).get("sha256") == digest(raw), "report binding digest mismatch")
    require(bindings.get("fixture_manifest", {}).get("sha256") == digest(manifest_raw),
            "fixture binding digest mismatch")
    require(all(re.fullmatch(r"[0-9a-f]{64}", binding.get("sha256", ""))
                for binding in (bindings["report"], bindings["fixture_manifest"])),
            "root file binding digest syntax invalid")
    require(binding_raw == canonical(bindings), "bindings are not canonical indent-two JSON+LF")
    bound_cases = bindings.get("cases", [])
    require([c.get("case_id") for c in bound_cases] == CASE_IDS, "case proof order/cardinality mismatch")
    artifacts = bindings.get("artifacts", [])
    artifact_ids = [artifact.get("id") for artifact in artifacts]
    artifact_kinds = {artifact.get("id"): artifact.get("kind") for artifact in artifacts}
    require(len(artifact_ids) == len(set(artifact_ids)), "duplicate evidence artifact ID")
    for artifact in artifacts:
        require(list(artifact) == ["id", "path", "sha256", "kind"], "evidence artifact schema order mismatch")
        require(os.path.isabs(artifact.get("path", "")) and
                re.fullmatch(r"[0-9a-f]{64}", artifact.get("sha256", "")) is not None,
                "invalid public evidence artifact binding")
        artifact_info = os.lstat(artifact["path"])
        require(stat.S_ISREG(artifact_info.st_mode) and not stat.S_ISLNK(artifact_info.st_mode),
                "public evidence artifact is not a regular file")
        with open(artifact["path"], "rb") as stream:
            require(digest(stream.read()) == artifact["sha256"], "public evidence artifact bytes mismatch")
    reference = bindings.get("reference", {})
    identity = report.get("identity", {})
    require(list(reference) == ["baseline_commit", "tree", "source_manifest", "lockfile_sha256", "bun", "tools",
                                "evidence_ids"], "reference schema order mismatch")
    require(list(identity) == ["baseline_commit", "baseline_root", "tree", "source_manifest", "lockfile_sha256",
                               "bun", "resolved_dependencies", "native_inputs", "identity_manifest",
                               "build_configuration_sha256", "profiles", "verified"],
            "identity schema order mismatch")
    for field in ("baseline_commit", "tree", "source_manifest", "lockfile_sha256"):
        require(reference.get(field) == identity.get(field), f"reference/identity {field} mismatch")
    require(reference.get("baseline_commit") == BASELINE and identity.get("verified") is True,
            "pinned source identity is not verified")
    require(re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", identity.get("tree", "")) and
            identity.get("source_manifest", {}).get("count", 0) > 0 and
            re.fullmatch(r"[0-9a-f]{64}", identity.get("source_manifest", {}).get("sha256", "")) and
            re.fullmatch(r"[0-9a-f]{64}", identity.get("lockfile_sha256", "")) and
            re.fullmatch(r"[0-9a-f]{64}", identity.get("build_configuration_sha256", "")),
            "source identity digest/OID syntax invalid")
    require(os.path.isabs(identity.get("baseline_root", "")) and
            os.path.isabs(identity.get("identity_manifest", {}).get("path", "")),
            "source identity path is not absolute")
    require(list(identity.get("source_manifest", {})) == ["count", "sha256"] and
            list(identity.get("bun", {})) == ["path", "sha256", "version"] and
            list(identity.get("identity_manifest", {})) == ["path", "sha256"],
            "source identity nested schema order mismatch")
    dependencies = identity.get("resolved_dependencies", [])
    require(all(list(dependency) == ["specifier", "from", "resolved", "realpath", "package", "version", "sha256"] and
                os.path.isabs(dependency["from"]) and os.path.isabs(dependency["resolved"]) and
                os.path.isabs(dependency["realpath"]) and
                re.fullmatch(r"[0-9a-f]{64}", dependency.get("sha256", ""))
                for dependency in dependencies), "resolved dependency schema/path/hash invalid")
    require(dependencies == sorted(dependencies, key=lambda item: (item["from"], item["specifier"])),
            "resolved dependency records are not sorted")
    native_inputs = identity.get("native_inputs", [])
    require(all(list(item) == ["path", "sha256", "size", "mode"] and os.path.isabs(item["path"]) and
                re.fullmatch(r"[0-9a-f]{64}", item.get("sha256", "")) and item.get("size", 0) > 0
                for item in native_inputs), "native input schema/path/hash invalid")
    require(native_inputs == sorted(native_inputs, key=lambda item: item["path"]),
            "native input records are not sorted")
    require(reference.get("bun") == {"path": identity.get("bun", {}).get("path"),
                                      "sha256": identity.get("bun", {}).get("sha256")},
            "Bun identity binding mismatch")
    profiles = identity.get("profiles", [])
    require([profile.get("id") for profile in profiles] == ["s"],
            "plugin source profile must be exactly profile s")
    profile = profiles[0]
    require(list(profile) == ["id", "execution", "cli_name", "version", "channel", "artifact", "conditions",
                              "preload", "defines", "executable", "executable_sha256", "entrypoint"],
            "source profile schema order mismatch")
    require(profile.get("execution") == "source" and profile.get("channel") == "local" and
            profile.get("artifact") == "cli" and profile.get("defines") == [] and
            profile.get("conditions") == "bun-default" and profile.get("preload") == ["@opentui/solid/preload"] and
            profile.get("cli_name") == "opencode" and profile.get("version") == "local" and
            os.path.isabs(profile.get("entrypoint", "")) and
            profile.get("executable") == identity.get("bun", {}).get("path"),
            "plugin source profile mismatch")
    tools = reference.get("tools", [])
    require(list(reference.get("source_manifest", {})) == ["count", "sha256"] and
            reference["source_manifest"].get("count", 0) > 0 and
            re.fullmatch(r"[0-9a-f]{64}", reference["source_manifest"].get("sha256", "")),
            "reference source manifest schema invalid")
    require(list(reference.get("bun", {})) == ["path", "sha256"] and
            os.path.isabs(reference["bun"].get("path", "")) and
            re.fullmatch(r"[0-9a-f]{64}", reference["bun"].get("sha256", "")),
            "reference Bun binding invalid")
    require(all(list(tool) == ["name", "path", "sha256"] for tool in tools),
            "reference tool schema order mismatch")
    tool_keys = [(tool.get("name"), tool.get("path")) for tool in tools]
    require(len(tool_keys) == len(set(tool_keys)), "duplicate measured tool identity")
    require(all(os.path.isabs(tool.get("path", "")) and
                re.fullmatch(r"[0-9a-f]{64}", tool.get("sha256", "")) for tool in tools),
            "invalid measured tool identity")
    tool_names = {str(name).lower() for name, _ in tool_keys}
    require(all(any(token in name for name in tool_names) for token in ("bun", "git", "python", "unshare", "bwrap")),
            "required measured tool identity missing")
    require(any(artifact.get("kind") == "tool_identity" for artifact in artifacts) and
            set(reference.get("evidence_ids", [])) <= set(artifact_ids),
            "reference evidence binding missing")
    require({artifact_kinds.get(evidence_id) for evidence_id in reference.get("evidence_ids", [])} >=
            {"source_identity", "tool_identity"}, "reference lacks source/tool evidence")
    require(any("bun" in str(tool.get("name", "")).lower() and tool.get("path") == identity["bun"]["path"] and
                tool.get("sha256") == identity["bun"]["sha256"] for tool in tools),
            "measured Bun differs from source identity")
    source_artifacts = [artifact for artifact in artifacts if artifact.get("kind") == "source_identity"]
    require(any(item.get("path") == identity.get("identity_manifest", {}).get("path") and
                item.get("sha256") == identity.get("identity_manifest", {}).get("sha256")
                for item in source_artifacts), "source identity manifest artifact binding mismatch")
    isolation = report.get("isolation", {})
    required_controls = ["uid_preserved", "home_preserved", "private_cwd", "private_write",
                         "host_canary_hidden", "readonly_input", "ipv4_external_denied",
                         "ipv6_external_denied", "private_loopback_only", "pathname_unix_denied",
                         "abstract_unix_denied", "child_environment_allowlisted", "descendant_cleanup"]
    controls = isolation.get("controls", [])
    require(all(list(control) == ["name", "status", "evidence"] for control in controls),
            "isolation control schema order mismatch")
    require([control.get("name") for control in controls] == required_controls and
            all(control.get("status") == "pass" and control.get("evidence") for control in controls),
            "accepted containment controls missing or failed")
    require(isolation.get("backend") == "unshare+bwrap" and isolation.get("home_preserved") is True and
            isolation.get("uid_preserved") is True, "accepted isolation profile mismatch")
    require(list(isolation) == ["backend", "tools", "controls", "environment_names", "mounts", "limits",
                                "home_preserved", "uid_preserved"], "isolation schema order mismatch")
    require([tool.get("name") for tool in isolation.get("tools", [])] == ["unshare", "bwrap"],
            "isolation tool ordering mismatch")
    require(all(list(tool) == ["name", "path", "sha256", "version"] and
                os.path.isabs(tool.get("path", "")) and
                re.fullmatch(r"[0-9a-f]{64}", tool.get("sha256", "")) for tool in isolation["tools"]),
            "isolation tool schema/path/hash invalid")
    for isolation_tool in isolation.get("tools", []):
        require(any(tool.get("name") == isolation_tool.get("name") and
                    tool.get("path") == isolation_tool.get("path") and
                    tool.get("sha256") == isolation_tool.get("sha256") for tool in tools),
                "isolation tool identity binding mismatch")
    for isolation_tool in isolation["tools"]:
        require(any(tool.get("name") == isolation_tool.get("name") and
                    tool.get("path") == isolation_tool.get("path") and
                    tool.get("sha256") == isolation_tool.get("sha256") for tool in tools),
                "isolation tool identity binding mismatch")
    env_names = isolation.get("environment_names", [])
    required_env = ["HOME", "LANG", "LC_ALL", "NO_COLOR", "OPENCODE_CONFIG_DIR", "OPENCODE_DISABLE_FFF",
                    "OPENCODE_DISABLE_FILEWATCHER", "OPENCODE_DISABLE_MODELS_FETCH",
                    "OPENCODE_DISABLE_PROJECT_CONFIG", "OPENCODE_TEST_HOME", "PATH", "PWD", "TEMP", "TERM",
                    "TMP", "TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME"]
    required_env.extend(["OPENCODE_DISABLE_MODELS_FETCH", "OPENCODE_DISABLE_PROJECT_CONFIG",
                         "OPENCODE_DISABLE_FILEWATCHER", "OPENCODE_DISABLE_FFF"])
    require(env_names == sorted(set(required_env)), "isolation environment allowlist mismatch")
    mounts = isolation.get("mounts", {})
    require(mounts.get("readonly") == sorted(set(mounts.get("readonly", []))) and
            mounts.get("writable") == sorted(set(mounts.get("writable", []))) and
            all(os.path.isabs(path) for path in mounts.get("readonly", []) + mounts.get("writable", [])),
            "isolation mount lists are not absolute, sorted, and unique")
    require(mounts.get("readonly") and mounts.get("writable"),
            "isolation mount evidence missing")
    expected_limits = {"process_timeout_ms": 180000, "http_timeout_ms": 5000, "scenario_timeout_ms": 600000,
                       "scenario_teardown_ms": 30000, "build_timeout_ms": 600000,
                       "build_total_timeout_ms": 1200000, "build_address_space_bytes": 8589934592,
                       "run_timeout_ms": 3600000, "stdout_bytes": 1048576, "stderr_bytes": 1048576}
    require(isolation.get("limits") == expected_limits, "accepted isolation limits mismatch")
    require({artifact.get("kind") for artifact in artifacts} >=
            {"source_identity", "tool_identity", "git_objects", "git_operation", "process_mapping", "cleanup"},
            "required evidence artifact kind missing")
    for case, proof in zip(cases, bound_cases):
        require(list(proof) == ["case_id", "namespace_id", "controller_host", "namespace_host", "processes",
                                "cleanup", "evidence_ids"], "case proof schema order mismatch")
        require(list(proof.get("cleanup", {})) == ["processes", "paths", "namespace_gone", "complete",
                                                    "evidence_ids"], "case cleanup schema order mismatch")
        require(all(list(item) == ["host", "gone", "reaped"] and
                    list(item.get("host", {})) == ["pid", "start_identity"] for item in
                    proof["cleanup"].get("processes", [])), "physical process cleanup schema mismatch")
        require(proof.get("namespace_id") == case["namespace_id"], "case proof namespace mismatch")
        require(proof.get("controller_host", {}).get("pid", 0) > 0 and
                proof.get("controller_host", {}).get("start_identity"), "controller generation missing")
        require(list(proof["controller_host"]) == ["pid", "start_identity"] and
                list(proof["namespace_host"]) == ["pid", "start_identity"],
                "case host generation schema order mismatch")
        require(proof.get("namespace_host", {}).get("pid", 0) > 0 and
                proof.get("namespace_host", {}).get("start_identity"), "namespace generation missing")
        mappings = proof.get("processes", [])
        require(all(mapping.get("role") in {"cli", "server", "git", "control"} and
                    isinstance(mapping.get("waitable_by_auditor"), bool) for mapping in mappings),
                "invalid process mapping role/waitability")
        controller = proof["controller_host"]
        host_generations = set()
        for mapping in mappings:
            require(list(mapping) == ["role", "capture_id", "operation_id", "namespace", "host", "parent_host",
                                      "waitable_by_auditor"], "process mapping schema order mismatch")
            for field in ("namespace", "host"):
                gen = mapping.get(field, {})
                require(list(gen) == ["pid", "start_identity"] and gen.get("pid", 0) > 0 and
                        gen.get("start_identity"), "invalid mapped process generation")
            host = mapping["host"]
            host_generations.add((host["pid"], host["start_identity"]))
            parent = mapping.get("parent_host")
            if parent is not None:
                require(list(parent) == ["pid", "start_identity"] and parent.get("pid", 0) > 0 and
                        parent.get("start_identity"), "invalid mapped parent generation")
            if mapping.get("role") == "cli":
                require(mapping.get("capture_id") is not None and mapping.get("operation_id") is None,
                        "CLI process mapping identifier mismatch")
            if mapping.get("role") == "git":
                require(mapping.get("capture_id") is None and mapping.get("operation_id") is not None,
                        "Git process mapping identifier mismatch")
        known_generations = host_generations | {
            (controller["pid"], controller["start_identity"]),
            (proof["namespace_host"]["pid"], proof["namespace_host"]["start_identity"])}
        require(all(mapping.get("parent_host") is None or
                    (mapping["parent_host"]["pid"], mapping["parent_host"]["start_identity"]) in known_generations
                    for mapping in mappings), "process mapping parent generation is unbound")
        cli_mappings = [item for item in mappings if item.get("role") == "cli"]
        require(len(cli_mappings) == len(case["steps"]), "CLI process mapping cardinality mismatch")
        require([item.get("capture_id") for item in cli_mappings] ==
                [item["id"] for item in case["steps"]], "CLI process mapping order mismatch")
        for capture, mapping in zip(case["steps"], cli_mappings):
            require(mapping.get("namespace") == capture.get("process_identity"),
                    "CLI namespace process identity mismatch")
            require(mapping.get("host", {}).get("pid", 0) > 0 and mapping.get("host", {}).get("start_identity"),
                    "CLI host process identity missing")
        run_git = [op for op in case.get("operations", []) if op.get("kind") == "git"]
        git_mappings = [item for item in mappings if item.get("role") == "git"]
        require([item.get("operation_id") for item in git_mappings] == [op.get("id") for op in run_git],
                "run Git process mapping mismatch")
        for operation, mapping in zip(run_git, git_mappings):
            require(mapping.get("namespace") == operation.get("process_identity"),
                    "Git namespace process identity mismatch")
        process_gens = {(p.get("host", {}).get("pid"), p.get("host", {}).get("start_identity"))
                        for p in mappings}
        cleanup_gens = {(p.get("host", {}).get("pid"), p.get("host", {}).get("start_identity"))
                        for p in proof.get("cleanup", {}).get("processes", [])}
        require(process_gens <= cleanup_gens, "mapped process absent from physical cleanup proof")
        report_cleanup_gens = {(p.get("pid"), p.get("start_identity")) for p in cleanup.get("processes", [])
                               if p.get("namespace_id") == case["namespace_id"]}
        require(process_gens == report_cleanup_gens, "report cleanup process coverage differs from root mappings")
        require(proof.get("cleanup", {}).get("complete") is True and
                proof["cleanup"].get("namespace_gone") is True, "physical cleanup proof incomplete")
        require(all(p.get("gone") is True and (p.get("reaped") is True or p.get("reaped") is None)
                    for p in proof["cleanup"].get("processes", [])), "process cleanup proof failed")
        waitable_hosts = {(item["host"]["pid"], item["host"]["start_identity"])
                          for item in mappings if item.get("waitable_by_auditor")}
        require(all(list(p) == ["host", "gone", "reaped"] and p.get("gone") is True and
                    (p.get("reaped") is True if (p.get("host", {}).get("pid"),
                                                  p.get("host", {}).get("start_identity")) in waitable_hosts
                     else p.get("reaped") is True or p.get("reaped") is None)
                    for p in proof["cleanup"].get("processes", [])), "process cleanup proof failed")
        require(all(list(p) == ["path", "absent"] and p.get("absent") is True
                    for p in proof["cleanup"].get("paths", [])),
                "owned path cleanup proof failed")
        report_paths = {p["path"] for p in cleanup.get("owned_paths", []) if p.get("namespace_id") == case["namespace_id"]}
        proof_paths = {p.get("path") for p in proof["cleanup"].get("paths", [])}
        require(report_paths == proof_paths, "physical cleanup path coverage differs from report")
        evidence_ids = set(proof.get("evidence_ids", [])) | set(proof["cleanup"].get("evidence_ids", []))
        require(evidence_ids <= set(artifact_ids), "case references missing public evidence artifact")
        require("process_mapping" in {artifact_kinds.get(i) for i in proof.get("evidence_ids", [])} and
                "cleanup" in {artifact_kinds.get(i) for i in proof["cleanup"].get("evidence_ids", [])},
                "case proof missing process/cleanup evidence")
    shared = bindings.get("shared_cleanup", {})
    require(list(shared) == ["processes", "paths", "complete", "evidence_ids"] and
            shared.get("complete") is True and isinstance(shared.get("evidence_ids"), list),
            "shared cleanup proof incomplete or malformed")
    shared_report_generations = {(process["pid"], process["start_identity"])
                                 for process in cleanup.get("processes", [])
                                 if process.get("namespace_id") is None}
    shared_proof_generations = {(process.get("host", {}).get("pid"),
                                 process.get("host", {}).get("start_identity"))
                                for process in shared.get("processes", [])}
    require(shared_report_generations == shared_proof_generations and
            all(list(process) == ["host", "gone", "reaped"] and process.get("gone") is True and
                process.get("reaped") in {True, None} and
                list(process.get("host", {})) == ["pid", "start_identity"] and
                process["host"].get("pid", 0) > 0 and process["host"].get("start_identity")
                for process in shared.get("processes", [])),
            "shared process cleanup proof does not join report generations")
    shared_report_paths = {path["path"] for path in cleanup.get("owned_paths", [])
                           if path.get("namespace_id") is None}
    shared_proof_paths = {path.get("path") for path in shared.get("paths", [])}
    require(shared_report_paths == shared_proof_paths and
            all(list(path) == ["path", "absent"] and os.path.isabs(path.get("path", "")) and
                path.get("absent") is True for path in shared.get("paths", [])),
            "shared path cleanup proof does not join report paths")
    case_generations = {(mapping["host"]["pid"], mapping["host"]["start_identity"])
                        for proof in bound_cases for mapping in proof.get("processes", [])}
    case_paths = {path["path"] for proof in bound_cases for path in proof.get("cleanup", {}).get("paths", [])}
    require(not (case_generations & shared_proof_generations) and not (case_paths & shared_proof_paths),
            "shared cleanup resource is assigned to a case")
    require(shared.get("evidence_ids") and set(shared["evidence_ids"]) <= set(artifact_ids) and
            "cleanup" in {artifact_kinds.get(evidence_id) for evidence_id in shared["evidence_ids"]},
            "shared cleanup evidence binding missing")
    for proof in bindings.get("git", []):
        require(list(proof) == ["case_id", "repository_key", "revision_a", "revision_b", "initial_moving",
                                "b_descends_from_a", "preparation_operation_ids", "advance_operation_ids",
                                "evidence_ids"], "Git proof schema order mismatch")
        require(proof.get("b_descends_from_a") is True, "root Git ancestry proof failed")
        require(proof.get("revision_a") != proof.get("revision_b") and
                re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", proof.get("revision_a", "")) and
                re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", proof.get("revision_b", "")),
                "invalid root Git proof revisions")
        require({artifact_kinds.get(i) for i in proof.get("evidence_ids", [])} >=
                {"git_objects", "git_operation"}, "Git proof missing object/operation evidence")
    controller_generations = {(proof["controller_host"]["pid"], proof["controller_host"]["start_identity"])
                              for proof in bound_cases}
    require(len(controller_generations) == len(bound_cases), "controller generation reused across cases")
    namespace_generations = {(proof["namespace_host"]["pid"], proof["namespace_host"]["start_identity"])
                             for proof in bound_cases}
    require(len(namespace_generations) == len(bound_cases), "namespace initialization generation reused across cases")
    require_git_coverage(manifest, report, bindings)
    validate_semantics(manifest, report)
    return True


def validate_initial_inputs(case_id, fixture, capture):
    initial = {item["path"]: item for item in capture["before"]["files"]}
    declared = {item["sandbox_path"]: item for item in fixture.get("files", [])}
    for path, item in declared.items():
        if path not in initial:
            continue
        expected = initial[path]
        require(expected.get("bytes_base64") is not None and
                expected.get("sha256") == item.get("sha256") and expected.get("mode") == item.get("mode"),
                f"{case_id}: initial snapshot does not match frozen fixture input")
    for path in set(fixture.get("config_files", [])) | set(fixture.get("marker_files", [])):
        observed = initial[path]
        if path not in declared:
            require(observed.get("bytes_base64") is None, f"{case_id}: undeclared input unexpectedly present")


def validate_marker_observations(case_id, case, fixture, operations):
    captures = {capture["id"]: capture for capture in case["steps"]}
    packages = {package["key"]: package for package in fixture.get("packages", [])}
    require(len({operation.get("id") for operation in operations}) == len(operations),
            f"{case_id}: duplicate marker observation ID")
    observed = {}
    for operation in operations:
        parts = operation.get("id", "").rsplit("-marker-", 1)
        require(len(parts) == 2 and parts[0] in captures, f"{case_id}: detached marker observation")
        capture_id, key = parts
        package = packages.get(key)
        require(package is not None and package.get("runtime") in {"server", "dual"} and package.get("id"),
                f"{case_id}: marker observation has no valid server package")
        path = f"/sandbox/markers/{key.lower()}.json"
        require(operation.get("id") == f"{capture_id}-marker-{key}" and
                operation.get("case_id") == case_id and operation.get("phase") == "run" and
                operation.get("namespace_id") == case.get("namespace_id") and operation.get("path") == path and
                path in fixture.get("marker_files", []), f"{case_id}: marker observation linkage mismatch")
        capture = captures[capture_id]
        actual = next(file for file in capture["after"]["files"] if file["path"] == path)
        expected, found = operation.get("expected_sha256"), operation.get("observed_sha256")
        capture_index = next(index for index, item in enumerate(case["steps"]) if item["id"] == capture_id)
        action = capture["argv"][1] if len(capture["argv"]) > 1 else None
        revision = "b" if case_id == "U01" and capture_index >= 3 else "a"
        expected_marker = {"id": package["id"], "revision": revision, "options": package.get("options", {})}
        require(expected == digest(canonical(expected_marker)),
                f"{case_id}: expected marker digest differs from frozen package inputs")
        require(re.fullmatch(r"[0-9a-f]{64}", expected) and
                (found is None or re.fullmatch(r"[0-9a-f]{64}", found)),
                f"{case_id}: marker observation digest syntax invalid")
        if action in {"list", "check", "update"}:
            require(found == expected == actual.get("sha256") and actual.get("bytes_base64") is not None,
                    f"{case_id}: observed marker digest differs from inventory snapshot")
        else:
            require(action == "add" and found == actual.get("sha256"),
                    f"{case_id}: add-only marker observation differs from snapshot")
            if found is not None:
                require(found == expected, f"{case_id}: present add-only marker contradicts expected digest")
        if actual.get("bytes_base64") is not None:
            marker_bytes = base64.b64decode(actual["bytes_base64"], validate=True)
            require(digest(marker_bytes) == found, f"{case_id}: observed marker file hash mismatch")
        require(isinstance(operation.get("elapsed_ms"), int) and 0 <= operation["elapsed_ms"] <= 5000,
                f"{case_id}: marker observation exceeded bounded wait")
        observed[(capture_id, key)] = operation
    for capture in case["steps"]:
        action = capture["argv"][1] if len(capture["argv"]) > 1 else None
        if action not in {"list", "check", "update"}:
            continue
        for package in fixture.get("packages", []):
            if package.get("runtime") in {"server", "dual"} and package.get("id") is not None:
                require((capture["id"], package["key"]) in observed,
                        f"{case_id}: inventory capture lacks required server marker observation")


def require_git_coverage(manifest, report, bindings):
    declared = {}
    for fixture in manifest["fixtures"]:
        for repo in fixture.get("repositories", []):
            declared[(fixture["case_id"], repo["key"])] = repo
    proofs = bindings.get("git", [])
    proof_map = {(proof.get("case_id"), proof.get("repository_key")): proof for proof in proofs}
    require(len(proof_map) == len(proofs) and set(proof_map) == set(declared),
            "root Git proof repository coverage mismatch")
    cases = {case["id"]: case for case in report["cases"]}
    preparation = {operation["id"]: operation for operation in manifest.get("preparation_operations", [])}
    require(len(preparation) == len(manifest.get("preparation_operations", [])), "duplicate preparation operation ID")
    run_operations = {}
    for case in report["cases"]:
        for operation in case.get("operations", []):
            if operation.get("kind") != "git":
                continue
            require(operation.get("id") not in run_operations, "duplicate run Git operation ID")
            run_operations[operation["id"]] = operation
            require(operation.get("case_id") == case["id"] and operation.get("phase") == "run" and
                    operation.get("namespace_id") == case["namespace_id"], "run Git operation case/namespace mismatch")
    expected_advances = {}
    for fixture in manifest["fixtures"]:
        for step in fixture.get("steps", []):
            advance = step.get("advance_before")
            if advance:
                expected_advances[(fixture["case_id"], advance["repository_key"])] = advance
    for proof in proofs:
        key = (proof["case_id"], proof["repository_key"])
        repo = declared[key]
        require(proof.get("revision_a") == repo["revision_a"] and
                proof.get("revision_b") == repo["revision_b"] and
                proof.get("initial_moving") == repo["initial_moving"], "Git proof differs from frozen revisions")
        prep_ids = [operation_id for operation_id, operation in preparation.items()
                    if operation.get("repository_key") == proof["repository_key"] and
                    operation.get("case_id") == proof["case_id"]]
        require(proof.get("preparation_operation_ids") == prep_ids,
                "Git proof preparation operations mismatch")
        advance = expected_advances.get(key)
        matching = [operation_id for operation_id, operation in run_operations.items()
                    if operation.get("case_id") == proof["case_id"] and
                    operation.get("repository_key") == proof["repository_key"]]
        require(proof.get("advance_operation_ids") == matching and len(matching) == (1 if advance else 0),
                "Git proof advance operation coverage mismatch")
        if advance:
            operation = run_operations[matching[0]]
            require(operation.get("before_revision") == advance["from"] and
                    operation.get("after_revision") == advance["to"] and
                    advance["from"] == repo["revision_a"] and advance["to"] == repo["revision_b"],
                    "runtime A-to-B revision differs from frozen advancement")
        require(set(proof.get("evidence_ids", [])) <= {a["id"] for a in bindings.get("artifacts", [])},
                "Git proof references missing evidence")
    require(set(run_operations) == {operation_id for proof in proofs
                                    for operation_id in proof.get("advance_operation_ids", [])},
            "unbound run Git operation")


def decoded(stream):
    return base64.b64decode(stream, validate=True).decode("utf-8")


def combined(capture):
    return decoded(capture["stdout_base64"]) + decoded(capture["stderr_base64"])


def paths_to_bytes(snapshot):
    return {item["path"]: item["bytes_base64"] for item in snapshot["files"]}


def snapshot_bytes(snapshot):
    return {path: None if encoded is None else base64.b64decode(encoded, validate=True)
            for path, encoded in paths_to_bytes(snapshot).items()}


def parse_config(data):
    if data is None:
        return None
    source, result = data.decode("utf-8"), []
    i, quote, escape = 0, False, False
    while i < len(source):
        char = source[i]
        if quote:
            result.append(char)
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                quote = False
            i += 1
            continue
        if char == '"':
            quote = True
            result.append(char)
            i += 1
            continue
        if source.startswith("//", i):
            end = source.find("\n", i)
            if end < 0:
                break
            result.append("\n")
            i = end + 1
            continue
        if source.startswith("/*", i):
            end = source.find("*/", i + 2)
            require(end >= 0, "unterminated public JSONC comment")
            result.extend("\n" for char in source[i:end + 2] if char == "\n")
            i = end + 2
            continue
        result.append(char)
        i += 1
    return json.loads(re.sub(r",\s*([}\]])", r"\1", "".join(result)))


def target_in(entries, target):
    return [entry for entry in (entries or []) if entry == target or
            (isinstance(entry, dict) and entry.get("package") == target)]


def config_without_plugins(data):
    config = parse_config(data)
    if config is None:
        return None
    config.pop("plugins", None)
    return config


def comment_tokens(data):
    if data is None:
        return []
    source, result = data.decode("utf-8"), []
    i, quote, escape = 0, False, False
    while i < len(source):
        char = source[i]
        if quote:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                quote = False
            i += 1
            continue
        if char == '"':
            quote = True
            i += 1
            continue
        if source.startswith("//", i):
            end = source.find("\n", i)
            end = len(source) if end < 0 else end
            result.append(source[i:end])
            i = end
            continue
        if source.startswith("/*", i):
            end = source.find("*/", i + 2)
            if end < 0:
                return result
            result.append(source[i:end + 2])
            i = end + 2
            continue
        i += 1
    return result


def chosen_config_path(fixture, capture, kind):
    paths = fixture.get("config_files", [])
    candidates = [path for path in paths if (path.endswith("/cli.json") if kind == "tui" else
                                              path.endswith("/opencode.json") or
                                              path.endswith("/opencode.jsonc"))]
    before, after = snapshot_bytes(capture["before"]), snapshot_bytes(capture["after"])
    changed = next((path for path in candidates if before[path] != after[path]), None)
    if changed:
        return changed
    existing = next((path for path in candidates if after[path] is not None), None)
    if existing:
        return existing
    return next((path for path in candidates if path.endswith("/opencode.json") and "/.opencode/" not in path),
                candidates[0] if candidates else "")


def render_list(fixture, case_id):
    rows = []
    for package in fixture.get("packages", []):
        key = package.get("key")
        package_id = package.get("id") or "-"
        version = package_version(package, fixture, updated=case_id in {"U01", "U02"})
        if package.get("runtime") == "server" and version == "local":
            source = package.get("server_path") or "-"
        elif package.get("runtime") == "tui" and package.get("target", "").startswith("/"):
            source = package.get("tui_directory") or package["target"]
        else:
            source = package.get("target") or "-"
        rows.append((package_id, version, source))
    rows.sort(key=lambda row: (row[0], row[2]))
    if not rows:
        return "No plugins found\n"
    id_width = max(len("ID"), *(len(row[0]) for row in rows))
    version_width = max(len("VERSION"), *(len(row[1]) for row in rows))
    lines = [f"{'ID':<{id_width}}  {'VERSION':<{version_width}}  SOURCE"]
    lines.extend(f"{plugin_id:<{id_width}}  {version:<{version_width}}  {source}"
                 for plugin_id, version, source in rows)
    return "\n".join(lines) + "\n"


def package_version(package, fixture, updated=False):
    if package.get("version") is not None:
        version = package["version"]
        if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", version):
            if updated:
                repo = next((item for item in fixture.get("repositories", [])
                             if item["key"] == package.get("repository_key")), None)
                return (repo["revision_b"] if repo else "b" * 40)[:7]
            return version[:7]
        return version
    revision = package.get("revision")
    if package.get("repository_key"):
        repo = next((item for item in fixture.get("repositories", [])
                     if item["key"] == package["repository_key"]), None)
        if repo:
            revision = repo["revision_b"] if updated else repo["revision_a"]
    if updated and package.get("repository_key") is None:
        revision = "b" * 40
    return revision[:7] if revision else "-"


def render_check(fixture, target=None, status="current", updated=False):
    packages = [package for package in fixture.get("packages", [])
                if package.get("runtime") in {"server", "dual", "tui"} and
                package.get("version") != "local" and
                (target is None or package.get("target") == target)]
    server = []
    tui = []
    for package in packages:
        if package.get("runtime") == "tui":
            tui.append((package.get("target"), package_version(package, fixture, updated), status))
            continue
        name = package.get("id") or package.get("target")
        server.append((name, package_version(package, fixture, updated), status))
    lines = []
    if server:
        lines.extend(["Server"] + [f"  {name}{' ' + version if version != '-' else ''} ({state})"
                                    for name, version, state in
                                    sorted(server)])
    if tui:
        lines.extend(["TUI"] + [f"  {name}{' ' + version if version != '-' else ''} ({state})"
                                for name, version, state in sorted(tui)])
    return "\n".join(lines) + "\n" if lines else "No package plugins found\n"


def validate_config_semantics(case_id, fixture, captures):
    config_paths = fixture.get("config_files", [])
    if not config_paths:
        return
    server_paths = [path for path in config_paths if path.endswith("/opencode.json") or
                    path.endswith("/opencode.jsonc")]
    cli_paths = [path for path in config_paths if path.endswith("/cli.json")]
    if case_id.startswith("C01-"):
        suffix, nested = {"C01-01": ("/opencode.json", False), "C01-02": ("/opencode.jsonc", False),
                          "C01-03": ("/.opencode/opencode.json", True),
                          "C01-04": ("/.opencode/opencode.jsonc", True)}[case_id]
        before, after = snapshot_bytes(captures[0]["before"]), snapshot_bytes(captures[0]["after"])
        selected = next((path for path in server_paths if path.endswith(suffix) and
                         (("/.opencode/" in path) is nested)), None)
        require(selected and before[selected] is not None and after[selected] != before[selected],
                f"{case_id}: selected config path not written")
        require(all(before[path] is None for path in server_paths if path != selected) and
                all(after[path] == before[path] for path in config_paths if path != selected),
                f"{case_id}: config precedence fixture/effect mismatch")
    if case_id == "C02":
        before, after = snapshot_bytes(captures[0]["before"]), snapshot_bytes(captures[0]["after"])
        selected = next((path for path in server_paths if path.endswith("/opencode.json") and
                         "/.opencode/" not in path), None)
        require(len([path for path in server_paths if before[path] is not None]) == 4 and selected and
                after[selected] != before[selected], "C02: highest-precedence config not updated")
        require(all(after[path] == before[path] for path in config_paths if path != selected),
                "C02: lower-precedence configuration changed")
        old_text, new_text = before[selected].decode(), after[selected].decode()
        comments = re.findall(r"(?m)^\s*(?://.*|/\*.*?\*/)", old_text)
        require(comments and all(comment in new_text for comment in comments), "C02: JSONC comments were not preserved")
        require(config_without_plugins(before[selected]) == config_without_plugins(after[selected]),
                "C02: unrelated config values changed")
    if case_id == "C03":
        require(all(paths_to_bytes(capture["before"]) == paths_to_bytes(capture["after"])
                    for capture in captures), "C03: duplicate changed config bytes/options")
        target = captures[0]["argv"][-1]
        for path in server_paths:
            config = parse_config(snapshot_bytes(captures[0]["after"])[path])
            if config is not None and config.get("plugins"):
                require(any(isinstance(entry, dict) and entry.get("name") == target and
                            entry.get("options", {}).get("tag") == "kept" for entry in config["plugins"]),
                        "C03: original options were not retained")
    if case_id in {"C05", "R01"}:
        require(all(paths_to_bytes(capture["before"]) == paths_to_bytes(capture["after"])
                    for capture in captures), f"{case_id}: disk configuration changed")
    if case_id in {"C04-01", "C04-02", "C04-03", "C04-04", "C04-05", "R05"}:
        require(paths_to_bytes(captures[0]["before"]) == paths_to_bytes(captures[0]["after"]),
                f"{case_id}: rejected config mutation changed bytes")
    if case_id in {"A01", "A02", "A03", "A07", "C01-01", "C01-02", "C01-03", "C01-04", "C02"}:
        target = captures[0]["argv"][-1]
        candidates = cli_paths if case_id == "A02" else server_paths
        after = snapshot_bytes(captures[0]["after"])
        active = next((path for path in candidates if after[path] is not None), None)
        require(active is not None, f"{case_id}: target not admitted")
        config = parse_config(after[active])
        require(len(target_in(config.get("plugins", []), target)) == 1,
                f"{case_id}: target admission cardinality mismatch")
        prior = snapshot_bytes(captures[0]["before"])[active]
        prior_values = config_without_plugins(prior)
        require((prior_values if prior_values is not None else {}) == config_without_plugins(after[active]),
                f"{case_id}: unrelated config values changed during admission")
    if case_id == "A02":
        target = captures[0]["argv"][-1]
        config = parse_config(snapshot_bytes(captures[1]["after"])[active])
        require(len(target_in(config.get("plugins", []), target)) == 1,
                "A02: repeated TUI plugin duplicated config")
        require(paths_to_bytes(captures[1]["before"]) == paths_to_bytes(captures[1]["after"]),
                "A02: repeated TUI add changed config bytes")
    if case_id == "A01":
        require(paths_to_bytes(captures[1]["before"]) == paths_to_bytes(captures[1]["after"]),
                "A01: duplicate server add changed config bytes")
    if case_id == "A03":
        require(all(paths_to_bytes(capture["before"])[path] is None and
                    paths_to_bytes(capture["after"])[path] is None
                    for capture in captures for path in cli_paths),
                "A03: dual plugin incorrectly added to CLI TUI config")
    if case_id in {"R02", "R03", "R04"}:
        target = captures[0]["argv"][-1]
        before, after = snapshot_bytes(captures[0]["before"]), snapshot_bytes(captures[0]["after"])
        for path in config_paths:
            old, new = parse_config(before[path]), parse_config(after[path])
            if old is None:
                require(new is None, f"{case_id}: remove created absent config")
                continue
            old_entries, new_entries = old.get("plugins", []), new.get("plugins", [])
            require(not target_in(new_entries, target) and
                    len(new_entries) == len(old_entries) - len(target_in(old_entries, target)),
                    f"{case_id}: remove did not remove all exact matches")
            expected = dict(old)
            expected["plugins"] = [entry for entry in old_entries if not target_in([entry], target)]
            require(new == expected,
                    f"{case_id}: remove changed unrelated config values")
            require(all(comment in (after[path] or b"").decode("utf-8")
                        for comment in comment_tokens(before[path])),
                    f"{case_id}: remove did not preserve JSONC comments")
    if case_id in {"A05", "A06", "A04"}:
        require(all(paths_to_bytes(capture["before"]) == paths_to_bytes(capture["after"])
                    for capture in captures), f"{case_id}: rejected add changed config")


def validate_case_semantics(case_id, fixture, captures):
    """Check outcomes whose public channel/status/result is specified."""
    actions = expected_actions(case_id)
    for capture, action in zip(captures, actions):
        require(capture.get("argv", [])[:len(action)] == action,
                f"{case_id}: CLI action differs from the public scenario")
    require([capture.get("exit_code") for capture in captures] == expected_statuses(case_id),
            f"{case_id}: CLI exit status sequence mismatch")
    validate_config_semantics(case_id, fixture, captures)
    for capture, step in zip(captures, fixture["steps"]):
        require(capture.get("argv") == step.get("argv"), f"{case_id}: argv differs from frozen step")
    for index, step in enumerate(fixture["steps"]):
        expected = expected_argv(case_id, fixture, index)
        if expected is not None:
            require(step.get("argv") == expected, f"{case_id}: frozen CLI argv differs from public matrix")
    if case_id == "A06":
        require(fixture["steps"][0]["argv"] == ["plugin", "add", "git+file:///sandbox/git/absent#moving"],
                "A06: absent local Git target differs from public matrix")
    if case_id == "P01":
        capture = captures[0]
        require(capture["exit_code"] == 0 and decoded(capture["stderr_base64"]) == "",
                "P01: help command failed")
        require(decoded(capture["stdout_base64"]), "P01: help output missing")
    if case_id == "A04":
        capture = captures[0]
        expected = f"Plugin package has no server or TUI entrypoint: {capture['argv'][-1]}\n"
        require(capture["exit_code"] == 1 and decoded(capture["stdout_base64"]) == "" and
                expected.rstrip() in decoded(capture["stderr_base64"]),
                "A04: public no-entrypoint failure mismatch")
    if case_id in {"A01", "A03", "A07", "C01-01", "C01-02", "C01-03", "C01-04", "C02", "U01", "U02", "E01"}:
        capture = captures[0]
        target = capture["argv"][-1]
        path = chosen_config_path(fixture, capture, "server") or "PATH"
        expected = f'Plugin "{target}" installed and added to {path}\n'
        require(decoded(capture["stdout_base64"]) == expected and decoded(capture["stderr_base64"]) == "",
                f"{case_id}: server add success message mismatch")
    if case_id == "A01":
        target = captures[1]["argv"][-1]
        require(decoded(captures[1]["stdout_base64"]) ==
                f'Plugin "{target}" is already configured in {chosen_config_path(fixture, captures[1], "server") or "PATH"}\n' and
                decoded(captures[1]["stderr_base64"]) == "", "A01: exact duplicate message mismatch")
    if case_id == "C03":
        target = captures[0]["argv"][-1]
        expected = f'Plugin "{target}" is already configured in {chosen_config_path(fixture, captures[0], "server") or "PATH"}\n'
        require(decoded(captures[0]["stdout_base64"]) == expected and
                decoded(captures[0]["stderr_base64"]) == "", "C03: exact duplicate message mismatch")
    if case_id == "A02":
        for capture in captures[:2]:
            target = capture["argv"][-1]
            require(decoded(capture["stdout_base64"]) ==
                    f'TUI plugin "{target}" installed and added to {chosen_config_path(fixture, capture, "tui") or "G/cli.json"}\n' and
                    decoded(capture["stderr_base64"]) == "", "A02: TUI add message mismatch")
    if case_id in {"A01", "A02", "A03", "A07", "C03", "E01", "L02", "L03", "L04", "K02", "U01", "U02"}:
        list_capture = captures[-1] if case_id in {"A01", "A02", "A03", "A07", "C03", "E01"} else None
        if case_id in {"L02", "L03", "L04"}:
            list_capture = captures[0]
        if case_id == "K02":
            # Check rows are exercised separately; no list invocation in this case.
            list_capture = None
        if case_id in {"U01", "U02"}:
            list_capture = captures[5]
        if list_capture:
            actual = decoded(list_capture["stdout_base64"])
            if list_capture["argv"][-1:] == ["--builtin"]:
                require("opencode.plan" in actual and "builtin" in actual and
                        decoded(list_capture["stderr_base64"]) == "", "L04: builtin inventory sentinel missing")
            else:
                require(actual == render_list(fixture, case_id) and decoded(list_capture["stderr_base64"]) == "",
                        f"{case_id}: inventory formatting mismatch")
    if case_id == "L01":
        require(decoded(captures[0]["stdout_base64"]) == "No plugins found\n" and
                decoded(captures[0]["stderr_base64"]) == "", "L01: empty list message mismatch")
    if case_id == "C05":
        require(decoded(captures[0]["stdout_base64"]) == "No plugins found\n",
                "C05: environment overlay did not hide disk TUI plugin")
    if case_id in {"R02", "R03", "R04"}:
        target = captures[0]["argv"][-1]
        message = decoded(captures[0]["stdout_base64"])
        before = snapshot_bytes(captures[0]["before"])
        present = [path for path in fixture.get("config_files", []) if before[path] is not None and
                   target_in(parse_config(before[path]).get("plugins", []), target)]
        server = [path for path in present if path.endswith("/opencode.json") or path.endswith("/opencode.jsonc")]
        ordered = server + [path for path in present if path.endswith("/cli.json")]
        locations = [message.find(path) for path in ordered]
        require(message.startswith(f'Plugin "{target}" removed from ') and
                all(path in message for path in ordered) and locations == sorted(locations) and
                decoded(captures[0]["stderr_base64"]) == "", f"{case_id}: removal success paths/message mismatch")
    if case_id in {"R01", "R03"}:
        target = captures[-1]["argv"][-1]
        require(decoded(captures[-1]["stderr_base64"]) == "" and
                decoded(captures[-1]["stdout_base64"]) == f'Plugin "{target}" is not configured\n',
                f"{case_id}: not-configured message mismatch")
    if case_id == "A05":
        for capture in captures:
            require(capture["exit_code"] == 1 and decoded(capture["stdout_base64"]) == "" and
                    "Plugin target must be an npm registry package or Git package specifier" in
                    decoded(capture["stderr_base64"]),
                    "A05: invalid target rejection mismatch")
    if case_id in {f"C04-{n:02d}" for n in range(1, 6)} or case_id == "R05":
        capture = captures[0]
        expected = ("Invalid global configuration:" if case_id in {"C04-01", "C04-02", "C04-03", "R05"}
                    else "Invalid plugins configuration:")
        require(capture["exit_code"] == 1 and decoded(capture["stdout_base64"]) == "" and
                expected in decoded(capture["stderr_base64"]) and
                (not fixture.get("config_files") or fixture["config_files"][0] in decoded(capture["stderr_base64"])),
                f"{case_id}: rejected configuration diagnostic mismatch")
    if case_id == "A06":
        require(captures[0]["exit_code"] == 1 and decoded(captures[0]["stdout_base64"]) == "" and
                decoded(captures[0]["stderr_base64"]) != "", "A06: failed local Git installation not reported")
    if case_id == "K03":
        check, update = captures
        require(check["exit_code"] == 1 and "(check failed)\n" in decoded(check["stdout_base64"]),
                "K03: missing mutable TUI check did not fail")
        require(decoded(check["stdout_base64"]) ==
                render_check(fixture, target=check["argv"][-1], status="check failed"),
                "K03: missing TUI check row mismatch")
        require(update["exit_code"] == 1 and decoded(update["stdout_base64"]) ==
                "No plugin updates available\n", "K03: missing TUI update stdout mismatch")
        require("Failed to check TUI plugin \"" in decoded(update["stderr_base64"]) and
                "Package is not installed:" in decoded(update["stderr_base64"]),
                "K03: missing TUI update cause mismatch")
    if case_id == "K04":
        for capture in captures:
            target = capture["argv"][-1]
            require(capture["exit_code"] == 1 and decoded(capture["stdout_base64"]) == "" and
                    f"Plugin is not configured: {target}" in decoded(capture["stderr_base64"]),
                    "K04: unknown selection failure mismatch")
    if case_id == "E01":
        add, listing, check = captures
        require(add["exit_code"] == 0 and decoded(add["stderr_base64"]) == "",
                "E01: failed definition was not admitted ordinarily")
        require(listing["exit_code"] == 0 and decoded(listing["stderr_base64"]) == "",
                "E01: failed definition list was not ordinary")
        require(check["exit_code"] == 1 and decoded(check["stderr_base64"]) == "",
                "E01: immutable failed definition check status mismatch")
        target = check["argv"][-1]
        package = next(package for package in fixture["packages"] if package["key"] == "F")
        expected = f"Server\n  {target} {package['revision'][:7]} (check failed)\n"
        require(decoded(check["stdout_base64"]) == expected,
                "E01: immutable failed definition check message mismatch")
    if case_id == "K01":
        require(decoded(captures[0]["stdout_base64"]) == "No package plugins found\n" and
                decoded(captures[1]["stdout_base64"]) == "No plugin updates available\n",
                "K01: local plugin exclusion/update output mismatch")
    if case_id == "K02":
        expected = [render_check(fixture),
                    render_check(fixture, captures[1]["argv"][-1]),
                    render_check(fixture, captures[2]["argv"][-1]),
                    "No plugin updates available\n"]
        require([decoded(capture["stdout_base64"]) for capture in captures] == expected and
                all(decoded(capture["stderr_base64"]) == "" for capture in captures),
                "K02: current package check/update output mismatch")
    if case_id in {"U01", "U02"}:
        require([capture["exit_code"] for capture in captures] == [0, 0, 0, 0, 0, 0],
                f"{case_id}: update lifecycle exit status mismatch")
        target = captures[0]["argv"][-1]
        expected = [None,
                    render_check(fixture, target, status="current"),
                    render_check(fixture, target, status="update available"),
                    (f'Updated Server plugin "fixture.server"\n' if case_id == "U01" else
                     f'Updated TUI plugin "{target}"\n'),
                    render_check(fixture, target, status="current", updated=True),
                    render_list(fixture, case_id)]
        require([decoded(capture["stdout_base64"]) for capture in captures[1:]] == expected[1:] and
                all(decoded(capture["stderr_base64"]) == "" for capture in captures),
                f"{case_id}: frozen A-to-B check/update output mismatch")
    if case_id.endswith("-01") and case_id.startswith("C04-") or case_id == "R05":
        # Failed mutations must preserve every declared config byte.
        for capture in captures:
            require(paths_to_bytes(capture["before"]) == paths_to_bytes(capture["after"]),
                    f"{case_id}: rejected configuration mutation changed bytes")
    for capture in captures:
        after = paths_to_bytes(capture["after"])
        for marker in fixture.get("marker_files", []):
            if marker.endswith("-tui.json"):
                require(after.get(marker) is None, f"{case_id}: TUI entrypoint was evaluated")
        validate_markers(case_id, fixture, capture, captures.index(capture))


def expected_actions(case_id):
    table = {
        "P01": ["plugin"], "A01": ["plugin add", "plugin add", "plugin list"],
        "A02": ["plugin add", "plugin add", "plugin list"],
        "A03": ["plugin add", "plugin list"], "A04": ["plugin add"],
        "A05": ["plugin add"] * 3, "A06": ["plugin add"], "A07": ["plugin add", "plugin list"],
        **{f"C01-{n:02d}": ["plugin add"] for n in range(1, 5)},
        "C02": ["plugin add"], "C03": ["plugin add", "plugin list"],
        **{f"C04-{n:02d}": ["plugin add"] for n in range(1, 6)}, "C05": ["plugin list"],
        "R01": ["plugin remove"], "R02": ["plugin remove"],
        "R03": ["plugin remove", "plugin remove"], "R04": ["plugin remove"],
        "R05": ["plugin remove"],
        "L01": ["plugin list"], "L02": ["plugin list"], "L03": ["plugin list"],
        "L04": ["plugin list", "plugin list --builtin"],
        "K01": ["plugin check", "plugin update"],
        "K02": ["plugin check", "plugin check", "plugin check", "plugin update"],
        "K03": ["plugin check", "plugin update"], "K04": ["plugin check", "plugin update"],
        "U01": ["plugin add", "plugin check", "plugin check", "plugin update", "plugin check", "plugin list"],
        "U02": ["plugin add", "plugin check", "plugin check", "plugin update", "plugin check", "plugin list"],
        "E01": ["plugin add", "plugin list", "plugin check"],
    }
    return [part.split() for part in table[case_id]]


def expected_argv(case_id, fixture, index):
    action = expected_actions(case_id)[index]
    packages = {package["key"]: package for package in fixture.get("packages", [])}
    key_by_case = {"A01": "S", "A02": "T", "A03": "D", "A04": "N", "A07": "Q",
                   "C02": "S", "C03": "S", "E01": "F", "U01": "S", "U02": "T"}
    if case_id.startswith("C01-") or case_id.startswith("C04-"):
        key_by_case[case_id] = "S"
    if case_id == "A05":
        return action + [["./local", "file:/sandbox/local", "https://example.invalid/plugin.tgz"][index]]
    if case_id == "A06":
        return action + ["git+file:///sandbox/git/absent#moving"]
    if case_id.startswith("R"):
        return action + ["fixture-absent@1.0.0" if case_id == "R01" else "fixture-remove@1.0.0"]
    if case_id == "K04":
        return action + ["fixture-absent@1.0.0"]
    if case_id == "K02" and index in {1, 2}:
        key = "S" if index == 1 else "T"
        return action + [packages[key]["target"]]
    if case_id == "K03":
        return action + ["fixture-uninstalled@latest"]
    key = key_by_case.get(case_id)
    if case_id == "U01":
        key = "S"
    if case_id == "U02":
        key = "T"
    if key and action[1] not in {"list"}:
        package = packages.get(key)
        if package is None:
            return None
        if case_id in {"A01", "A02"} and index == 2:
            return action
        if case_id in {"A04", "A03", "A07", "A01", "A02", "C01-01", "C01-02", "C01-03", "C01-04",
                       "C02", "C03", "C04-01", "C04-02", "C04-03", "C04-04", "C04-05", "E01",
                       "U01", "U02"} and action[1] == "add":
            return action + [package["target"]]
        if case_id == "E01" and action[1] == "check":
            return action + [package["target"]]
        if case_id == "U01" and action[1] in {"check", "update"} and index != 5:
            return action + [package["target"]]
        if case_id == "U02" and action[1] in {"check", "update"} and index != 5:
            return action + [package["target"]]
    if case_id == "K01" or (case_id == "K02" and index in {0, 3}):
        return action
    if case_id in {"P01", "L01", "L02", "L03", "L04", "C05"}:
        return action
    if case_id == "L04" and index == 1:
        return action + ["--builtin"]
    if case_id in {"A01", "A02", "A03", "A07", "C01-01", "C01-02", "C01-03", "C01-04",
                   "C02", "C03", "C04-01", "C04-02", "C04-03", "C04-04", "C04-05", "E01",
                   "U01", "U02"} and action[1] == "list":
        return action
    return None


def expected_statuses(case_id):
    table = {
        "P01": [0], "A01": [0, 0, 0], "A02": [0, 0, 0], "A03": [0, 0],
        "A04": [1], "A05": [1, 1, 1], "A06": [1], "A07": [0, 0],
        **{f"C01-{n:02d}": [0] for n in range(1, 5)}, "C02": [0], "C03": [0, 0],
        **{f"C04-{n:02d}": [1] for n in range(1, 6)}, "C05": [0],
        "R01": [0], "R02": [0], "R03": [0, 0], "R04": [0], "R05": [1],
        "L01": [0], "L02": [0], "L03": [0], "L04": [0, 0],
        "K01": [0, 0], "K02": [0, 0, 0, 0], "K03": [1, 1], "K04": [1, 1],
        "U01": [0] * 6, "U02": [0] * 6, "E01": [0, 0, 1],
    }
    return table[case_id]


def validate_markers(case_id, fixture, capture, capture_index):
    files = paths_to_bytes(capture["after"])
    expected_setup = (case_id in {"A01", "A03", "A07", "C02", "C03", "U01", "L02"} or
                      case_id.startswith("C01-"))
    for package in fixture.get("packages", []):
        key = package["key"].lower()
        marker_path = next((path for path in fixture.get("marker_files", [])
                            if path.endswith("/" + key + ".json")), None)
        if marker_path is None:
            continue
        data = files.get(marker_path)
        if package.get("runtime") not in {"server", "dual"} or not package.get("id") or not expected_setup:
            require(data is None, f"{case_id}: non-server/invalid package ran setup")
            continue
        if case_id in {"U01", "U02"} and capture_index >= 4:
            revision = "b"
        else:
            revision = "a"
        require(data is not None, f"{case_id}: expected server setup marker absent")
        marker = json.loads(base64.b64decode(data, validate=True))
        expected = {"id": package["id"], "revision": revision, "options": package.get("options", {})}
        require(marker == expected, f"{case_id}: setup marker does not match frozen package/revision/options")
        require(base64.b64decode(data, validate=True) == canonical(expected),
                f"{case_id}: setup marker bytes are not canonical")


def adjudicate_paths():
    names = (
        "OPENCODE_M0R1_PLUGIN_CAPTURE_REPORT",
        "OPENCODE_M0R1_PLUGIN_FIXTURE_MANIFEST",
        "OPENCODE_M0R1_PLUGIN_FIXTURE_MANIFEST_SHA256",
        "OPENCODE_M0R1_PLUGIN_EVIDENCE_BINDINGS",
    )
    values = {name: os.environ.get(name) for name in names}
    missing = [name for name, value in values.items() if not value]
    require(not missing, "missing mandatory evidence inputs: " + ", ".join(missing))
    manifest, manifest_raw = read_json(values[names[1]])
    report, report_raw = read_json(values[names[0]])
    bindings, binding_raw = read_json(values[names[3]])
    require(os.path.isabs(values[names[1]]) and os.path.isabs(values[names[0]]) and
            os.path.isabs(values[names[3]]), "evidence input paths must be absolute")
    require(re.fullmatch(r"[0-9a-f]{64}", values[names[2]]) is not None,
            "manifest digest syntax invalid")
    require(values[names[2]] == FROZEN_FIXTURE_SHA256, "fixture digest is not the frozen root digest")
    fixtures = validate_manifest(manifest, manifest_raw, values[names[2]])
    del fixtures
    require(bindings.get("report", {}).get("path") == values[names[0]], "report path binding mismatch")
    require(bindings.get("fixture_manifest", {}).get("path") == values[names[1]],
            "fixture path binding mismatch")
    return validate_report(report, report_raw, manifest, manifest_raw, bindings, binding_raw)


def synthetic_fixture():
    """A fresh, authored public-data fixture used as validator self-check input."""
    fixtures = []
    for cid in CASE_IDS:
        packages = synthetic_packages(cid)
        fixture = {"case_id": cid, "provenance": "owned_synthetic", "files": [],
                   "repositories": [], "packages": packages, "config_files": synthetic_config_paths(),
                   "marker_files": synthetic_marker_paths(packages), "steps": []}
        fixture["repositories"] = synthetic_repositories(cid, fixture["packages"])
        fixture["files"] = synthetic_input_files(cid, fixture["packages"], synthetic_initial_configs(cid))
        fixture["steps"] = [{"id": f"{cid}-{n:02d}",
                             "argv": expected_argv(cid, fixture, n - 1) or expected_actions(cid)[n - 1] + ["package"],
                             "advance_before": None} for n in range(1, CASE_COUNTS[cid] + 1)]
        if cid in {"U01", "U02"}:
            repo = fixture["repositories"][0]
            fixture["steps"][2]["advance_before"] = {"repository_key": repo["key"],
                                                       "from": repo["revision_a"], "to": repo["revision_b"]}
        fixtures.append(fixture)
    preparation_operations = []
    for fixture in fixtures:
        for index, repo in enumerate(fixture["repositories"], 1):
            preparation_operations.append(synthetic_git_operation(
                f"{fixture['case_id']}-PREP-{index:02d}", fixture["case_id"], "prepare", None, repo,
                None, repo["revision_a"], 4000 + index, f"prep-{fixture['case_id']}-{index}"))
    return {
        "schema_version": 1, "task": TASK, "baseline_commit": BASELINE,
        "fixtures": fixtures,
        "preparation_operations": preparation_operations,
    }


def synthetic_config_paths():
    return ["/sandbox/config/opencode.json", "/sandbox/config/opencode.jsonc",
            "/sandbox/config/.opencode/opencode.json", "/sandbox/config/.opencode/opencode.jsonc",
            "/sandbox/config/cli.json"]


def synthetic_marker_paths(packages):
    result = []
    for package in packages:
        if package["key"] in {"S", "Q", "J", "TS"}:
            result.append(f"/sandbox/markers/{package['key'].lower()}.json")
        if package["key"] == "D":
            result.extend(["/sandbox/markers/d-tui.json", "/sandbox/markers/d.json"])
        if package["runtime"] == "tui":
            result.append(f"/sandbox/markers/{package['key'].lower()}-tui.json")
    return sorted(set(result))


def synthetic_initial_configs(case_id):
    paths = synthetic_config_paths()
    configs = {}
    def json_bytes(value):
        return canonical(value)
    if case_id.startswith("C01-"):
        selected = {"C01-01": paths[0], "C01-02": paths[1],
                    "C01-03": paths[2], "C01-04": paths[3]}[case_id]
        configs[selected] = json_bytes({"untouched": "keep", "plugins": []})
    if case_id == "C02":
        for index, path in enumerate(paths[:4]):
            configs[path] = f"// keep comment {index}\n".encode() + json_bytes({"untouched": index, "plugins": []})
    if case_id == "C03":
        target = synthetic_packages(case_id)[0]["target"]
        configs[paths[0]] = json_bytes({"untouched": "keep", "plugins": [{"package": target, "options": {"tag": "kept"}}]})
    if case_id.startswith("C04-"):
        configs[paths[0]] = {"C04-01": b"{\n", "C04-02": b"[]\n", "C04-03": b"null\n",
                             "C04-04": b'{"plugins":{}}\n', "C04-05": b'{"plugins":"x"}\n'}[case_id]
    if case_id == "C05":
        target = synthetic_packages(case_id)[0]["target"]
        configs[paths[4]] = json_bytes({"plugins": [target]})
    if case_id == "R02":
        target = "fixture-remove@1.0.0"
        duplicates = [target, {"package": target, "options": {"keep": True}},
                      {"name": target, "options": {"retain": True}}, "unrelated"]
        configs[paths[1]] = b"// server comment\n" + json_bytes({"untouched": 1, "plugins": duplicates})
        configs[paths[4]] = b"// cli comment\n" + json_bytes({"untouched": 2, "plugins": duplicates})
    if case_id == "R03":
        configs[paths[0]] = json_bytes({"plugins": ["fixture-remove@1.0.0", "unrelated"]})
    if case_id == "R04":
        configs[paths[4]] = json_bytes({"plugins": ["fixture-remove@1.0.0", "unrelated"]})
    if case_id == "R05":
        configs[paths[0]] = b"{\n"
    if case_id == "L02":
        packages = synthetic_packages(case_id)
        configs[paths[0]] = json_bytes({"plugins": [{"name": package["target"], "options": package["options"]}
                                                  for package in packages]})
    if case_id == "K01":
        configs[paths[0]] = json_bytes({"plugins": [synthetic_packages(case_id)[0]["target"]]})
    if case_id == "K02":
        configs[paths[0]] = json_bytes({"plugins": [synthetic_packages(case_id)[0]["target"]]})
        configs[paths[4]] = json_bytes({"plugins": [synthetic_packages(case_id)[1]["target"]]})
    if case_id == "K03":
        configs[paths[4]] = json_bytes({"plugins": ["fixture-uninstalled@latest"]})
    return configs


def synthetic_input_files(case_id, packages, configs):
    result = []
    for index, (path, data) in enumerate(sorted(configs.items())):
        result.append({"source_path": f"/tmp/synthetic/{case_id}/input-{index:02d}", "sandbox_path": path,
                       "mode": 420, "sha256": digest(data), "origin": "owned_synthetic"})
    for package in packages:
        if package["preparation"] == "seeded_installed":
            data = f"synthetic seed {case_id} {package['key']}\n".encode()
            result.append({"source_path": f"/tmp/synthetic/{case_id}/seed-{package['key']}",
                           "sandbox_path": f"/sandbox/cache/{case_id}/{package['key']}.seed",
                           "mode": 420, "sha256": digest(data), "origin": "owned_synthetic"})
        if package.get("server_path"):
            data = f"synthetic local entrypoint {package['key']}\n".encode()
            result.append({"source_path": f"/tmp/synthetic/{case_id}/{package['key']}-entry",
                           "sandbox_path": package["server_path"], "mode": 420,
                           "sha256": digest(data), "origin": "owned_synthetic"})
    return result


def encode_snapshot(fixture, state):
    paths = sorted(set(fixture["config_files"] + fixture["marker_files"]))
    files = []
    for path in paths:
        entry = state.get(path)
        data = entry["bytes"] if entry else None
        files.append({"path": path, "mode": entry["mode"] if entry else None,
                      "bytes_base64": base64.b64encode(data).decode() if data is not None else None,
                      "sha256": digest(data) if data is not None else None})
    return {"files": files}


def serialize_config(original, config):
    comments = comment_tokens(original)
    prefix = "\n".join(comments)
    if prefix:
        prefix += "\n"
    return (prefix + json.dumps(config, ensure_ascii=False, indent=2) + "\n").encode()


def add_config(state, path, target):
    entry = state.get(path)
    original = entry["bytes"] if entry else None
    config = parse_config(original) if original is not None else {}
    entries = config.setdefault("plugins", [])
    if target_in(entries, target):
        return
    entries.append(target)
    state[path] = {"bytes": serialize_config(original, config), "mode": entry["mode"] if entry else 420}


def setup_marker(state, package, revision):
    path = f"/sandbox/markers/{package['key'].lower()}.json"
    marker = {"id": package["id"], "revision": revision, "options": package.get("options", {})}
    data = canonical(marker)
    state[path] = {"bytes": data, "mode": 420}
    return {"key": package["key"], "path": path, "sha256": digest(data)}


def simulate_step(case_id, index, fixture, state):
    argv = fixture["steps"][index]["argv"]
    action = expected_actions(case_id)[index]
    verb = action[1] if len(action) > 1 else None
    target = argv[-1] if len(argv) > len(action) else None
    server_paths = [path for path in fixture["config_files"] if path.endswith("/opencode.json") or
                    path.endswith("/opencode.jsonc")]
    cli_path = next(path for path in fixture["config_files"] if path.endswith("/cli.json"))
    if verb == "add" and case_id not in {"A04", "A05", "A06", "C04-01", "C04-02", "C04-03",
                                               "C04-04", "C04-05"}:
        package = next((package for package in fixture["packages"] if package["target"] == target), None)
        if package and package["runtime"] == "tui":
            add_config(state, cli_path, target)
        elif package and package["runtime"] in {"server", "dual", "invalid"}:
            selected = next((path for path in server_paths if path in state), server_paths[0])
            add_config(state, selected, target)
    if verb == "remove" and case_id != "R01" and case_id != "R05":
        for path in server_paths + [cli_path]:
            entry = state.get(path)
            if not entry:
                continue
            config = parse_config(entry["bytes"])
            old = config.get("plugins", [])
            new = [item for item in old if not target_in([item], target)]
            if len(old) != len(new):
                config["plugins"] = new
                state[path] = {"bytes": serialize_config(entry["bytes"], config), "mode": entry["mode"]}
    inventory = verb in {"list", "check", "update"}
    packages = [package for package in fixture["packages"]
                if package.get("runtime") in {"server", "dual"} and package.get("id")]
    if inventory:
        revision = "b" if case_id == "U01" and index >= 3 else "a"
        return [setup_marker(state, package, revision) for package in packages]
    if verb == "add" and index == 0 and case_id in {"A01", "A07", "C02", "C03", "U01"} or \
            verb == "add" and index == 0 and case_id.startswith("C01-"):
        return [setup_marker(state, package, "a") for package in packages]
    return []


def synthetic_packages(case_id):
    targets = {
        "A01": [("S", "server", "fixture.server", None)],
        "A02": [("T", "tui", None, None)],
        "A03": [("D", "dual", "fixture.dual", None)],
        "A04": [("N", "none", None, None)],
        "A07": [("Q", "server", "fixture.seeded", "1.0.0")],
        "C03": [("S", "server", "fixture.server", None)],
        "C05": [("T", "tui", None, None)],
        "K01": [("J", "server", "fixture.javascript", "local")],
        "K02": [("S", "server", "fixture.server", None), ("T", "tui", None, None)],
        "K03": [("U", "tui", None, None)],
        "L02": [("J", "server", "fixture.javascript", "local"),
                ("TS", "server", "fixture.typescript", "local")],
        "L03": [("T", "tui", None, None)],
        "U01": [("S", "server", "fixture.server", None)],
        "U02": [("T", "tui", None, None)],
        "E01": [("F", "invalid", None, None)],
    }
    if case_id.startswith("C01-") or case_id.startswith("C04-") or case_id == "C02":
        targets[case_id] = [("S", "server", "fixture.server", None)]
    if case_id == "L03":
        targets[case_id] = [("T", "tui", None, "local")]
    if case_id not in targets:
        return []
    result = []
    for key, runtime, package_id, version in targets[case_id]:
        revisions = {"S": "42a3d88c973a2310aff6435f5e995610214bfa20",
                     "T": "a2108ca4e52f74c8b64514a4b851c396725f1f72",
                     "D": "9755b37068501702d45ed4e5922d83456940467e",
                     "N": "1a42ff8ddf9250b60302f102c4fe47e5eaa75cf6",
                     "F": "bcc4214094d018be9c07305eb76a3c9810a90768"}
        target = "/sandbox/config/plugins/owned-tui" if case_id == "L03" else {
            "S": f"git+file:///sandbox/git/s#{'moving' if case_id == 'U01' else revisions['S']}",
            "T": f"git+file:///sandbox/git/t#{'moving' if case_id == 'U02' else revisions['T']}",
            "D": f"git+file:///sandbox/git/d#{revisions['D']}",
            "N": f"git+file:///sandbox/git/n#{revisions['N']}",
            "F": f"git+file:///sandbox/git/f#{revisions['F']}",
            "Q": "fixture-seeded@1.0.0", "U": "fixture-uninstalled@latest",
            "J": "/sandbox/fixtures/j", "TS": "/sandbox/fixtures/ts",
        }.get(key, "/sandbox/config/plugins/owned-tui")
        name = {"S": "fixture-server", "T": "fixture-tui", "D": "fixture-dual",
                "N": "fixture-no-entrypoint", "F": "fixture-invalid", "Q": "fixture-seeded",
                "J": "fixture-javascript", "TS": "fixture-typescript", "U": "fixture-uninstalled"}[key]
        repository_key = key if key in revisions and not (case_id == "L03" and key == "T") else None
        result.append({"key": key, "name": name, "id": package_id, "runtime": runtime,
                      "target": target, "preparation": "seeded_installed" if case_id in {"A07", "C03", "C05", "K02"} else "cold",
                      "repository_key": repository_key,
                      "version": version if version is not None else revisions.get(key),
                      "revision": None if case_id == "L03" and key == "T" else revisions.get(key),
                      "options": {"tag": "kept"} if case_id == "C03" else
                                 {"tag": "js"} if key == "J" and case_id == "L02" else
                                 {"tag": "ts"} if key == "TS" else {},
                      "server_path": f"/sandbox/fixtures/{key.lower()}/server.{ 'ts' if key == 'TS' else 'js' }"
                                     if version == "local" else None,
                      "tui_directory": target if runtime == "tui" and target.startswith("/") else
                                       "/sandbox/git/t" if runtime == "tui" and key == "T" else None})
    return result


def synthetic_repositories(case_id, packages):
    revision_b = {"S": "531ff1edf0df1cce165ff1c4d5689f4708290597",
                  "T": "23cceb6aabda5fa817e159097ce341ceda2c47fe",
                  "D": "18d0eec555a1bfc7165fd4332a1470bc4d4935ba",
                  "N": "fb22486a3398e38c494e307f817b897c324a03fa",
                  "F": "2d76ff3aa5e34fa08c9af1cbb025a51a953961e4"}
    content = {
        "S": ([("package.json", "7aff4e2cbf5c89a7ae18e31ebb95485ba24f997df37681c64c491fa1d5c0cd12"),
               ("server.js", "0de863c2ddf266ec0449c245975a416bf3c342302c89c0fd91cbe35fe670c8e7")],
              [("package.json", "7aff4e2cbf5c89a7ae18e31ebb95485ba24f997df37681c64c491fa1d5c0cd12"),
               ("server.js", "73973619d15eebbb3074129c44230951b5e32b7ecb2acf836a352720087ce7e4")]),
        "T": ([ ("package.json", "6d9ec58b4c5cdc3c7234c30d65e219eac2c9f4cb0048ff58650b014241b6ad50"),
                ("tui.js", "21ae230a50fb2cde4a762bc8a747c50703d2aa5673a7dda4146cc6a25e398d79")],
              [("package.json", "6d9ec58b4c5cdc3c7234c30d65e219eac2c9f4cb0048ff58650b014241b6ad50"),
               ("tui.js", "21ae230a50fb2cde4a762bc8a747c50703d2aa5673a7dda4146cc6a25e398d79")]),
        "D": ([ ("package.json", "c0fb69429f8b8a822a7b8c6833b97fad31858d433cc50772c3299b14a6cf0b1f"),
                ("server.js", "ee602f05ee5a3d1dbf5b85ffc98fc6fd60e0997690aa665fe8b2fdbddb0cb816"),
                ("tui.js", "6e1571b737db2af80dede87a364d0511d4e5a12c7191dfe17155f9f58021b8c5")],
              [("package.json", "c0fb69429f8b8a822a7b8c6833b97fad31858d433cc50772c3299b14a6cf0b1f"),
               ("server.js", "9eebc334c267b8a80357d342eddeca65756679163f3fa5b47ef6f8ce3001d556"),
               ("tui.js", "6e1571b737db2af80dede87a364d0511d4e5a12c7191dfe17155f9f58021b8c5")]),
        "N": ([ ("package.json", "11db30723f447e8aeca6e2e5b9c12c131e43087ede32e8d82038e1291b3cc790"),
                ("rpc.js", "fc00d19bc94e10c24f07bd9be1c2bb24d4978856963c5a68745338ecbf131dfc")],
              [("package.json", "11db30723f447e8aeca6e2e5b9c12c131e43087ede32e8d82038e1291b3cc790"),
               ("rpc.js", "fc00d19bc94e10c24f07bd9be1c2bb24d4978856963c5a68745338ecbf131dfc")]),
        "F": ([ ("package.json", "eb63963d2cd716ff054dcaf715d8cf5a3d7942f11fb219953b7cbe5c220eefb5"),
                ("server.js", "fc00d19bc94e10c24f07bd9be1c2bb24d4978856963c5a68745338ecbf131dfc")],
              [("package.json", "eb63963d2cd716ff054dcaf715d8cf5a3d7942f11fb219953b7cbe5c220eefb5"),
               ("server.js", "fc00d19bc94e10c24f07bd9be1c2bb24d4978856963c5a68745338ecbf131dfc")]),
    }
    result = []
    for package in packages:
        if not package.get("repository_key"):
            continue
        revision = package["revision"]
        key = package["key"]
        files_a, files_b = content[key]
        result.append({"key": package["repository_key"], "source_path": f"/tmp/synthetic/{case_id}/{key}",
                       "sandbox_path": f"/sandbox/git/{package['key'].lower()}",
                       "revision_a": revision, "revision_b": revision_b[key], "initial_moving": revision,
                       "files_a": [{"path": path, "sha256": sha} for path, sha in files_a],
                       "files_b": [{"path": path, "sha256": sha} for path, sha in files_b]})
    return result


def synthetic_git_operation(operation_id, case_id, phase, namespace_id, repo, before, after, pid, generation):
    return {"id": operation_id, "case_id": case_id, "phase": phase, "namespace_id": namespace_id,
            "kind": "git", "argv": ["git", "update-ref"], "cwd": repo["sandbox_path"],
            "process_identity": {"pid": pid, "start_identity": generation}, "exit_code": 0,
            "stdout_base64": "", "stderr_base64": "", "elapsed_ms": 1,
            "repository_key": repo["key"], "before_revision": before, "after_revision": after}


def synthetic_report_and_bindings(manifest, manifest_raw, evidence_path):
    limitations = [
        "raw_capture_only", "semantic_adjudication_required",
        "thirdparty_transitive_file_content_not_fully_qualified",
        "linux_source_local_owned_fixture_profile_only",
        "seeded_registry_hit_is_not_registry_installation",
        "remote_registry_and_remote_git_resolution_unqualified",
        "legacy_plugin_api_effect_lifecycle_and_tui_rendering_unqualified",
        "rust_cli_parity_unqualified", "full_m0_remains_open"]
    cases = []
    proofs = []
    all_cleanup_processes = []
    for cid in CASE_IDS:
        namespace = cid + ":pid:[4026533000]"
        steps = []
        mappings = []
        cleanup_processes = []
        operations = []
        fixture = manifest["fixtures"][CASE_IDS.index(cid)]
        state = {path: {"bytes": data, "mode": 420} for path, data in synthetic_initial_configs(cid).items()}
        for n in range(1, CASE_COUNTS[cid] + 1):
            fixture_step = fixture["steps"][n - 1]
            advance = fixture_step.get("advance_before")
            if advance:
                repo = next(repo for repo in fixture["repositories"] if repo["key"] == advance["repository_key"])
                op_id = f"{cid}-GIT-01"
                operation = synthetic_git_operation(op_id, cid, "run", namespace, repo,
                                                    advance["from"], advance["to"],
                                                    9000 + CASE_IDS.index(cid), f"git-{cid}")
                operations.append(operation)
                git_host = {"pid": 8000 + CASE_IDS.index(cid), "start_identity": f"host-git-{cid}"}
                mappings.append({"role": "git", "capture_id": None, "operation_id": op_id,
                                 "namespace": {"pid": operation["process_identity"]["pid"],
                                               "start_identity": operation["process_identity"]["start_identity"]},
                                 "host": git_host,
                                 "parent_host": {"pid": 2000, "start_identity": "controller-" + cid},
                                 "waitable_by_auditor": True})
                cleanup_processes.append({"host": git_host, "gone": True, "reaped": True})
                all_cleanup_processes.append({"pid": git_host["pid"], "start_identity": git_host["start_identity"],
                                              "stopped": True, "namespace_id": namespace})
            before = encode_snapshot(fixture, state)
            identity = {"pid": n, "start_identity": f"g-{cid}-{n}"}
            stdout, stderr, status = synthetic_result(cid, n, fixture, state)
            argv = list(fixture_step["argv"])
            observed_markers = simulate_step(cid, n - 1, fixture, state)
            for marker in observed_markers:
                operations.append({"id": f"{cid}-{n:02d}-marker-{marker['key']}", "case_id": cid,
                                   "phase": "run", "namespace_id": namespace, "kind": "marker_wait",
                                   "path": marker["path"], "expected_sha256": marker["sha256"],
                                   "observed_sha256": marker["sha256"], "elapsed_ms": 1})
            steps.append({"id": f"{cid}-{n:02d}", "argv": argv,
                          "qualification": "unproven", "stdout_base64": base64.b64encode(stdout.encode()).decode(),
                          "stderr_base64": base64.b64encode(stderr.encode()).decode(), "exit_code": status,
                          "signal": None, "timed_out": False, "output_limited": False,
                          "elapsed_ms": 1, "process_identity": identity,
                          "before": before, "after": encode_snapshot(fixture, state)})
            host = {"pid": 1000 + n, "start_identity": f"host-{cid}-{n}"}
            mappings.append({"role": "cli", "capture_id": f"{cid}-{n:02d}", "operation_id": None,
                             "namespace": {"pid": identity["pid"], "start_identity": identity["start_identity"]},
                             "host": host,
                             "parent_host": {"pid": 2000, "start_identity": "controller-" + cid},
                             "waitable_by_auditor": True})
            cleanup_processes.append({"host": host, "gone": True, "reaped": True})
            all_cleanup_processes.append({"pid": host["pid"], "start_identity": host["start_identity"],
                                          "stopped": True, "namespace_id": namespace})
        cases.append({"id": cid, "fixture": cid, "namespace_id": namespace,
                      "steps": steps, "operations": operations})
        proofs.append({"case_id": cid, "namespace_id": namespace,
                       "controller_host": {"pid": 2000, "start_identity": "controller-" + cid},
                       "namespace_host": {"pid": 3000, "start_identity": "namespace-" + cid},
                       "processes": mappings,
                       "cleanup": {"processes": cleanup_processes, "paths": [], "namespace_gone": True,
                                   "complete": True, "evidence_ids": ["cleanup"]},
                       "evidence_ids": ["process_mapping"]})
    shared_host = {"pid": 9901, "start_identity": "shared-control-generation"}
    all_cleanup_processes.append({"pid": shared_host["pid"], "start_identity": shared_host["start_identity"],
                                  "stopped": True, "namespace_id": None})
    shared_owned_path = "/tmp/synthetic/shared-control"
    evidence_bytes = b"synthetic public tool evidence\n"
    identity = {
        "baseline_commit": BASELINE, "baseline_root": "/tmp/source", "tree": "a" * 40,
        "source_manifest": {"count": 1, "sha256": "b" * 64}, "lockfile_sha256": "c" * 64,
        "bun": {"path": "/usr/bin/bun", "sha256": "d" * 64, "version": "1"},
        "resolved_dependencies": [], "native_inputs": [],
        "identity_manifest": {"path": evidence_path, "sha256": digest(evidence_bytes)},
        "build_configuration_sha256": "f" * 64,
        "profiles": [{"id": "s", "execution": "source", "cli_name": "opencode", "version": "local",
                      "channel": "local", "artifact": "cli", "conditions": "bun-default",
                      "preload": ["@opentui/solid/preload"], "defines": [], "executable": "/usr/bin/bun",
                      "executable_sha256": "d" * 64, "entrypoint": "/tmp/source/packages/cli/src/index.ts"}],
        "verified": True,
    }
    tool_names = ["unshare", "bwrap"]
    controls = [{"name": name, "status": "pass", "evidence": ["synthetic"]} for name in
                ["uid_preserved", "home_preserved", "private_cwd", "private_write", "host_canary_hidden",
                 "readonly_input", "ipv4_external_denied", "ipv6_external_denied", "private_loopback_only",
                 "pathname_unix_denied", "abstract_unix_denied", "child_environment_allowlisted",
                 "descendant_cleanup"]]
    isolation = {"backend": "unshare+bwrap",
                 "tools": [{"name": name, "path": "/usr/bin/" + name, "sha256": "1" * 64,
                            "version": "synthetic"} for name in tool_names],
                 "controls": controls,
                 "environment_names": sorted(set(["HOME", "LANG", "LC_ALL", "NO_COLOR", "OPENCODE_CONFIG_DIR",
                     "OPENCODE_DISABLE_FFF", "OPENCODE_DISABLE_FILEWATCHER", "OPENCODE_DISABLE_MODELS_FETCH",
                     "OPENCODE_DISABLE_PROJECT_CONFIG", "OPENCODE_TEST_HOME", "PATH", "PWD", "TEMP", "TERM",
                     "TMP", "TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME"])),
                 "mounts": {"readonly": ["/tmp/source"], "writable": ["/tmp/private"]},
                 "limits": {"process_timeout_ms": 180000, "http_timeout_ms": 5000, "scenario_timeout_ms": 600000,
                            "scenario_teardown_ms": 30000, "build_timeout_ms": 600000,
                            "build_total_timeout_ms": 1200000, "build_address_space_bytes": 8589934592,
                            "run_timeout_ms": 3600000, "stdout_bytes": 1048576, "stderr_bytes": 1048576},
                 "home_preserved": True, "uid_preserved": True}
    report = {"schema_version": 1, "task": TASK, "mode": "run", "status": "complete",
              "failure_code": None, "identity": identity, "isolation": isolation,
              "fixture_manifest": {"path": "/tmp/fixture/manifest.json", "sha256": digest(manifest_raw)},
              "cases": cases, "cleanup": {"processes": all_cleanup_processes,
                                             "owned_paths": [{"path": shared_owned_path, "removed": True,
                                                              "namespace_id": None}],
                                             "retained_artifacts": [], "complete": True},
              "limitations": limitations}
    report = json.loads(canonical(report))
    report_raw = canonical(report)
    identity = report["identity"]
    git_proofs = []
    for fixture in manifest["fixtures"]:
        for repo in fixture["repositories"]:
            key = (fixture["case_id"], repo["key"])
            advance_ids = [operation["id"] for case in cases if case["id"] == key[0]
                           for operation in case["operations"] if operation.get("repository_key") == key[1]]
            prep_ids = [operation["id"] for operation in manifest["preparation_operations"]
                        if operation.get("case_id") == key[0] and operation.get("repository_key") == key[1]]
            git_proofs.append({"case_id": key[0], "repository_key": key[1],
                               "revision_a": repo["revision_a"], "revision_b": repo["revision_b"],
                               "initial_moving": repo["initial_moving"], "b_descends_from_a": True,
                               "preparation_operation_ids": prep_ids, "advance_operation_ids": advance_ids,
                               "evidence_ids": ["git_objects", "git_operation"]})
    reference = {"baseline_commit": BASELINE, "tree": identity["tree"],
                 "source_manifest": identity["source_manifest"], "lockfile_sha256": identity["lockfile_sha256"],
                 "bun": {"path": identity["bun"]["path"], "sha256": identity["bun"]["sha256"]},
                 "tools": [{"name": name, "path": "/usr/bin/" + name,
                            "sha256": "d" * 64 if name == "bun" else "1" * 64 if name in {"unshare", "bwrap"} else "2" * 64}
                           for name in ["bun", "git", "python3", "unshare", "bwrap"]],
                 "evidence_ids": ["sourceid", "toolid"]}
    with open(evidence_path, "wb") as stream:
        stream.write(evidence_bytes)
    bindings = {"schema_version": 1, "task": TASK, "contract_version": "1.3",
                "report": {"path": "/tmp/capture/report.json", "sha256": digest(report_raw)},
                "fixture_manifest": {"path": "/tmp/fixture/manifest.json", "sha256": digest(manifest_raw)},
                "reference": reference,
                "artifacts": [{"id": "toolid", "path": evidence_path, "sha256": digest(evidence_bytes),
                               "kind": "tool_identity"},
                              {"id": "sourceid", "path": evidence_path, "sha256": digest(evidence_bytes),
                               "kind": "source_identity"}] +
                              [{"id": kind, "path": evidence_path, "sha256": digest(evidence_bytes), "kind": kind}
                               for kind in ("git_objects", "git_operation", "process_mapping", "cleanup")],
                "git": git_proofs, "cases": proofs,
                "shared_cleanup": {"processes": [{"host": shared_host, "gone": True, "reaped": True}],
                                   "paths": [{"path": shared_owned_path, "absent": True}],
                                   "complete": True, "evidence_ids": ["cleanup"]},
                "complete": True}
    bindings = json.loads(canonical(bindings))
    bindings_raw = canonical(bindings)
    return report, report_raw, bindings, bindings_raw


def synthetic_result(case_id, number, fixture, state):
    argv = fixture["steps"][number - 1]["argv"]
    action = expected_actions(case_id)[number - 1]
    target = argv[-1] if len(argv) > len(action) else None
    if case_id == "P01":
        return "Plugin commands\n", "", 0
    if case_id == "A04":
        return "", f"Plugin package has no server or TUI entrypoint: {target}\n", 1
    if case_id == "A05":
        return "", "Plugin target must be an npm registry package or Git package specifier\n", 1
    if case_id == "A06":
        return "", "Owned local Git installation failed\n", 1
    if case_id in {"C04-01", "C04-02", "C04-03", "R05"}:
        return "", f"Invalid global configuration: {next(path for path in fixture['config_files'] if path in state and path.endswith('/opencode.json'))}\n", 1
    if case_id in {"C04-04", "C04-05"}:
        return "", f"Invalid plugins configuration: {fixture['config_files'][0]}\n", 1
    if case_id == "K03" and number == 1:
        return render_check(fixture, target, status="check failed"), "", 1
    if case_id == "K03":
        return "No plugin updates available\n", f'Failed to check TUI plugin "{target}": Package is not installed: {target}\n', 1
    if case_id == "K04":
        return "", f"Plugin is not configured: {target}\n", 1
    if case_id == "E01" and number == 3:
        package = next(package for package in fixture["packages"] if package["key"] == "F")
        return f"Server\n  {target} {package['revision'][:7]} (check failed)\n", "", 1
    if case_id in {"A01", "C03"} and ((case_id == "A01" and number == 2) or (case_id == "C03" and number == 1)):
        path = selected_server_path(fixture, state)
        return f'Plugin "{target}" is already configured in {path}\n', "", 0
    if case_id in {"A02", "U02"} and action[1] == "add":
        return f'TUI plugin "{target}" installed and added to {fixture["config_files"][-1]}\n', "", 0
    if action[1] == "add" and case_id != "E01":
        return f'Plugin "{target}" installed and added to {selected_server_path(fixture, state)}\n', "", 0
    if action[1] == "remove":
        if case_id == "R01":
            return f'Plugin "{target}" is not configured\n', "", 0
        if case_id == "R03" and number == 2:
            return f'Plugin "{target}" is not configured\n', "", 0
        paths = removal_paths(fixture, state, target)
        return f'Plugin "{target}" removed from {", ".join(paths)}\n', "", 0
    if case_id in {"L01", "C05"}:
        return "No plugins found\n", "", 0
    if case_id == "L04" and number == 2:
        return f"{'ID':<13}  {'VERSION':<7}  SOURCE\n{'opencode.plan':<13}  {'-':<7}  builtin\n", "", 0
    if action[1] == "list":
        return render_list(fixture, case_id), "", 0
    if case_id == "K01":
        return ("No package plugins found\n" if number == 1 else "No plugin updates available\n"), "", 0
    if case_id == "K02":
        if number == 4:
            return "No plugin updates available\n", "", 0
        selected = target if number in {2, 3} else None
        return render_check(fixture, selected), "", 0
    if case_id == "U01" or case_id == "U02":
        package = fixture["packages"][0]
        if number == 2:
            return render_check(fixture, target, "current"), "", 0
        if number == 3:
            return render_check(fixture, target, "update available"), "", 0
        if number == 4:
            return (f'Updated Server plugin "fixture.server"\n' if case_id == "U01" else
                    f'Updated TUI plugin "{target}"\n'), "", 0
        if number == 5:
            return render_check(fixture, target, "current", updated=True), "", 0
        if number == 6:
            return render_list(fixture, case_id), "", 0
        return f'Plugin "{target}" installed and added to {selected_server_path(fixture, state)}\n', "", 0
    if case_id == "E01" and number == 1:
        return f'Plugin "{target}" installed and added to {selected_server_path(fixture, state)}\n', "", 0
    return "", "", 0


def selected_server_path(fixture, state):
    paths = [path for path in fixture["config_files"] if path.endswith("/opencode.json") or
             path.endswith("/opencode.jsonc")]
    return next((path for path in paths if path in state), next(path for path in paths
                                                               if path.endswith("/opencode.json") and
                                                               "/.opencode/" not in path))


def removal_paths(fixture, state, target):
    server = [path for path in fixture["config_files"] if path.endswith("/opencode.json") or
              path.endswith("/opencode.jsonc")]
    cli = [path for path in fixture["config_files"] if path.endswith("/cli.json")]
    return [path for path in server + cli if path in state and
            target_in(parse_config(state[path]["bytes"]).get("plugins", []), target)]


class PublicEvidenceTests(unittest.TestCase):
    def test_synthetic_valid_report_and_bindings(self):
        self.assertEqual(len(CASE_IDS), 36)
        self.assertEqual(sum(CASE_COUNTS.values()), 65)
        manifest = synthetic_fixture()
        manifest_raw = canonical(manifest)
        self.assertEqual(len(validate_manifest(manifest, manifest_raw, digest(manifest_raw))), 36)
        with tempfile.TemporaryDirectory() as directory:
            evidence_path = os.path.join(directory, "tool-evidence.json")
            report, report_raw, bindings, binding_raw = synthetic_report_and_bindings(
                manifest, manifest_raw, evidence_path)
            self.assertTrue(validate_report(report, report_raw, manifest, manifest_raw, bindings, binding_raw))

    def test_frozen_input_mutations_are_rejected(self):
        manifest = synthetic_fixture()
        raw = canonical(manifest)
        self.assertRaisesRegex(ContractError, "digest", validate_manifest, manifest, raw, "0" * 64)
        manifest["fixtures"].pop()
        self.assertRaisesRegex(ContractError, "case count", validate_manifest, manifest,
                               canonical(manifest), digest(canonical(manifest)))
        manifest = synthetic_fixture()
        a04 = next(fixture for fixture in manifest["fixtures"] if fixture["case_id"] == "A04")
        a04["steps"][0]["argv"][-1] = "package"
        raw = canonical(manifest)
        self.assertRaisesRegex(ContractError, "frozen argv", validate_manifest, manifest, raw, digest(raw))

    def test_case_namespace_labels_allow_reused_kernel_suffix_not_lifetime(self):
        cases = [{"id": case_id, "namespace_id": case_id + ":pid:[4026533000]"} for case_id in CASE_IDS]
        self.assertIsNone(validate_namespace_labels(cases))
        cases[1]["namespace_id"] = "wrong-case:pid:[4026533000]"
        self.assertRaisesRegex(ContractError, "syntax/prefix", validate_namespace_labels, cases)
        cases[1]["namespace_id"] = cases[0]["namespace_id"]
        self.assertRaisesRegex(ContractError, "duplicate case namespace", validate_namespace_labels, cases)

    def test_missing_saved_evidence_fails_closed(self):
        names = ("OPENCODE_M0R1_PLUGIN_CAPTURE_REPORT", "OPENCODE_M0R1_PLUGIN_FIXTURE_MANIFEST",
                 "OPENCODE_M0R1_PLUGIN_FIXTURE_MANIFEST_SHA256", "OPENCODE_M0R1_PLUGIN_EVIDENCE_BINDINGS")
        old = {name: os.environ.pop(name, None) for name in names}
        try:
            self.assertRaisesRegex(ContractError, "missing mandatory", adjudicate_paths)
        finally:
            for name, value in old.items():
                if value is not None:
                    os.environ[name] = value

    def test_saved_genuine_public_evidence(self):
        self.assertTrue(adjudicate_paths())

    def test_report_rejects_wrong_case_order_and_incomplete_cleanup(self):
        manifest = synthetic_fixture()
        manifest_raw = canonical(manifest)
        with tempfile.TemporaryDirectory() as directory:
            evidence_path = os.path.join(directory, "tool-evidence.json")
            report, raw, bindings, binding_raw = synthetic_report_and_bindings(manifest, manifest_raw, evidence_path)
            self.assertTrue(validate_report(report, raw, manifest, manifest_raw, bindings, binding_raw))
            report["cases"].reverse()
            raw = rebind_report(report, bindings)
            self.assertRaisesRegex(ContractError, "case order", validate_report, report, raw,
                                  manifest, manifest_raw, bindings, canonical(bindings))
            report, raw, bindings, binding_raw = synthetic_report_and_bindings(manifest, manifest_raw, evidence_path)
            bindings["cases"][0]["cleanup"]["namespace_gone"] = False
            self.assertRaisesRegex(ContractError, "physical cleanup", validate_report, report, raw,
                                  manifest, manifest_raw, bindings, canonical(bindings))

    def test_identity_evidence_git_process_and_cleanup_bindings_reject_mutations(self):
        manifest = synthetic_fixture()
        manifest_raw = canonical(manifest)
        with tempfile.TemporaryDirectory() as directory:
            evidence_path = os.path.join(directory, "tool-evidence.json")

            report, raw, bindings, binding_raw = synthetic_report_and_bindings(manifest, manifest_raw, evidence_path)
            self.assertTrue(validate_report(report, raw, manifest, manifest_raw, bindings, binding_raw))
            report["identity"]["baseline_commit"] = "0" * 40
            raw = rebind_report(report, bindings)
            self.assertRaisesRegex(ContractError, "reference/identity", validate_report, report, raw,
                                  manifest, manifest_raw, bindings, canonical(bindings))

            report, raw, bindings, binding_raw = synthetic_report_and_bindings(manifest, manifest_raw, evidence_path)
            bindings["report"]["sha256"] = "0" * 64
            self.assertRaisesRegex(ContractError, "report binding digest", validate_report, report, raw,
                                  manifest, manifest_raw, bindings, canonical(bindings))

            report, raw, bindings, binding_raw = synthetic_report_and_bindings(manifest, manifest_raw, evidence_path)
            bindings["git"][0]["b_descends_from_a"] = False
            self.assertRaisesRegex(ContractError, "ancestry", validate_report, report, raw,
                                  manifest, manifest_raw, bindings, canonical(bindings))

            report, raw, bindings, binding_raw = synthetic_report_and_bindings(manifest, manifest_raw, evidence_path)
            report_generation = report["cases"][0]["steps"][0]["process_identity"]
            binding_generation = bindings["cases"][0]["processes"][0]["namespace"]
            self.assertIsNot(report_generation, binding_generation)
            self.assertEqual(report_generation, binding_generation)
            self.assertIsNot(report["cases"][0]["steps"][0]["argv"], manifest["fixtures"][0]["steps"][0]["argv"])
            self.assertEqual(report["cases"][0]["steps"][0]["argv"], manifest["fixtures"][0]["steps"][0]["argv"])
            report_generation["pid"] += 1
            self.assertNotEqual(report_generation, binding_generation)
            raw = rebind_report(report, bindings)
            self.assertRaisesRegex(ContractError, "namespace process identity", validate_report, report, raw,
                                  manifest, manifest_raw, bindings, canonical(bindings))

            report, raw, bindings, binding_raw = synthetic_report_and_bindings(manifest, manifest_raw, evidence_path)
            bindings["cases"][0]["cleanup"]["processes"][0]["gone"] = False
            self.assertRaisesRegex(ContractError, "process cleanup", validate_report, report, raw,
                                  manifest, manifest_raw, bindings, canonical(bindings))

    def test_shared_cleanup_and_marker_observation_mutations_are_rejected(self):
        manifest = synthetic_fixture()
        manifest_raw = canonical(manifest)
        with tempfile.TemporaryDirectory() as directory:
            evidence_path = os.path.join(directory, "tool-evidence.json")
            report, raw, bindings, binding_raw = synthetic_report_and_bindings(manifest, manifest_raw, evidence_path)
            self.assertTrue(validate_report(report, raw, manifest, manifest_raw, bindings, binding_raw))

            report, raw, bindings, binding_raw = synthetic_report_and_bindings(manifest, manifest_raw, evidence_path)
            bindings["shared_cleanup"]["processes"].pop()
            self.assertRaisesRegex(ContractError, "shared process cleanup", validate_report, report, raw,
                                  manifest, manifest_raw, bindings, canonical(bindings))

            report, raw, bindings, binding_raw = synthetic_report_and_bindings(manifest, manifest_raw, evidence_path)
            report["cleanup"]["owned_paths"].pop()
            raw = rebind_report(report, bindings)
            self.assertRaisesRegex(ContractError, "shared path cleanup", validate_report, report, raw,
                                  manifest, manifest_raw, bindings, canonical(bindings))

            report, raw, bindings, binding_raw = synthetic_report_and_bindings(manifest, manifest_raw, evidence_path)
            bindings["shared_cleanup"]["complete"] = False
            self.assertRaisesRegex(ContractError, "shared cleanup proof", validate_report, report, raw,
                                  manifest, manifest_raw, bindings, canonical(bindings))

            report, raw, bindings, binding_raw = synthetic_report_and_bindings(manifest, manifest_raw, evidence_path)
            bindings["shared_cleanup"]["processes"][0]["gone"] = False
            self.assertRaisesRegex(ContractError, "shared process cleanup", validate_report, report, raw,
                                  manifest, manifest_raw, bindings, canonical(bindings))

            report, raw, bindings, binding_raw = synthetic_report_and_bindings(manifest, manifest_raw, evidence_path)
            bindings["shared_cleanup"]["paths"][0]["absent"] = False
            self.assertRaisesRegex(ContractError, "shared path cleanup", validate_report, report, raw,
                                  manifest, manifest_raw, bindings, canonical(bindings))

            report, raw, bindings, binding_raw = synthetic_report_and_bindings(manifest, manifest_raw, evidence_path)
            report["cleanup"]["processes"][-1]["namespace_id"] = "invented-namespace"
            bindings["shared_cleanup"]["processes"].pop()
            raw = rebind_report(report, bindings)
            self.assertRaisesRegex(ContractError, "unknown namespace scope", validate_report, report, raw,
                                  manifest, manifest_raw, bindings, canonical(bindings))

            report, raw, bindings, binding_raw = synthetic_report_and_bindings(manifest, manifest_raw, evidence_path)
            a01 = next(case for case in report["cases"] if case["id"] == "A01")
            a01["operations"].remove(next(op for op in a01["operations"] if op["id"] == "A01-03-marker-S"))
            raw = rebind_report(report, bindings)
            self.assertRaisesRegex(ContractError, "lacks required server marker observation", validate_report,
                                  report, raw, manifest, manifest_raw, bindings, canonical(bindings))

            report, raw, bindings, binding_raw = synthetic_report_and_bindings(manifest, manifest_raw, evidence_path)
            a01 = next(case for case in report["cases"] if case["id"] == "A01")
            observation = next(op for op in a01["operations"] if op["id"] == "A01-03-marker-S")
            a01["operations"].append(dict(observation))
            raw = rebind_report(report, bindings)
            self.assertRaisesRegex(ContractError, "duplicate marker observation ID", validate_report,
                                  report, raw, manifest, manifest_raw, bindings, canonical(bindings))

            report, raw, bindings, binding_raw = synthetic_report_and_bindings(manifest, manifest_raw, evidence_path)
            a01 = next(case for case in report["cases"] if case["id"] == "A01")
            observation = next(op for op in a01["operations"] if op["id"] == "A01-03-marker-S")
            observation["observed_sha256"] = "0" * 64
            raw = rebind_report(report, bindings)
            self.assertRaisesRegex(ContractError, "observed marker digest", validate_report,
                                  report, raw, manifest, manifest_raw, bindings, canonical(bindings))

            report, raw, bindings, binding_raw = synthetic_report_and_bindings(manifest, manifest_raw, evidence_path)
            a01 = next(case for case in report["cases"] if case["id"] == "A01")
            observation = next(op for op in a01["operations"] if op["id"] == "A01-03-marker-S")
            observation["expected_sha256"] = "0" * 64
            raw = rebind_report(report, bindings)
            self.assertRaisesRegex(ContractError, "expected marker digest", validate_report,
                                  report, raw, manifest, manifest_raw, bindings, canonical(bindings))

            report, raw, bindings, binding_raw = synthetic_report_and_bindings(manifest, manifest_raw, evidence_path)
            self._clear_add_marker(report, "C01-01", "C01-01-01-marker-S")
            raw = rebind_report(report, bindings)
            self.assertTrue(validate_report(report, raw, manifest, manifest_raw, bindings, canonical(bindings)))

            report, raw, bindings, binding_raw = synthetic_report_and_bindings(manifest, manifest_raw, evidence_path)
            self._clear_add_marker(report, "C01-01", "C01-01-01-marker-S")
            operation = next(op for op in next(case for case in report["cases"] if case["id"] == "C01-01")["operations"]
                             if op["id"] == "C01-01-01-marker-S")
            operation["expected_sha256"] = "0" * 64
            raw = rebind_report(report, bindings)
            self.assertRaisesRegex(ContractError, "expected marker digest", validate_report, report, raw,
                                  manifest, manifest_raw, bindings, canonical(bindings))

    def _clear_add_marker(self, report, case_id, operation_id):
        case = next(case for case in report["cases"] if case["id"] == case_id)
        operation = next(op for op in case["operations"] if op["id"] == operation_id)
        capture = next(capture for capture in case["steps"] if capture["id"] == operation_id.rsplit("-marker-", 1)[0])
        file = next(file for file in capture["after"]["files"] if file["path"] == operation["path"])
        file["mode"] = None
        file["bytes_base64"] = None
        file["sha256"] = None
        operation["observed_sha256"] = None


def rebind_report(report, bindings):
    raw = canonical(report)
    bindings["report"]["sha256"] = digest(raw)
    return raw


if __name__ == "__main__":
    unittest.main()
