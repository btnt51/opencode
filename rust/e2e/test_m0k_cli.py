"""Public contract tests for the pinned M0K CLI declaration artifact.

Expected declarations are transcribed from specs/rust-m0k-public-contract.md.
The test intentionally invokes only the documented generator CLI; it does not
import application modules or inspect implementation files.
"""

import hashlib
import json
import os
import re
import shlex
import subprocess
import tempfile
import unittest
from pathlib import Path


REPO = Path(os.environ["OPENCODE_REPO"])
BUN = os.environ["OPENCODE_BUN"]
CLI = REPO / "rust/tools/generate-cli.ts"
UNAVAILABLE_CLI = Path(os.environ["OPENCODE_M0K_UNAVAILABLE_GENERATOR"])
MUTATED_CLI = Path(os.environ["OPENCODE_M0K_MUTATED_GENERATOR"])
BASELINE = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
ROOT_KEYS = [
    "schema_version", "baseline_commit", "commands", "globals", "runtime_inputs",
    "sources", "unresolved", "limitations", "declaration_enumeration_complete",
    "behavior_qualified", "full_m0_complete",
]
COMMAND_KEYS = ["id", "path", "parent_id", "name", "aliases", "children", "description", "params", "source"]
PARAM_KEYS = [
    "id", "key", "kind", "name", "type", "aliases", "optional", "default", "choices",
    "hidden", "cardinality", "schema", "transform", "description", "source",
]
SOURCE_PATHS = [
    "bun.lock", "package.json", "packages/cli/package.json",
    "packages/cli/src/commands/commands.ts", "packages/cli/src/framework/runtime.ts",
    "packages/cli/src/framework/spec.ts", "packages/cli/src/index.ts",
    "packages/cli/src/services/updater.ts", "packages/cli/src/version.ts",
]
RUNTIME_INPUTS = [
    "root_name_build_override", "version_build_value_or_local", "channel_build_value_or_local",
    "artifact_build_value_or_cli",
]
LIMITATIONS = [
    "framework_generated_options_and_parser_error_rendering_unqualified",
    "local_option_inheritance_and_boolean_negation_unqualified",
    "handler_defaults_environment_config_and_runtime_errors_unqualified",
    "pair_url_transform_runtime_behavior_unqualified",
    "cli_runtime_help_and_argument_validation_corpus_required_next",
    "legacy_platform_and_remaining_m0_obligations_open",
    "full_m0_m2_m3_remain_open",
]

# Each row is one command path followed by the independent compact parameter
# matrix from the public contract. A blank suffix means no local parameters.
MATRIX = """
$|S P @directory? !continue(c) session(s) prompt
upgrade|@target? choice:method(m)?=[curl,npm,pnpm,bun,yarn,vp,brew]
uninstall|!keepConfig/keep-config(c) !keepData/keep-data(d) !dryRun/dry-run !force(f)
acp|
api|S @request/"operation | method path"{variadic:1..2} data(d) header(H){atMost:null..100} kv:param
debug|
debug agents|
debug config|
debug paths|@choice:name?=[db,home,data,config,cache,state,tmp,bin,log,repos]
auth|
auth list|S choice:format=[default,json];default=default
auth login|S @target? method answer{atMost:null..100}
auth logout|S @target? @credential?
auth switch|S @target? @credential?
mcp|
mcp list|
mcp add|@name @command{variadic:0..null} url kv:header kv:env !global
mcp auth|@name
mcp logout|@name
plugin|
plugin list|!builtin
plugin add|@package
plugin check|@target?
plugin update|@target?
plugin remove|@package
models|S
stats|S i:days? i:year? !all project !models !tools !cost !full i:limit(default=5) !json
mini|S !continue(c) session(s) !fork replay(optionalboolean) i:replayLimit/replay-limit? model(m) agent prompt !demo(hidden)
run|S @message{variadic:0..null} !continue(c) session(s) !fork model(m) agent choice:format=[default,json];default=default file(f){atMost:null..100} title !thinking P
session|
session list|S i:maxCount/max-count(n)? choice:format=[table,json];default=table
session delete|S @sessionID
session export|S @session? !sanitize
session import|S @file directory
service|
service start|
service restart|
service status|
service stop|
service get|@key? @name?
service set|@key @value @nestedValue/env-value?
service unset|@key @name?
reload|S
pair|url
serve|hostname i:port? cors{atLeast:0..null} !service !stdio
""".strip()

