"""Black-box checks for the public M0L phase-one controller contract."""

import base64
import json
import os
import pathlib
import subprocess
import tempfile
import unittest


ROOT = pathlib.Path(os.environ.get("OPENCODE_REPO", pathlib.Path(__file__).parents[2])).resolve()
BUN = os.environ.get("OPENCODE_BUN")
CONTROLLER = ROOT / "rust" / "tools" / "probe-cli-runtime.ts"
CASES = json.loads((pathlib.Path(__file__).parent / "fixtures" / "m0l-cases.json").read_text())
USAGE = b"usage: probe-cli-runtime.ts --preflight|--run\n"
LIMITATIONS = [
    "phase1_raw_capture_only",
    "all_cli_outcomes_unproven_until_phase2_adjudication",
    "thirdparty_transitive_file_content_not_fully_qualified",
    "no_handler_or_runtime_parity_claim",
    "m0l_qualification_remains_open",
    "full_m0_remains_open",
]


def invoke(*args, baseline=None):
    env = os.environ.copy()
    env.pop("OPENCODE_M0L_BASELINE_ROOT", None)
    if baseline is not None:
        env["OPENCODE_M0L_BASELINE_ROOT"] = str(baseline)
    return subprocess.run(
        [BUN, "--no-env-file", str(CONTROLLER), *args],
        cwd=ROOT,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


def report_keys(report):
    return list(report)


def validate_report(raw, mode):
    report = json.loads(raw)
    canonical = (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode()
    if list(report) != ["schema_version", "task", "mode", "status", "failure_code", "identity", "isolation", "cases", "cleanup", "limitations"]:
        return False
    if raw != canonical or report["schema_version"] != 1 or report["task"] != "M0L" or report["mode"] != mode:
        return False
    if report["status"] not in ("complete", "blocked", "incomplete"):
        return False
    if report["failure_code"] is not None and report["failure_code"] not in {
        "configuration_missing", "configuration_invalid", "baseline_unavailable", "identity_unverified",
        "isolation_unavailable", "isolation_failed", "capture_failed", "capture_timeout",
        "capture_output_limit", "cleanup_failed", "internal_error",
    }:
        return False
    if report["limitations"] != LIMITATIONS or not isinstance(report["cases"], list):
        return False

    identity = report["identity"]
    if identity is not None:
        if list(identity) != ["baseline_commit", "baseline_root", "tree", "source_manifest", "lockfile_sha256", "bun", "resolved_dependencies", "build_profile", "verified"]:
            return False
        if identity["baseline_commit"] != "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a" or not isinstance(identity["verified"], bool):
            return False
        manifest = identity["source_manifest"]
        if list(manifest) != ["count", "sha256"] or manifest["count"] != 7908 or not is_sha(manifest["sha256"]):
            return False
        bun = identity["bun"]
        if list(bun) != ["path", "sha256", "version"] or not absolute_nonempty(bun["path"]) or not is_sha(bun["sha256"]) or not nonempty(bun["version"]):
            return False
        if not is_sha(identity["lockfile_sha256"]) or not absolute_nonempty(identity["baseline_root"]):
            return False
        if not isinstance(identity["tree"], str) or len(identity["tree"]) != 40 or any(c not in "0123456789abcdef" for c in identity["tree"]):
            return False
        dependencies = identity["resolved_dependencies"]
        dependency_keys = ["specifier", "from", "resolved", "realpath", "package", "version", "sha256"]
        if not isinstance(dependencies, list):
            return False
        dependency_order = []
        for dependency in dependencies:
            if list(dependency) != dependency_keys:
                return False
            if any(not isinstance(dependency[key], str) for key in dependency_keys if key != "version"):
                return False
            if not all(absolute_nonempty(dependency[key]) for key in ("from", "resolved", "realpath")):
                return False
            if not nonempty(dependency["package"]) or (dependency["version"] is not None and not nonempty(dependency["version"])) or not is_sha(dependency["sha256"]):
                return False
            if dependency["version"] is None:
                versionless_workspaces = {"@opencode/script", "@opencode/posts", "@opencode/storybook"}
                baseline_root = os.path.normpath(identity["baseline_root"])
                try:
                    resolved_contained = os.path.commonpath((baseline_root, os.path.normpath(dependency["resolved"]))) == baseline_root
                    realpath_contained = os.path.commonpath((baseline_root, os.path.normpath(dependency["realpath"]))) == baseline_root
                except ValueError:
                    resolved_contained = False
                    realpath_contained = False
                if dependency["package"] not in versionless_workspaces or not resolved_contained or not realpath_contained:
                    return False
            dependency_order.append((dependency["from"], dependency["specifier"]))
        if dependency_order != sorted(set(dependency_order)):
            return False
        profile = identity["build_profile"]
        profile_keys = ["cli_name", "version", "channel", "artifact", "conditions", "preload", "define", "bun_config", "tsconfig", "node_modules"]
        if list(profile) != profile_keys:
            return False
        cli_root = pathlib.PurePosixPath(identity["baseline_root"]) / "packages/cli"
        if profile["cli_name"] != "opencode" or profile["version"] != "local" or profile["channel"] != "local" or profile["artifact"] != "cli" or profile["conditions"] != "bun-default" or profile["preload"] != ["@opentui/solid/preload"] or profile["define"] is not False:
            return False
        for key, filename in (("bun_config", "bunfig.toml"), ("tsconfig", "tsconfig.json")):
            config = profile[key]
            if list(config) != ["source", "effective", "sha256"] or config["source"] != str(cli_root / filename) or config["effective"] != f"/sandbox/cwd/{filename}" or not is_sha(config["sha256"]):
                return False
        node_modules = profile["node_modules"]
        if list(node_modules) != ["source", "effective", "readonly"] or node_modules["source"] != str(cli_root / "node_modules") or node_modules["effective"] != "/sandbox/cwd/node_modules" or node_modules["readonly"] is not True:
            return False
        required_dependencies = {(str(cli_root), "@opentui/solid/preload"), (str(cli_root), "@tsconfig/bun/tsconfig.json")}
        if not required_dependencies.issubset(set(dependency_order)):
            return False

    isolation = report["isolation"]
    if isolation is not None:
        if list(isolation) != ["backend", "tools", "controls", "environment_names", "mounts", "limits", "home_preserved", "uid_preserved"]:
            return False
        if isolation["backend"] != "unshare+bwrap":
            return False
        tools = isolation["tools"]
        if not isinstance(tools, list) or [tool.get("name") for tool in tools] != ["unshare", "bwrap"]:
            return False
        if any(list(tool) != ["name", "path", "sha256", "version"] or not absolute_nonempty(tool["path"]) or not is_sha(tool["sha256"]) or not nonempty(tool["version"]) for tool in tools):
            return False
        controls = isolation["controls"]
        control_names = ["uid_preserved", "home_preserved", "private_cwd", "private_write", "host_canary_hidden", "readonly_input", "ipv4_denied", "ipv6_denied", "pathname_unix_denied", "abstract_unix_denied", "child_environment_allowlisted", "descendant_cleanup"]
        if not isinstance(controls, list) or [item.get("name") for item in controls] != control_names:
            return False
        if any(list(item) != ["name", "status", "evidence"] or item["status"] not in ("pass", "fail", "unavailable") or not isinstance(item["evidence"], list) or any(not isinstance(x, str) for x in item["evidence"]) for item in controls):
            return False
        names = ["HOME", "LANG", "LC_ALL", "NO_COLOR", "OPENCODE_CONFIG_DIR", "OPENCODE_TEST_HOME", "PATH", "PWD", "TEMP", "TERM", "TMP", "TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME"]
        if isolation["environment_names"] != names or not isinstance(isolation["home_preserved"], bool) or not isinstance(isolation["uid_preserved"], bool):
            return False
        mounts = isolation["mounts"]
        if list(mounts) != ["readonly", "writable"] or any(not isinstance(mounts[k], list) or mounts[k] != sorted(mounts[k]) or any(not absolute_nonempty(p) for p in mounts[k]) for k in mounts):
            return False
        if len(set(mounts["writable"])) != len(mounts["writable"]):
            return False
        if identity is not None and identity["verified"] is True and identity["baseline_root"] not in mounts["readonly"]:
            return False
        application_mounts = {"/sandbox/cwd/bunfig.toml", "/sandbox/cwd/tsconfig.json", "/sandbox/cwd/node_modules"}
        if mode == "preflight" and application_mounts.intersection(mounts["readonly"]):
            return False
        if mode == "run" and report["status"] == "complete" and not application_mounts.issubset(set(mounts["readonly"])):
            return False
        limits = isolation["limits"]
        if list(limits) != ["process_timeout_ms", "stdout_bytes", "stderr_bytes"] or limits != {"process_timeout_ms": 15000, "stdout_bytes": 1048576, "stderr_bytes": 1048576}:
            return False

    cleanup = report["cleanup"]
    if cleanup is not None:
        if list(cleanup) != ["processes", "owned_paths", "complete"] or not isinstance(cleanup["complete"], bool):
            return False
        if not isinstance(cleanup["processes"], list) or not isinstance(cleanup["owned_paths"], list):
            return False
        processes = cleanup["processes"]
        paths = cleanup["owned_paths"]
        if any(list(p) != ["pid", "start_identity", "stopped"] or type(p["pid"]) is not int or p["pid"] <= 0 or not nonempty(p["start_identity"]) or not isinstance(p["stopped"], bool) for p in processes):
            return False
        if [p["pid"] for p in processes] != sorted(p["pid"] for p in processes):
            return False
        if any(list(p) != ["path", "removed"] or not absolute_nonempty(p["path"]) or not isinstance(p["removed"], bool) for p in paths) or [p["path"] for p in paths] != sorted(p["path"] for p in paths):
            return False
        if len({p["path"] for p in paths}) != len(paths):
            return False
        if cleanup["complete"] and (any(not p["stopped"] for p in processes) or any(not p["removed"] for p in paths)):
            return False
        if report["status"] == "complete" and not paths:
            return False

    observed = report["cases"]
    if mode == "preflight" and observed:
        return False
    if mode == "run":
        expected = CASES[:len(observed)]
        if len(observed) > len(CASES):
            return False
        for index, case in enumerate(observed):
            if list(case) != ["id", "argv", "qualification", "stdout_base64", "stderr_base64", "exit_code", "signal", "timed_out", "output_limited", "elapsed_ms"]:
                return False
            if case["id"] != expected[index]["id"] or case["argv"] != expected[index]["argv"] or case["qualification"] != "unproven":
                return False
            for key in ("stdout_base64", "stderr_base64"):
                if not isinstance(case[key], str):
                    return False
                decoded = base64.b64decode(case[key], validate=True)
                if base64.b64encode(decoded).decode("ascii") != case[key] or len(decoded) > 1048576:
                    return False
            if case["exit_code"] is not None and type(case["exit_code"]) is not int:
                return False
            if case["signal"] is not None and not isinstance(case["signal"], str):
                return False
            if not isinstance(case["timed_out"], bool) or not isinstance(case["output_limited"], bool) or type(case["elapsed_ms"]) is not int or case["elapsed_ms"] < 0:
                return False
        if report["status"] == "complete" and len(observed) != len(CASES):
            return False
    if report["status"] == "complete" and (report["failure_code"] is not None or isolation is None or cleanup is None or not cleanup["complete"]):
        return False
    if report["status"] == "complete":
        if identity is None or identity["verified"] is not True:
            return False
        if isolation["home_preserved"] is not True or isolation["uid_preserved"] is not True:
            return False
        if any(item["status"] != "pass" for item in isolation["controls"]):
            return False
        if mode == "preflight" and observed:
            return False
        if mode == "run" and len(observed) != len(CASES):
            return False
    if observed and (
        identity is None
        or identity["verified"] is not True
        or isolation is None
        or isolation["home_preserved"] is not True
        or isolation["uid_preserved"] is not True
        or any(item["status"] != "pass" for item in isolation["controls"])
    ):
        return False
    if report["failure_code"] in {"identity_unverified", "isolation_unavailable", "isolation_failed"} and observed:
        return False
    return True


def is_sha(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def nonempty(value):
    return isinstance(value, str) and bool(value)


def absolute_nonempty(value):
    return nonempty(value) and pathlib.PurePosixPath(value).is_absolute()


class ControllerArguments(unittest.TestCase):
    @unittest.skipUnless(BUN and CONTROLLER.is_absolute(), "OPENCODE_BUN/OPENCODE_REPO required")
    def test_invalid_argument_shapes_have_exact_public_response(self):
        inputs = [(), ("--preflight", "--preflight"), ("--preflight", "--run"), ("--bogus",), ("--help",), ("--output", "x")]
        for args in inputs:
            with self.subTest(args=args):
                result = invoke(*args)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (2, b"", USAGE))

    @unittest.skipUnless(BUN, "OPENCODE_BUN required")
    def test_missing_and_invalid_baseline_configuration_are_blocked(self):
        missing = invoke("--preflight")
        self.assertEqual((missing.returncode, missing.stderr), (1, b""))
        self.assertTrue(validate_report(missing.stdout, "preflight"))
        self.assertEqual(json.loads(missing.stdout)["failure_code"], "configuration_missing")
        empty = invoke("--preflight", baseline="")
        self.assertEqual((empty.returncode, empty.stderr), (1, b""))
        self.assertTrue(validate_report(empty.stdout, "preflight"))
        self.assertEqual(json.loads(empty.stdout)["failure_code"], "configuration_missing")
        with tempfile.TemporaryDirectory(prefix="m0l-config-") as temp:
            root = pathlib.Path(temp)
            invalid_values = ["relative-path", str(root / "does-not-exist"), str(root / "file")]
            (root / "file").write_text("not a directory")
            for value in invalid_values:
                with self.subTest(config=value == "relative-path"):
                    result = invoke("--preflight", baseline=value)
                    self.assertEqual((result.returncode, result.stderr), (1, b""))
                    self.assertTrue(validate_report(result.stdout, "preflight"))
                    report = json.loads(result.stdout)
                    self.assertEqual(report["failure_code"], "configuration_invalid")

            unavailable = invoke("--preflight", baseline=root)
            self.assertEqual((unavailable.returncode, unavailable.stderr), (1, b""))
            self.assertTrue(validate_report(unavailable.stdout, "preflight"))
            self.assertEqual(json.loads(unavailable.stdout)["failure_code"], "baseline_unavailable")

    @unittest.skipUnless(BUN and os.environ.get("OPENCODE_M0L_ALLOW_PREFLIGHT") == "1", "root must explicitly enable preflight")
    def test_root_authorized_preflight_invocation(self):
        result = invoke("--preflight", baseline=os.environ.get("OPENCODE_M0L_BASELINE_ROOT"))
        self.assertIn(result.returncode, (0, 1))
        self.assertEqual(result.stderr, b"")
        self.assertTrue(validate_report(result.stdout, "preflight"))


class RootProvidedEvidence(unittest.TestCase):
    def check_report(self, env_name, mode):
        report_path = os.environ.get(env_name)
        if not report_path:
            self.skipTest(f"{env_name} not supplied by coordinator")
        raw = pathlib.Path(report_path).read_bytes()
        self.assertTrue(validate_report(raw, mode))

    def test_preflight_report_shape(self):
        self.check_report("OPENCODE_M0L_PREFLIGHT_REPORT", "preflight")

    def test_run_report_shape(self):
        self.check_report("OPENCODE_M0L_RUN_REPORT", "run")


class SemanticReportGates(unittest.TestCase):
    def complete_preflight(self):
        control_names = [
            "uid_preserved", "home_preserved", "private_cwd", "private_write", "host_canary_hidden",
            "readonly_input", "ipv4_denied", "ipv6_denied", "pathname_unix_denied",
            "abstract_unix_denied", "child_environment_allowlisted", "descendant_cleanup",
        ]
        return {
            "schema_version": 1,
            "task": "M0L",
            "mode": "preflight",
            "status": "complete",
            "failure_code": None,
            "identity": {
                "baseline_commit": "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a",
                "baseline_root": "/baseline",
                "tree": "a" * 40,
                "source_manifest": {"count": 7908, "sha256": "a" * 64},
                "lockfile_sha256": "b" * 64,
                "bun": {"path": "/bun", "sha256": "c" * 64, "version": "1"},
                "resolved_dependencies": [
                    {"specifier": "@opencode/script", "from": "/baseline/packages/cli", "resolved": "/baseline/packages/script/src/index.ts", "realpath": "/baseline/packages/script/src/index.ts", "package": "@opencode/script", "version": None, "sha256": "1" * 64},
                    {"specifier": "@opentui/solid/preload", "from": "/baseline/packages/cli", "resolved": "/deps/opentui/preload.js", "realpath": "/deps/opentui/preload.js", "package": "fixture-package", "version": "fixture-version", "sha256": "2" * 64},
                    {"specifier": "@tsconfig/bun/tsconfig.json", "from": "/baseline/packages/cli", "resolved": "/deps/tsconfig/bun/tsconfig.json", "realpath": "/deps/tsconfig/bun/tsconfig.json", "package": "fixture-config", "version": "fixture-version", "sha256": "3" * 64},
                    {"specifier": "pkg", "from": "/baseline/packages/cli", "resolved": "/deps/pkg/index.js", "realpath": "/deps/pkg/index.js", "package": "pkg", "version": "1.0.0", "sha256": "e" * 64},
                    {"specifier": "pkg-two", "from": "/baseline/packages/cli", "resolved": "/deps/pkg-two/index.js", "realpath": "/deps/pkg-two/index.js", "package": "pkg-two", "version": "2.0.0", "sha256": "a" * 64},
                ],
                "build_profile": {"cli_name": "opencode", "version": "local", "channel": "local", "artifact": "cli", "conditions": "bun-default", "preload": ["@opentui/solid/preload"], "define": False, "bun_config": {"source": "/baseline/packages/cli/bunfig.toml", "effective": "/sandbox/cwd/bunfig.toml", "sha256": "4" * 64}, "tsconfig": {"source": "/baseline/packages/cli/tsconfig.json", "effective": "/sandbox/cwd/tsconfig.json", "sha256": "5" * 64}, "node_modules": {"source": "/baseline/packages/cli/node_modules", "effective": "/sandbox/cwd/node_modules", "readonly": True}},
                "verified": True,
            },
            "isolation": {
                "backend": "unshare+bwrap",
                "tools": [{"name": "unshare", "path": "/unshare", "sha256": "f" * 64, "version": "2.41.5"}, {"name": "bwrap", "path": "/bwrap", "sha256": "d" * 64, "version": "0.12.0"}],
                "controls": [{"name": name, "status": "pass", "evidence": []} for name in control_names],
                "environment_names": ["HOME", "LANG", "LC_ALL", "NO_COLOR", "OPENCODE_CONFIG_DIR", "OPENCODE_TEST_HOME", "PATH", "PWD", "TEMP", "TERM", "TMP", "TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME"],
                "mounts": {"readonly": ["/baseline"], "writable": ["/sandbox/home", "/sandbox/tmp"]},
                "limits": {"process_timeout_ms": 15000, "stdout_bytes": 1048576, "stderr_bytes": 1048576},
                "home_preserved": True,
                "uid_preserved": True,
            },
            "cases": [],
            "cleanup": {"processes": [], "owned_paths": [{"path": "/tmp/m0l-owned-projection", "removed": True}], "complete": True},
            "limitations": LIMITATIONS,
        }

    def complete_run(self):
        report = self.complete_preflight()
        report["mode"] = "run"
        report["cases"] = [
            {"id": case["id"], "argv": case["argv"], "qualification": "unproven", "stdout_base64": "", "stderr_base64": "", "exit_code": 0, "signal": None, "timed_out": False, "output_limited": False, "elapsed_ms": 0}
            for case in CASES
        ]
        report["isolation"]["mounts"]["readonly"] = [
            "/baseline", "/sandbox/cwd/bunfig.toml", "/sandbox/cwd/node_modules", "/sandbox/cwd/tsconfig.json"
        ]
        report["cleanup"]["owned_paths"] = [
            {"path": path, "removed": True}
            for path in sorted(["/tmp/m0l-owned-projection", *[f"/tmp/m0l-case-{index:02}" for index in range(len(CASES))]])
        ]
        return report

    def test_complete_preflight_requires_every_semantic_gate(self):
        report = self.complete_preflight()
        self.assertTrue(validate_report(json.dumps(report, indent=2).encode() + b"\n", "preflight"))

        mutations = [
            lambda item: item.update(identity={**item["identity"], "verified": False}),
            lambda item: item["isolation"].update(home_preserved=False),
            lambda item: item["isolation"].update(uid_preserved=False),
            lambda item: item["isolation"]["controls"][3].update(status="unavailable"),
            lambda item: item["isolation"]["controls"][3].update(status="fail"),
            lambda item: item["cleanup"].update(complete=False),
            lambda item: item["cleanup"].update(owned_paths=[]),
            lambda item: item["identity"]["build_profile"].update(define=True),
            lambda item: item["identity"]["build_profile"].update(preload=[]),
            lambda item: item["identity"]["build_profile"]["bun_config"].update(source="/outside/bunfig.toml"),
            lambda item: item["identity"]["build_profile"]["bun_config"].update(effective="/sandbox/other/bunfig.toml"),
            lambda item: item["identity"]["build_profile"]["bun_config"].update(sha256="invalid"),
            lambda item: item["identity"]["build_profile"]["tsconfig"].update(source="/outside/tsconfig.json"),
            lambda item: item["identity"]["build_profile"]["tsconfig"].update(effective="/sandbox/other/tsconfig.json"),
            lambda item: item["identity"]["build_profile"]["node_modules"].update(source="/outside/node_modules"),
            lambda item: item["identity"]["build_profile"]["node_modules"].update(effective="/sandbox/other/node_modules"),
            lambda item: item["identity"]["build_profile"]["node_modules"].update(readonly=False),
            lambda item: item["identity"]["resolved_dependencies"].pop(1),
            lambda item: item["identity"]["resolved_dependencies"].pop(1),
            lambda item: item["identity"]["resolved_dependencies"][0].update(realpath="relative/path"),
            lambda item: item["identity"]["resolved_dependencies"][0].update(sha256="invalid"),
            lambda item: item["identity"]["resolved_dependencies"].append(dict(item["identity"]["resolved_dependencies"][0])),
            lambda item: item["identity"]["resolved_dependencies"].reverse(),
            lambda item: item["identity"]["resolved_dependencies"][0].update(version=""),
            lambda item: item["identity"]["resolved_dependencies"][0].update(package="external-package"),
            lambda item: item["identity"]["resolved_dependencies"][0].update(resolved="/outside/script/index.ts"),
            lambda item: item["identity"]["resolved_dependencies"][0].update(realpath="/outside/script/index.ts"),
            lambda item: item["isolation"]["mounts"]["writable"].append("/sandbox/home"),
            lambda item: item["isolation"].update(backend="bwrap"),
            lambda item: item["isolation"]["tools"].reverse(),
            lambda item: item["isolation"]["tools"][0].update(version=""),
        ]
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                candidate = json.loads(json.dumps(report))
                mutate(candidate)
                raw = (json.dumps(candidate, indent=2) + "\n").encode()
                self.assertFalse(validate_report(raw, "preflight"))

    def test_captures_require_all_pre_capture_gates(self):
        report = self.complete_preflight()
        report.update(status="incomplete", failure_code="isolation_failed")
        report["mode"] = "run"
        report["cases"] = [{"id": CASES[0]["id"], "argv": CASES[0]["argv"], "qualification": "unproven", "stdout_base64": "", "stderr_base64": "", "exit_code": 0, "signal": None, "timed_out": False, "output_limited": False, "elapsed_ms": 0}]
        report["isolation"]["controls"][3]["status"] = "fail"
        raw = (json.dumps(report, indent=2) + "\n").encode()
        self.assertFalse(validate_report(raw, "run"))

        report["isolation"]["controls"][3]["status"] = "unavailable"
        raw = (json.dumps(report, indent=2) + "\n").encode()
        self.assertFalse(validate_report(raw, "run"))

        report["isolation"]["controls"][3]["status"] = "pass"
        report["identity"]["verified"] = False
        report["failure_code"] = "identity_unverified"
        raw = (json.dumps(report, indent=2) + "\n").encode()
        self.assertFalse(validate_report(raw, "run"))

    def test_application_mounts_are_mode_scoped(self):
        preflight = self.complete_preflight()
        app_mounts = ["/sandbox/cwd/bunfig.toml", "/sandbox/cwd/tsconfig.json", "/sandbox/cwd/node_modules"]
        for mount in app_mounts:
            candidate = json.loads(json.dumps(preflight))
            candidate["isolation"]["mounts"]["readonly"] = sorted(["/baseline", mount])
            raw = (json.dumps(candidate, indent=2) + "\n").encode()
            self.assertFalse(validate_report(raw, "preflight"), mount)

        run = self.complete_run()
        raw = (json.dumps(run, indent=2) + "\n").encode()
        self.assertTrue(validate_report(raw, "run"))
        for mount in app_mounts:
            candidate = json.loads(json.dumps(run))
            candidate["isolation"]["mounts"]["readonly"].remove(mount)
            raw = (json.dumps(candidate, indent=2) + "\n").encode()
            self.assertFalse(validate_report(raw, "run"), mount)

if __name__ == "__main__":
    unittest.main()