SCHEMAS = {
    ("stats", "days"): "Schema.Int.check(Schema.isGreaterThanOrEqualTo(0))",
    ("stats", "year"): "Schema.Int.check(Schema.isBetween({ minimum: 1970, maximum: 9_999 }))",
    ("stats", "limit"): "Schema.Int.check(Schema.isGreaterThanOrEqualTo(1))",
    ("session", "list", "maxCount"): "Schema.Int.check(Schema.isGreaterThanOrEqualTo(1))",
    ("serve", "cors"): "Schema.NonEmptyString",
}


def _generator_args(cli, *args):
    return [BUN, "--no-env-file", str(cli), *map(str, args)]


def _run(cli, cwd, *args, extra_env=None):
    env = os.environ.copy()
    env.update(extra_env or {})
    return subprocess.run(
        _generator_args(cli, *args), cwd=cwd, text=True, capture_output=True,
        env=env, timeout=30, check=False,
    )


def _error(result, status, message):
    assert result.returncode == status
    assert result.stdout == ""
    assert result.stderr == message + "\n"


def _parse_matrix():
    commands = []
    for row in MATRIX.splitlines():
        path_text, _, params_text = row.partition("|")
        path = [] if path_text == "$" else path_text.split()
        commands.append((path, shlex.split(params_text)))
    return commands


def _parameter(command_path, raw):
    cardinality = None
    match = re.search(r"\{(variadic|atMost|atLeast):([^}]+)\}$", raw)
    if match:
        mode, bounds = match.groups()
        lower, _, upper = bounds.partition("..")
        cardinality = {
            "modifier": mode,
            "min": None if lower == "null" else int(lower),
            "max": None if upper == "null" else int(upper),
        }
        raw = raw[:match.start()]
    explicit_default = None
    default_match = re.search(r"\(default=([^)]*)\)$", raw)
    if default_match:
        explicit_default = default_match.group(1)
        raw = raw[:default_match.start()]
    hidden = raw.endswith("(hidden)")
    raw = raw.removesuffix("(hidden)")
    optional_boolean = raw.endswith("(optionalboolean)")
    raw = raw.removesuffix("(optionalboolean)")
    choices = []
    choice_default = None
    choice_match = re.search(r"=\[([^]]*)\](?:;default=([^ ]+))?$", raw)
    if choice_match:
        choices = choice_match.group(1).split(",")
        choice_default = choice_match.group(2)
        raw = raw[:choice_match.start()]
    optional_marker = raw.endswith("?")
    raw = raw.removesuffix("?")
    aliases = []
    alias_match = re.search(r"\(([^()]*)\)$", raw)
    if alias_match:
        aliases = alias_match.group(1).split(",")
        raw = raw[:alias_match.start()]
    kind = "argument" if raw.startswith("@") else "flag"
    negated = raw.startswith("!") or raw.startswith("@!")
    raw = raw.removeprefix("@").removeprefix("!")
    key, slash, spelling = raw.partition("/")
    name = spelling[1:-1] if slash and spelling.startswith('"') and spelling.endswith('"') else spelling if slash else key
    if optional_boolean:
        typ = "boolean"
    elif key.startswith("choice:"):
        key = key.removeprefix("choice:")
        if not slash:
            name = key
        typ = "choice"
    elif key.startswith("i:"):
        key = key.removeprefix("i:")
        if not slash:
            name = key
        typ = "integer"
    elif key.startswith("kv:"):
        key = key.removeprefix("kv:")
        if not slash:
            name = key
        typ = "keyValuePair"
    elif raw.startswith("S"):
        key, name, typ = "standalone", "standalone", "boolean"
    elif raw.startswith("P"):
        # Expanded independently below; this marker is never a real parameter.
        raise AssertionError("modifier marker P must be expanded before parsing")
    else:
        typ = "boolean" if negated else "string"
        if kind == "argument":
            typ = "string"
    if kind == "flag" and key == "standalone":
        typ = "boolean"
    if cardinality and kind == "argument":
        optional = False
    elif kind == "argument":
        optional = optional_marker
    elif explicit_default is not None or choice_default is not None:
        optional = False
    elif cardinality is not None:
        optional = False
    elif typ in ("integer", "keyValuePair") or optional_marker or typ == "choice":
        optional = True
    else:
        optional = False if explicit_default is not None or negated else True
    default = {"resolution": "literal", "value": False} if negated else None
    if explicit_default is not None:
        default = {"resolution": "literal", "value": int(explicit_default)}
    if choice_default is not None:
        default = {"resolution": "literal", "value": choice_default}
    schema = SCHEMAS.get(tuple(command_path) + (key,))
    transform = None
    if tuple(command_path) == ("pair",) and key == "url":
        transform = {
            "resolution": "dynamic",
            "error": "Expected an HTTP(S) server URL without credentials, query parameters, or a fragment",
        }
    return {
        "key": key, "kind": kind, "name": name, "type": typ, "aliases": aliases,
        "optional": optional, "default": default, "choices": choices, "hidden": hidden,
        "cardinality": cardinality, "schema": schema, "transform": transform,
        "description": None,
    }


def _expand_parameters(path, tokens):
    expanded = []
    for token in tokens:
        if token == "S":
            expanded.extend(["!standalone", "server"])
            continue
        if token == "P":
            expanded.extend(["!auto", "!yolo(hidden)", "!dangerouslySkipPermissions/dangerously-skip-permissions(hidden)"])
            continue
        expanded.append(token)
    return [_parameter(path, token) for token in expanded]


def expected_projection():
    commands = []
    unresolved = []
    for path, tokens in _parse_matrix():
        command_id = "cli:$" if not path else "cli:" + "/".join(path)
        parent_id = None if not path else "cli:" + ("/".join(path[:-1]) or "$")
        params = _expand_parameters(path, tokens)
        for param in params:
            param["id"] = command_id + ":param:" + param["key"]
            param["source"] = None
            if param["default"] is None:
                param["default"] = {"resolution": "absent", "value": None}
        command = {
        "id": command_id, "path": path, "parent_id": parent_id,
            "name": ({"resolution": "dynamic", "value": None, "fallback": "opencode"}
                     if not path else {"resolution": "literal", "value": path[-1], "fallback": None}),
            "aliases": ["update"] if path == ["upgrade"] else [],
            "children": [],
            "description": None, "params": params, "source": None,
        }
        commands.append(command)
    for command in commands:
        command["children"] = [child["id"] for child in commands if child["parent_id"] == command["id"]]
    return sorted(commands, key=lambda command: command["id"])


class M0KDeclarationTests(unittest.TestCase):
    def _generate(self, cli, cwd, *args):
        return _run(cli, cwd, *args)

    def test_schema_and_independent_matrix(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "artifact.json"
            result = self._generate(CLI, temp, "--output", output)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
            raw = output.read_bytes()
            doc = json.loads(raw)
        self.assertEqual(raw, (json.dumps(doc, ensure_ascii=False, indent=2) + "\n").encode())
        self.assertEqual(list(doc), ROOT_KEYS)
        self.assertEqual(doc["schema_version"], "m0k/1")
        self.assertEqual(doc["baseline_commit"], BASELINE)
        self.assertEqual((doc["declaration_enumeration_complete"], doc["behavior_qualified"], doc["full_m0_complete"]), (True, False, False))
        self.assertEqual(doc["runtime_inputs"], RUNTIME_INPUTS)
        self.assertEqual(doc["limitations"], LIMITATIONS)
        self.assertEqual(len(doc["commands"]), 45)
        self.assertEqual(sum(len(command["params"]) for command in doc["commands"]), 121)
        expected = expected_projection()
        self.assertEqual(len(expected), 45)
        expected_params = [param for command in expected for param in command["params"]]
        self.assertEqual(len(expected_params), 121)
        self.assertEqual(sum(param["kind"] == "flag" for param in expected_params), 93)
        self.assertEqual(sum(param["kind"] == "argument" for param in expected_params), 28)
        self.assertEqual(sum(param["default"]["resolution"] == "literal" for param in expected_params), 47)
        self.assertEqual(sum(param["optional"] for param in expected_params), 57)
        self.assertEqual(sum(param["hidden"] for param in expected_params), 5)
        self.assertEqual(sum(len(param["aliases"]) for param in expected_params), 16)
        self.assertEqual({typ: sum(param["type"] == typ for param in expected_params if param["kind"] == "flag") for typ in ("boolean", "string", "integer", "choice", "keyValuePair")},
                         {"boolean": 44, "string": 36, "integer": 6, "choice": 4, "keyValuePair": 3})
        self.assertEqual({typ: sum(param["type"] == typ for param in expected_params if param["kind"] == "argument") for typ in ("string", "choice")},
                         {"string": 27, "choice": 1})
        self.assertEqual([command["id"] for command in doc["commands"]], [command["id"] for command in expected])
        for actual, wanted in zip(doc["commands"], expected):
            self.assertEqual(list(actual), COMMAND_KEYS)
            self.assertEqual((actual["id"], actual["path"], actual["parent_id"], actual["name"], actual["aliases"]),
                             (wanted["id"], wanted["path"], wanted["parent_id"], wanted["name"], wanted["aliases"]))
            self.assertEqual(actual["children"], wanted["children"])
            self.assertIsInstance(actual["description"], (str, type(None)))
            self.assertEqual(len(actual["params"]), len(wanted["params"]))
            for param, reference in zip(actual["params"], wanted["params"]):
                self.assertEqual(list(param), PARAM_KEYS)
                for key in ("id", "key", "kind", "name", "type", "aliases", "optional", "default", "choices", "hidden", "cardinality", "schema", "transform"):
                    self.assertEqual(param[key], reference[key], f"{actual['id']} {key}")
                self.assertEqual(list(param["default"]), ["resolution", "value"])
                self.assertIn(param["default"]["resolution"], ("absent", "literal"))
                if param["default"]["resolution"] == "absent":
                    self.assertIsNone(param["default"]["value"])
                self.assertIsNone(param["cardinality"]) if param["cardinality"] is None else self.assertEqual(list(param["cardinality"]), ["modifier", "min", "max"])
                if param["transform"] is not None:
                    self.assertEqual(list(param["transform"]), ["resolution", "error"])
                    self.assertEqual(param["transform"]["resolution"], "dynamic")
                self.assertIsInstance(param["description"], (str, type(None)))
                self.assertIsInstance(param["source"], dict)
                self.assertEqual(list(param["source"]), ["path", "line"])
                self.assertIn(param["source"]["path"], SOURCE_PATHS)
                self.assertIs(type(param["source"]["line"]), int)
                self.assertGreater(param["source"]["line"], 0)
            self.assertIsInstance(actual["source"], dict)
            self.assertEqual(list(actual["source"]), ["path", "line"])
            self.assertIn(actual["source"]["path"], SOURCE_PATHS)
            self.assertIs(type(actual["source"]["line"]), int)
            self.assertGreater(actual["source"]["line"], 0)
        actual_params = [param for command in doc["commands"] for param in command["params"]]
        self.assertEqual(sum(param["kind"] == "flag" for param in actual_params), 93)
        self.assertEqual(sum(param["kind"] == "argument" for param in actual_params), 28)
        flags = [param for param in actual_params if param["kind"] == "flag"]
        arguments = [param for param in actual_params if param["kind"] == "argument"]
        self.assertEqual({typ: sum(param["type"] == typ for param in flags) for typ in ("boolean", "string", "integer", "choice", "keyValuePair")},
                         {"boolean": 44, "string": 36, "integer": 6, "choice": 4, "keyValuePair": 3})
        self.assertEqual({typ: sum(param["type"] == typ for param in arguments) for typ in ("string", "choice")},
                         {"string": 27, "choice": 1})
        self.assertEqual(sum(param["cardinality"] is not None for param in actual_params), 7)
        self.assertEqual(sum(param["default"]["resolution"] == "literal" for param in actual_params), 47)
        self.assertEqual(sum(param["default"]["resolution"] == "absent" for param in actual_params), 74)
        self.assertEqual(sum(param["hidden"] for param in actual_params), 5)
        self.assertEqual(sum(len(param["aliases"]) for param in actual_params), 16)
        self.assertEqual(sum(param["kind"] == "argument" and not param["optional"] and param["cardinality"] is None for param in actual_params), 10)
        self.assertEqual(sum(bool(command["children"]) for command in doc["commands"]), 7)
        self.assertEqual(sum(len(command["children"]) for command in doc["commands"]), 44)
        self.assertEqual(sum(not command["children"] for command in doc["commands"]), 38)
        self.assertEqual(len(doc["globals"]), 1)
        global_flag = doc["globals"][0]
        self.assertEqual(list(global_flag), PARAM_KEYS)
        self.assertEqual(global_flag["key"], "print-logs")
        self.assertEqual(global_flag["id"], "cli:global:print-logs")
        self.assertEqual(global_flag["name"], "print-logs")
        self.assertEqual(global_flag["type"], "boolean")
        self.assertEqual(global_flag["kind"], "flag")
        self.assertEqual(global_flag["default"], {"resolution": "literal", "value": False})
        self.assertEqual(global_flag["choices"], [])
        self.assertEqual(global_flag["description"], "Print logs to stderr (server logs require --standalone)")
        self.assertEqual(global_flag["aliases"], [])
        self.assertFalse(global_flag["hidden"])
        self.assertFalse(global_flag["optional"])
        self.assertIsNone(global_flag["cardinality"])
        self.assertIsNone(global_flag["schema"])
        self.assertIsNone(global_flag["transform"])
        self.assertEqual(global_flag["source"], {"path": "packages/cli/src/commands/commands.ts", "line": 7})
        self.assertEqual([item["path"] for item in doc["sources"]], SOURCE_PATHS)
        self.assertEqual(len(doc["sources"]), 9)
        self.assertTrue(all(list(item) == ["path", "blob"] for item in doc["sources"]))
        self.assertTrue(all(re.fullmatch(r"[0-9a-f]{40}", item["blob"]) for item in doc["sources"]))
        self.assertEqual([(item["owner_id"], item["field"], item["reason"]) for item in doc["unresolved"]],
                         [("cli:$", "name", "dynamic_declaration"), ("cli:pair:param:url", "transform", "dynamic_declaration")])
        self.assertTrue(all(list(item) == ["owner_id", "field", "reason", "source"] for item in doc["unresolved"]))
        self.assertTrue(all(list(item["source"]) == ["path", "line"] and item["source"]["path"] in SOURCE_PATHS and type(item["source"]["line"]) is int and item["source"]["line"] > 0 for item in doc["unresolved"]))
        self.assertEqual(doc["unresolved"][0]["source"]["path"], "packages/cli/src/commands/commands.ts")
        self.assertEqual(doc["unresolved"][1]["source"]["path"], "packages/cli/src/commands/commands.ts")

    def test_write_check_order_cwd_and_read_only(self):
        with tempfile.TemporaryDirectory(prefix="m0k cwd with spaces ") as temp:
            outside = Path(temp)
            (outside / "nested").mkdir()
            output = Path("nested/result file.json")
            first = self._generate(CLI, outside, "--output", output)
            self.assertEqual((first.returncode, first.stdout, first.stderr), (0, "", ""))
            artifact = outside / output
            before = artifact.read_bytes()
            digest = hashlib.sha256(before).hexdigest()
            second = self._generate(CLI, outside, "--output", output, "--check")
            self.assertEqual((second.returncode, second.stdout, second.stderr), (0, "", ""))
            third = self._generate(CLI, outside, "--check", "--output", output)
            self.assertEqual((third.returncode, third.stdout, third.stderr), (0, "", ""))
            default_check = self._generate(CLI, outside, "--check")
            self.assertEqual((default_check.returncode, default_check.stdout, default_check.stderr), (0, "", ""))
            self.assertEqual(hashlib.sha256(artifact.read_bytes()).hexdigest(), digest)
            self.assertEqual(sorted(p.name for p in artifact.parent.iterdir()), [artifact.name])

    def test_output_is_independent_of_cwd_local_config_and_synthetic_environment(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            configured = root / "configured"
            clean = root / "clean"
            configured.mkdir()
            clean.mkdir()
            (configured / "opencode.json").write_text('{"model":"local-only"}')
            (configured / ".env").write_text("OPENCODE_TEST_VALUE=local-only\n")
            first = _run(CLI, configured, "--output", "result.json", extra_env={"OPENCODE_M0K_SYNTHETIC_NOISE": "first"})
            second = _run(CLI, clean, "--output", "result.json", extra_env={"OPENCODE_M0K_SYNTHETIC_NOISE": "second"})
            self.assertEqual((first.returncode, first.stdout, first.stderr), (0, "", ""))
            self.assertEqual((second.returncode, second.stdout, second.stderr), (0, "", ""))
            self.assertEqual((configured / "result.json").read_bytes(), (clean / "result.json").read_bytes())

    def test_cli_argument_errors(self):
        cases = [
            (("--bogus",), 2, "error: usage: generate-cli.ts [--check] [--output <path>]"),
            (("extra",), 2, "error: usage: generate-cli.ts [--check] [--output <path>]"),
            (("--help",), 2, "error: usage: generate-cli.ts [--check] [--output <path>]"),
            (("--check", "--check"), 2, "error: usage: generate-cli.ts [--check] [--output <path>]"),
            (("--output", "x", "--output", "y"), 2, "error: usage: generate-cli.ts [--check] [--output <path>]"),
            (("--output",), 2, "error: usage: generate-cli.ts [--check] [--output <path>]"),
            (("--output", "-bad"), 2, "error: usage: generate-cli.ts [--check] [--output <path>]"),
        ]
        with tempfile.TemporaryDirectory() as temp:
            for args, status, message in cases:
                with self.subTest(args=args):
                    _error(_run(CLI, temp, *args), status, message)
            _error(_run(UNAVAILABLE_CLI, temp, "--bogus"), 2, "error: usage: generate-cli.ts [--check] [--output <path>]")

    def test_documented_check_errors_preserve_destination(self):
        with tempfile.TemporaryDirectory() as temp:
            cwd = Path(temp)
            absent = _run(CLI, cwd, "--check", "--output", "missing.json")
            _error(absent, 1, "error: artifact missing: missing.json")
            unreadable_path = cwd / "directory.json"
            unreadable_path.mkdir()
            unreadable = _run(CLI, cwd, "--check", "--output", "directory.json")
            _error(unreadable, 1, "error: cannot read artifact: directory.json")
            drift_path = cwd / "drift.json"
            drift_path.write_bytes(b"sentinel\n")
            drift = _run(CLI, cwd, "--check", "--output", "drift.json")
            _error(drift, 1, "error: artifact differs: drift.json")
            self.assertEqual(drift_path.read_bytes(), b"sentinel\n")

    def test_write_failure_preserves_existing_destination(self):
        with tempfile.TemporaryDirectory() as temp:
            cwd = Path(temp)
            destination = cwd / "sentinel.json"
            destination.write_bytes(b"keep me")
            result = _run(CLI, cwd, "--output", "missing/parent.json")
            _error(result, 1, "error: cannot write artifact: missing/parent.json")
            self.assertEqual(destination.read_bytes(), b"keep me")
            self.assertEqual(sorted(str(path.relative_to(cwd)) for path in cwd.rglob("*")), ["sentinel.json"])

    def test_existing_directory_destination_write_failure_preserves_contents(self):
        with tempfile.TemporaryDirectory() as temp:
            cwd = Path(temp)
            destination = cwd / "blocked.json"
            destination.mkdir()
            marker = destination / "keep.txt"
            marker.write_bytes(b"preserve this child")
            result = _run(CLI, cwd, "--output", "blocked.json")
            _error(result, 1, "error: cannot write artifact: blocked.json")
            self.assertEqual(marker.read_bytes(), b"preserve this child")
            self.assertEqual(sorted(path.name for path in cwd.iterdir()), ["blocked.json"])

    def test_missing_pinned_git_data_is_reported_without_write(self):
        with tempfile.TemporaryDirectory() as temp:
            cwd = Path(temp)
            destination = cwd / "keep.json"
            destination.write_bytes(b"sentinel")
            result = _run(UNAVAILABLE_CLI, cwd, "--output", destination)
            _error(result, 1, "error: required baseline Git data unavailable")
            self.assertEqual(destination.read_bytes(), b"sentinel")
            precedence = _run(UNAVAILABLE_CLI, cwd, "--output", "missing/parent.json")
            _error(precedence, 1, "error: required baseline Git data unavailable")

    def test_local_checkout_substitution_does_not_change_pinned_artifact(self):
        with tempfile.TemporaryDirectory() as temp:
            cwd = Path(temp)
            reference = cwd / "reference.json"
            substituted = cwd / "substituted.json"
            standard = _run(CLI, cwd, "--output", reference)
            local_substitution = _run(MUTATED_CLI, cwd, "--output", substituted)
            self.assertEqual((standard.returncode, standard.stdout, standard.stderr), (0, "", ""))
            self.assertEqual((local_substitution.returncode, local_substitution.stdout, local_substitution.stderr), (0, "", ""))
            self.assertEqual(reference.read_bytes(), substituted.read_bytes())


if __name__ == "__main__":
    unittest.main()
