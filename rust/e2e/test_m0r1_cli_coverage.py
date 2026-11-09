"""Public contract tests for M0-R1 CLI help, diagnostics, and controller reports.

The tests call only the documented CLI controller interface or validate supplied
public report data. They never launch the application capture themselves.
"""

import base64
import hashlib
import json
import os
import posixpath
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

TASK = "M0-R1-CLI"
ACCEPTED_SHA256 = "6b7f91014ddae6002d325b317de1661f3925568963337d0c089d316029323faf"
LIMITATIONS = [
    "raw_capture_only", "semantic_adjudication_required",
    "thirdparty_transitive_file_content_not_fully_qualified",
    "handler_config_environment_and_positive_boundaries_open",
    "rust_cli_parity_unqualified", "full_m0_remains_open",
]
M0L_LIMITATIONS = [
    "phase1_raw_capture_only", "all_cli_outcomes_unproven_until_phase2_adjudication",
    "thirdparty_transitive_file_content_not_fully_qualified", "no_handler_or_runtime_parity_claim",
    "m0l_qualification_remains_open", "full_m0_remains_open",
]

# Flag rows are (name, type, short alias, hidden); argument rows are
# (name, type, syntax), where syntax is req/opt/reqvar/optvar.
B, S, I, C, K = "boolean", "string", "integer", "choice", "key=value"
def flags(*rows):
    return [(name, kind, alias, hidden) for name, kind, alias, hidden in rows]
def args(*rows):
    return [(name, kind, syntax) for name, kind, syntax in rows]

COMMANDS = {
    "": {"flags": flags(("standalone", B, None, False), ("server", S, None, False), ("auto", B, None, False), ("yolo", B, None, True), ("dangerously-skip-permissions", B, None, True), ("continue", B, "c", False), ("session", S, "s", False), ("prompt", S, None, False)), "args": args(("directory", S, "opt"))},
    "upgrade": {"flags": flags(("method", C, "m", False)), "args": args(("target", S, "opt"))},
    "uninstall": {"flags": flags(("keep-config", B, "c", False), ("keep-data", B, "d", False), ("dry-run", B, None, False), ("force", B, "f", False))},
    "acp": {},
    "api": {"flags": flags(("standalone", B, None, False), ("server", S, None, False), ("data", S, "d", False), ("header", S, "H", False), ("param", K, None, False)), "args": args(("operation | method path", S, "reqvar"))},
    "debug": {}, "debug/agents": {}, "debug/config": {},
    "debug/paths": {"args": args(("name", C, "opt"))},
    "auth": {},
    "auth/list": {"flags": flags(("standalone", B, None, False), ("server", S, None, False), ("format", C, None, False))},
    "auth/login": {"flags": flags(("standalone", B, None, False), ("server", S, None, False), ("method", S, None, False), ("answer", S, None, False)), "args": args(("target", S, "opt"))},
    "auth/logout": {"flags": flags(("standalone", B, None, False), ("server", S, None, False)), "args": args(("target", S, "opt"), ("credential", S, "opt"))},
    "auth/switch": {"flags": flags(("standalone", B, None, False), ("server", S, None, False)), "args": args(("target", S, "opt"), ("credential", S, "opt"))},
    "mcp": {}, "mcp/list": {},
    "mcp/add": {"flags": flags(("url", S, None, False), ("header", K, None, False), ("env", K, None, False), ("global", B, None, False)), "args": args(("name", S, "req"), ("command", S, "optvar"))},
    "mcp/auth": {"args": args(("name", S, "req"))}, "mcp/logout": {"args": args(("name", S, "req"))},
    "plugin": {}, "plugin/list": {"flags": flags(("builtin", B, None, False))},
    "plugin/add": {"args": args(("package", S, "req"))}, "plugin/check": {"args": args(("target", S, "opt"))},
    "plugin/update": {"args": args(("target", S, "opt"))}, "plugin/remove": {"args": args(("package", S, "req"))},
    "models": {"flags": flags(("standalone", B, None, False), ("server", S, None, False))},
    "stats": {"flags": flags(("standalone", B, None, False), ("server", S, None, False), ("days", I, None, False), ("year", I, None, False), ("all", B, None, False), ("project", S, None, False), ("models", B, None, False), ("tools", B, None, False), ("cost", B, None, False), ("full", B, None, False), ("limit", I, None, False), ("json", B, None, False))},
    "mini": {"flags": flags(("standalone", B, None, False), ("server", S, None, False), ("continue", B, "c", False), ("session", S, "s", False), ("fork", B, None, False), ("replay", B, None, False), ("replay-limit", I, None, False), ("model", S, "m", False), ("agent", S, None, False), ("prompt", S, None, False), ("demo", B, None, True))},
    "run": {"flags": flags(("standalone", B, None, False), ("server", S, None, False), ("continue", B, "c", False), ("session", S, "s", False), ("fork", B, None, False), ("model", S, "m", False), ("agent", S, None, False), ("format", C, None, False), ("file", S, "f", False), ("title", S, None, False), ("thinking", B, None, False), ("auto", B, None, False), ("yolo", B, None, True), ("dangerously-skip-permissions", B, None, True)), "args": args(("message", S, "optvar"))},
    "session": {},
    "session/list": {"flags": flags(("standalone", B, None, False), ("server", S, None, False), ("max-count", I, "n", False), ("format", C, None, False))},
    "session/delete": {"flags": flags(("standalone", B, None, False), ("server", S, None, False)), "args": args(("sessionID", S, "req"))},
    "session/export": {"flags": flags(("standalone", B, None, False), ("server", S, None, False), ("sanitize", B, None, False)), "args": args(("session", S, "opt"))},
    "session/import": {"flags": flags(("standalone", B, None, False), ("server", S, None, False), ("directory", S, None, False)), "args": args(("file", S, "req"))},
    "service": {}, "service/start": {}, "service/restart": {}, "service/status": {}, "service/stop": {},
    "service/get": {"args": args(("key", S, "opt"), ("name", S, "opt"))},
    "service/set": {"args": args(("key", S, "req"), ("value", S, "req"), ("env-value", S, "opt"))},
    "service/unset": {"args": args(("key", S, "req"), ("name", S, "opt"))},
    "reload": {"flags": flags(("standalone", B, None, False), ("server", S, None, False))},
    "pair": {"flags": flags(("url", S, None, False))},
    "serve": {"flags": flags(("hostname", S, None, False), ("port", I, None, False), ("cors", S, None, False), ("service", B, None, False), ("stdio", B, None, False))},
}
CHILDREN = {
    "": ["upgrade", "uninstall", "acp", "api", "debug", "auth", "mcp", "plugin", "models", "stats", "mini", "run", "session", "service", "reload", "pair", "serve", "update"],
    "debug": ["agents", "config", "paths"], "auth": ["list", "login", "logout", "switch"],
    "mcp": ["list", "add", "auth", "logout"], "plugin": ["list", "add", "check", "update", "remove"],
    "session": ["list", "delete", "export", "import"],
    "service": ["start", "restart", "status", "stop", "get", "set", "unset"],
}
CHILD_GROUPS = {
    "": [("upgrade", "update"), ("uninstall",), ("acp",), ("api",), ("debug",), ("auth",), ("mcp",), ("plugin",), ("models",), ("stats",), ("mini",), ("run",), ("session",), ("service",), ("reload",), ("pair",), ("serve",)],
    **{parent: [(child,) for child in names] for parent, names in CHILDREN.items() if parent},
}
ACCEPTED_PATHS = ["", "upgrade", "run", "stats", "session/list", "pair"]
NEW_PATHS = sorted(set(COMMANDS) - set(ACCEPTED_PATHS), key=lambda path: path.replace("/", " "))

GLOBAL_FLAGS = [("help", B, "h"), ("version", B, "v"), ("wizard", B, None), ("completions", None, None), ("log-level", None, None), ("print-logs", B, None)]
GLOBAL_CHOICES = {
    "completions": ("bash", "zsh", "fish", "sh"),
    "log-level": ("all", "trace", "debug", "info", "warn", "warning", "error", "fatal", "none"),
}
CHOICES = {
    "upgrade/method": ("curl", "npm", "pnpm", "bun", "yarn", "vp", "brew"),
    "auth/list/format": ("default", "json"), "run/format": ("default", "json"),
    "session/list/format": ("table", "json"),
    "debug/paths/name": ("db", "home", "data", "config", "cache", "state", "tmp", "bin", "log", "repos"),
}
BOOLEAN_EXPECTED = ("true", "yes", "on", "1", "y", "false", "no", "off", "0", "n")

INVALID = [
    ("api-missing-request", ["api"], "api", "operation | method path", "0 values", ("at least", "1", "value")),
    ("mcp-add-missing-name", ["mcp", "add"], "mcp/add", "name", None, ("required", "argument")),
    ("mcp-auth-missing-name", ["mcp", "auth"], "mcp/auth", "name", None, ("required", "argument")),
    ("mcp-logout-missing-name", ["mcp", "logout"], "mcp/logout", "name", None, ("required", "argument")),
    ("plugin-add-missing-package", ["plugin", "add"], "plugin/add", "package", None, ("required", "argument")),
    ("plugin-remove-missing-package", ["plugin", "remove"], "plugin/remove", "package", None, ("required", "argument")),
    ("service-set-missing-key", ["service", "set"], "service/set", "key", None, ("required", "argument")),
    ("service-set-missing-value", ["service", "set", "m0r1"], "service/set", "value", None, ("required", "argument")),
    ("service-unset-missing-key", ["service", "unset"], "service/unset", "key", None, ("required", "argument")),
    ("auth-list-invalid-format", ["auth", "list", "--format", "m0r1-invalid"], "auth/list", "format", "m0r1-invalid", ("default", "json")),
    ("debug-paths-invalid-name", ["debug", "paths", "m0r1-invalid"], "debug/paths", "name", "m0r1-invalid", ("invalid", "argument", *CHOICES["debug/paths/name"])),
    ("mini-invalid-replay-limit", ["mini", "--replay-limit", "abc"], "mini", "replay-limit", "abc", ("finite", "number")),
    ("serve-invalid-port", ["serve", "--port", "abc"], "serve", "port", "abc", ("finite", "number")),
    ("stats-inline-negative-days", ["stats", "--days=-1"], "stats", "days", "-1", ("greater than or equal to", "0")),
    ("serve-empty-cors", ["serve", "--cors="], "serve", "cors", "", ("nonempty", "string")),
    ("api-invalid-param", ["api", "GET", "/m0r1", "--param", "m0r1-invalid"], "api", "param", "m0r1-invalid", ("key=value", "format")),
    ("mcp-add-invalid-header", ["mcp", "add", "m0r1", "--header", "m0r1-invalid"], "mcp/add", "header", "m0r1-invalid", ("key=value", "format")),
    ("mcp-add-invalid-env", ["mcp", "add", "m0r1", "--env", "m0r1-invalid"], "mcp/add", "env", "m0r1-invalid", ("key=value", "format")),
    ("api-header-overflow", ["api", "GET", "/m0r1"] + [x for _ in range(101) for x in ("--header", "m0r1")], "api", "header", "101 occurrences", ("at most", "100", "values")),
    ("auth-answer-overflow", ["auth", "login"] + [x for _ in range(101) for x in ("--answer", "m0r1")], "auth/login", "answer", "101 occurrences", ("at most", "100", "values")),
    ("run-file-overflow", ["run"] + [x for _ in range(101) for x in ("--file", "m0r1")], "run", "file", "101 occurrences", ("at most", "100", "values")),
    ("root-invalid-auto", ["--auto=m0r1-invalid"], "", "auto", "m0r1-invalid", BOOLEAN_EXPECTED),
    ("api-request-overflow", ["api", "GET", "/m0r1", "m0r1-extra"], "api", "operation | method path", "m0r1-extra", ("unexpected", "positional", "argument")),
]
M0L_CASES = [
    ("help-root", ["--help"]), ("help-upgrade", ["upgrade", "--help"]), ("help-update", ["update", "--help"]),
    ("help-run", ["run", "--help"]), ("help-stats", ["stats", "--help"]),
    ("help-session-list", ["session", "list", "--help"]), ("help-pair", ["pair", "--help"]),
    ("root-unknown-flag", ["--m0l-invalid-option"]), ("root-missing-session", ["--session"]),
    ("upgrade-invalid-method", ["upgrade", "--method", "m0l-invalid"]), ("update-invalid-method", ["update", "--method", "m0l-invalid"]),
    ("upgrade-missing-method", ["upgrade", "--method"]), ("run-invalid-format", ["run", "--format", "m0l-invalid"]),
    ("stats-negative-days", ["stats", "--days", "-1"]), ("stats-zero-limit", ["stats", "--limit", "0"]),
    ("stats-low-year", ["stats", "--year", "1969"]), ("stats-high-year", ["stats", "--year", "10000"]),
    ("stats-noninteger-limit", ["stats", "--limit", "abc"]), ("session-list-zero-max", ["session", "list", "--max-count", "0"]),
    ("session-list-invalid-format", ["session", "list", "--format", "m0l-invalid"]),
    ("session-delete-missing-id", ["session", "delete"]), ("session-import-missing-file", ["session", "import"]),
    ("pair-missing-url", ["pair", "--url"]), ("pair-malformed-url", ["pair", "--url", "m0l-invalid"]),
    ("pair-invalid-scheme", ["pair", "--url", "ftp://example.invalid"]),
    ("pair-credentials", ["pair", "--url", "https://user:pass@example.invalid"]),
    ("pair-query", ["pair", "--url", "https://example.invalid/?x=1"]),
    ("pair-fragment", ["pair", "--url", "https://example.invalid/#x"]),
]
VERSIONLESS_WORKSPACE_ROOTS = {
    "@opencode/console-resource": "packages/console/resource",
    "@opencode/posts": "packages/posts",
    "@opencode/script": "packages/script",
    "@opencode/storybook": "packages/storybook",
    "@opencode/files": "services/files",
    "@opencode/www": "services/www",
}


def normalize(text):
    return re.sub(r"\s+", " ", text).strip()


def token(text, value):
    return re.search(r"(?<![\w-])" + re.escape(value) + r"(?![\w-])", text) is not None


def nonempty_string_schema(text):
    return re.search(r"non(?:-\s*|\s+)?empty\s+string", normalize(text), re.IGNORECASE) is not None


def expected_clause(statement):
    match = re.search(r"\bExpected\b\s*:?\s*(.*)$", normalize(statement), re.IGNORECASE)
    return match.group(1) if match else ""


def expected_alternatives(statement, values):
    clause = expected_clause(statement)
    if not clause: return set()
    quoted = re.findall(r'"([^"]+)"', clause)
    if quoted:
        return set(quoted) if len(quoted) == len(set(quoted)) else set()
    matches = [value for value in values if token(clause, value)]
    if any(len(re.findall(r"(?<![\w-])" + re.escape(value) + r"(?![\w-])", clause)) != 1 for value in matches): return set()
    return set(matches)


def cors_nonempty_schema(statement):
    normalized = normalize(statement)
    if not expected_clause(normalized): return False
    if nonempty_string_schema(normalized): return True
    if re.search(r"(?:minimum|min)\s+length\s*(?:of\s*)?0\b|length\s+(?:of\s+)?(?:at\s+least\s+)?0\b", normalized, re.IGNORECASE): return False
    return re.search(r"length\s+(?:of\s+)?(?:at\s+least\s+1|>=\s*1)\b|(?:minimum|min)\s+length\s*(?:of\s*)?1\b", normalized, re.IGNORECASE) is not None


def headings(text):
    titles = {"DESCRIPTION": "DESCRIPTION", "USAGE": "USAGE", "FLAGS": "FLAGS", "ARGUMENTS": "ARGUMENTS", "SUBCOMMANDS": "SUBCOMMANDS", "GLOBAL FLAGS": "GLOBAL FLAGS", "ERROR": "ERRORS", "ERRORS": "ERRORS"}
    lines = text.splitlines()
    found = {}
    for index, line in enumerate(lines):
        title = normalize(line).upper()
        if title in titles:
            end = next((n for n in range(index + 1, len(lines)) if normalize(lines[n]).upper() in titles), len(lines))
            found[titles[title]] = "\n".join(lines[index + 1:end])
    return found


def command_words(path):
    return path.split("/") if path else []


def usage_for(path):
    words = ["opencode"] + command_words(path)
    if path in CHILDREN:
        words.append("<subcommand>")
    words.append("[flags]")
    for name, _kind, syntax in COMMANDS[path].get("args", []):
        if syntax == "req": words.append("<" + name + ">")
        if syntax == "opt": words.append("[<" + name + ">]")
        if syntax == "reqvar": words.append("<" + name + "...>")
        if syntax == "optvar": words.append("[<" + name + "...>]")
    return " ".join(words)


def short_id(path):
    return "help-root" if not path else "help-" + path.replace("/", "-")


def logical_rows(section, kind, expected_names=()):
    rows = []
    lines = section.splitlines()
    if kind == "argument" and expected_names:
        joined = []
        index = 0
        while index < len(lines):
            line = lines[index].strip()
            normalized = normalize(line)
            if not normalized:
                joined.append("")
                index += 1
                continue
            partials = [name for name in expected_names if name.startswith(normalized) and name != normalized]
            combined = normalized
            completed = None
            lookahead = index
            while partials and lookahead + 1 < len(lines) and completed is None:
                lookahead += 1
                combined = normalize(combined + " " + lines[lookahead].strip())
                for name in partials:
                    match = re.match(r"^" + re.escape(name) + r"(?:\.\.\.)?\s+(?:string|integer|choice|key=value)\b", combined)
                    if match:
                        completed = match.group(0)
                        break
            if completed is not None:
                joined.append(completed)
                index = lookahead + 1
                continue
            joined.append(line)
            index += 1
        lines = joined
    for line in lines:
        stripped = line.strip()
        if not stripped: continue
        columns = re.split(r"\s{2,}", stripped, maxsplit=1)
        left = columns[0]
        description = columns[1] if len(columns) > 1 else ""
        if kind == "flag":
            begins_row = re.match(r"^(?:--[A-Za-z0-9][\w-]*|-[A-Za-z]\s*,\s*--[A-Za-z0-9][\w-]*)", left) is not None
        elif kind == "argument":
            type_match = re.search(r"(?<![\w-])(?:string|integer|choice|key=value)(?![\w-])", left)
            prefix = left[:type_match.start()].strip() if type_match else ""
            known = any(prefix == name or prefix == name + "..." for name in expected_names)
            begins_row = type_match is not None and (known or (len(columns) > 1 and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*(?:\.\.\.)?", prefix) is not None))
        elif kind == "subcommand":
            begins_row = re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*(?:\s*,\s*[A-Za-z0-9][A-Za-z0-9-]*)*", left) is not None
        else:
            begins_row = False
        if begins_row:
            rows.append({"declaration": left.strip(), "description": description.strip()})
            continue
        if rows:
            rows[-1]["description"] = normalize(rows[-1]["description"] + " " + stripped)
    return rows


def declaration_flags(section):
    result = []
    for row in logical_rows(section, "flag"):
        declaration = normalize(row["declaration"])
        names = re.findall(r"--([A-Za-z0-9][A-Za-z0-9-]*)", declaration)
        aliases = re.findall(r"(?<![\w-])-[A-Za-z](?![\w-])", declaration)
        types = [kind for kind in (B, S, I, C, K) if re.search(r"(?<![\w-])" + re.escape(kind) + r"(?![\w-])", declaration)]
        for name in names:
            result.append({"name": name, "alias": aliases, "types": types, "declaration": declaration, "description": row["description"]})
    return result


def declaration_arguments(section, expected):
    result = []
    names = sorted((row[0] for row in expected), key=len, reverse=True)
    for row in logical_rows(section, "argument", names):
        declaration = normalize(row["declaration"])
        matched = next((name for name in names if declaration == name or declaration.startswith(name + " ") or declaration.startswith(name + "...")), None)
        types = [kind for kind in (S, I, C, K) if re.search(r"(?<![\w-])" + re.escape(kind) + r"(?![\w-])", declaration)]
        if matched is None:
            type_match = re.search(r"(?<![\w-])(?:string|integer|choice|key=value)(?![\w-])", declaration)
            matched = declaration[:type_match.start()].strip() if type_match else declaration
        result.append({"name": matched, "declaration": declaration, "description": row["description"], "types": types})
    return result


def subcommand_groups(section):
    return [tuple(item.strip() for item in row["declaration"].split(",") if item.strip()) for row in logical_rows(section, "subcommand")]


def validate_help(path, stdout, stderr="", exit_code=0):
    errors = []
    if exit_code != 0: errors.append("help exit code must be zero")
    if stderr: errors.append("help stderr must be empty")
    h = headings(stdout)
    seen = [normalize(line).upper() for line in stdout.splitlines()]
    for title in ("DESCRIPTION", "USAGE", "FLAGS", "ARGUMENTS", "SUBCOMMANDS", "GLOBAL FLAGS"):
        if seen.count(title) > 1: errors.append("duplicate heading: " + title)
    for required in ("DESCRIPTION", "USAGE", "GLOBAL FLAGS"):
        if not h.get(required, "").strip(): errors.append("missing or empty " + required)
    if normalize(h.get("USAGE", "")) != normalize(usage_for(path)):
        errors.append("USAGE must exactly match the ordered contract")
    expected_flags = [row for row in COMMANDS[path].get("flags", []) if not row[3]]
    expected_args = COMMANDS[path].get("args", [])
    if ("FLAGS" in h) != bool(expected_flags): errors.append("FLAGS conditional presence mismatch")
    if ("ARGUMENTS" in h) != bool(expected_args): errors.append("ARGUMENTS conditional presence mismatch")
    if ("SUBCOMMANDS" in h) != (path in CHILDREN): errors.append("SUBCOMMANDS conditional presence mismatch")
    flag_rows = declaration_flags(h.get("FLAGS", ""))
    expected_flag_names = {row[0] for row in expected_flags}
    observed_flag_names = [row["name"] for row in flag_rows]
    if len(observed_flag_names) != len(set(observed_flag_names)) or set(observed_flag_names) != expected_flag_names:
        errors.append("local flag declarations differ from the exact inventory")
    for name, kind, alias, _hidden in expected_flags:
        matching = [row for row in flag_rows if row["name"] == name]
        if len(matching) != 1: continue
        declaration = matching[0]["declaration"]
        types = matching[0]["types"]
        if kind == B and types: errors.append("boolean declaration has a type: " + name)
        if kind != B and types != [kind]: errors.append("flag type mismatch in declaration: " + name)
        if matching[0]["alias"] != (["-" + alias] if alias else []): errors.append("flag alias mismatch in declaration: " + name)
        choices = CHOICES.get(path + "/" + name)
        if choices and any(not token(stdout, choice) for choice in choices): errors.append("flag choice token missing: " + name)
    # Hidden option names are forbidden anywhere in this help document, including prose.
    for name, _kind, _alias, hidden in COMMANDS[path].get("flags", []):
        if hidden and re.search(r"(?<![\w-])--" + re.escape(name) + r"(?![\w-])", stdout): errors.append("hidden option appears in help: --" + name)
    arg_rows = declaration_arguments(h.get("ARGUMENTS", ""), expected_args)
    expected_arg_names = {row[0] for row in expected_args}
    observed_arg_names = [row["name"] for row in arg_rows]
    if len(observed_arg_names) != len(set(observed_arg_names)) or set(observed_arg_names) != expected_arg_names:
        errors.append("argument declarations differ from the exact inventory")
    for name, kind, syntax in expected_args:
        matching = [row for row in arg_rows if row["name"] == name]
        if len(matching) != 1: continue
        row = matching[0]
        if row["types"] != [kind]: errors.append("argument type mismatch in declaration: " + name)
        variadic = syntax in ("reqvar", "optvar")
        declaration_name = row["declaration"].split(kind, 1)[0].strip().strip("<>")
        if declaration_name.endswith("...") != variadic: errors.append("argument variadic marker mismatch: " + name)
        optional = syntax in ("opt", "optvar")
        full_row = normalize(row["declaration"] + " " + row["description"])
        if token(full_row, "optional") != optional: errors.append("argument optionality mismatch: " + name)
    for arg_name, _kind, _syntax in expected_args:
        choices = CHOICES.get(path + "/" + arg_name)
        if choices:
            if any(not token(stdout, choice) for choice in choices): errors.append("argument choice set missing or merged: " + arg_name)
    global_section = h.get("GLOBAL FLAGS", "")
    global_rows = declaration_flags(global_section)
    global_names = [row["name"] for row in global_rows]
    if len(global_names) != len(set(global_names)) or set(global_names) != {row[0] for row in GLOBAL_FLAGS}: errors.append("global flag inventory mismatch")
    for name, kind, alias in GLOBAL_FLAGS:
        row = next((item for item in global_rows if item["name"] == name), None)
        if row is None: continue
        if kind == B and row["types"]: errors.append("global boolean has a type: " + name)
        if row["alias"] != (["-" + alias] if alias else []): errors.append("global alias mismatch: " + name)
        if name in GLOBAL_CHOICES and any(not token(row["declaration"] + " " + row["description"], choice) for choice in GLOBAL_CHOICES[name]): errors.append("global choice missing or merged: " + name)
    groups = subcommand_groups(h.get("SUBCOMMANDS", ""))
    normalized_groups = [frozenset(group) for group in groups]
    expected_groups = {frozenset(group) for group in CHILD_GROUPS.get(path, [])}
    if len(normalized_groups) != len(set(normalized_groups)) or set(normalized_groups) != expected_groups: errors.append("direct child declarations or alias relationship mismatch")
    if path == "mini" and not re.search(r"default\s*:\s*200\b", next((normalize(row["declaration"] + " " + row["description"]) for row in flag_rows if row["name"] == "replay-limit"), ""), re.IGNORECASE): errors.append("replay-limit default annotation missing from its row")
    if path == "session/list" and not re.search(r"default\s*:\s*100\b", next((normalize(row["declaration"] + " " + row["description"]) for row in flag_rows if row["name"] == "max-count"), ""), re.IGNORECASE): errors.append("max-count default annotation missing from its row")
    return errors


def make_help(path):
    description = "Synthetic public help description."
    if path == "debug/paths": description += " Available paths include db home data config cache state tmp bin log repos."
    lines = ["DESCRIPTION", description, "USAGE", usage_for(path)]
    local = [row for row in COMMANDS[path].get("flags", []) if not row[3]]
    if local:
        lines += ["FLAGS"]
        for index, (name, kind, alias, _hidden) in enumerate(local):
            rendered = (("-" + alias + ", --" + name) if alias and index % 2 else ("--" + name + ((", -" + alias) if alias else "")))
            if kind != B: rendered += " " + kind
            details = "A visible option description."
            if path == "api" and name == "header": details = "Request header string; combine with --data using -H."
            if path == "api" and name == "data": details = "Request body; combine with --header."
            choices = CHOICES.get(path + "/" + name)
            if choices: details += " Allowed values: " + " ".join(reversed(choices))
            if path == "mini" and name == "replay-limit": details += " Default: 200."
            if path == "session/list" and name == "max-count": details += " Default: 100."
            lines.append(rendered + "    " + details)
    if COMMANDS[path].get("args"):
        lines += ["ARGUMENTS"]
        for name, kind, syntax in COMMANDS[path]["args"]:
            variadic = "..." if syntax in ("reqvar", "optvar") else ""
            description = "Argument description."
            if syntax in ("opt", "optvar"): description += " (optional)"
            lines.append(name + variadic + " " + kind + "    " + description)
    if path in CHILDREN:
        lines.append("SUBCOMMANDS")
        lines.extend(", ".join(group) + "    Subcommand description." for group in CHILD_GROUPS[path])
    lines += ["GLOBAL FLAGS"]
    for index, (name, kind, alias) in enumerate(GLOBAL_FLAGS):
        row = (("-" + alias + ", --" + name) if alias and index % 2 else ("--" + name + ((", -" + alias) if alias else "")))
        if kind not in (None, B): row += " " + kind
        description = "Global option description."
        if name in GLOBAL_CHOICES: description += " Values: " + " / ".join(GLOBAL_CHOICES[name])
        lines.append(row + "    " + description)
    return "\n".join(lines) + "\n"


def diagnostic_statements(error_section):
    starts = ("missing required argument", "invalid value for", "unexpected positional argument", "missing value for")
    statements = []
    current = ""
    for line in error_section.splitlines():
        text = line.strip()
        if not text:
            if current: statements.append(normalize(current)); current = ""
            continue
        lower = text.lower()
        if lower.startswith(starts):
            if current: statements.append(normalize(current))
            current = text
        elif current:
            current += " " + text
    if current: statements.append(normalize(current))
    return statements


def validate_invalid(case_id, argv, path, subject, value, reasons, stdout, stderr, exit_code):
    errors = []
    if exit_code != 1: errors.append("invalid invocation exit code must be one")
    errors.extend("conditional help: " + issue for issue in validate_help(path, stdout))
    eh = headings(stderr)
    err = eh.get("ERRORS", "")
    if not err.strip(): errors.append("stderr ERROR(S) heading missing or empty")
    local_flags = {row[0] for row in COMMANDS[path].get("flags", [])}
    if case_id in {"mcp-add-missing-name", "mcp-auth-missing-name", "mcp-logout-missing-name", "plugin-add-missing-package", "plugin-remove-missing-package", "service-set-missing-key", "service-set-missing-value", "service-unset-missing-key"}:
        error_class = "Missing required argument"
    elif case_id == "api-request-overflow":
        error_class = "Unexpected positional argument"
    elif case_id == "serve-empty-cors":
        error_class = "Missing value for flag"
    elif case_id == "api-missing-request":
        error_class = "Invalid value for argument"
    elif case_id == "debug-paths-invalid-name":
        error_class = "Invalid value for argument"
    else:
        error_class = "Invalid value for flag"
    if case_id == "api-request-overflow": displayed_subject = "m0r1-extra"
    elif subject in local_flags: displayed_subject = "--" + subject
    elif case_id == "api-missing-request": displayed_subject = "<operation | method path>"
    elif case_id == "debug-paths-invalid-name": displayed_subject = "name"
    else: displayed_subject = subject
    candidates = [statement for statement in diagnostic_statements(err) if statement.lower().startswith(error_class.lower()) and token(statement, displayed_subject)]
    if not candidates: errors.append("no single diagnostic statement has the required class and subject")
    else:
        statement = candidates[0]
        if value is not None and value and not token(statement, value): errors.append("diagnostic value/count missing from related statement")
        if case_id not in ("auth-list-invalid-format", "serve-empty-cors", "root-invalid-auto"):
            for reason in reasons:
                present = reason.lower() in statement.lower() if " " in reason else token(statement.lower(), reason.lower())
                if not present: errors.append("diagnostic constraint missing from related statement: " + reason)
        if case_id == "api-request-overflow" and '"m0r1-extra"' not in statement: errors.append("unexpected positional value must be quoted exactly")
        if case_id in ("auth-list-invalid-format", "root-invalid-auto") and '"' + value + '"' not in statement: errors.append("diagnostic input value must be quoted exactly")
        if case_id == "serve-empty-cors":
            if not cors_nonempty_schema(statement): errors.append("cors diagnostic lacks the positive nonempty schema constraint")
            if not re.search(r"Missing value for flag\s+--cors", statement, re.IGNORECASE): errors.append("cors diagnostic class/flag mismatch")
        if case_id == "stats-inline-negative-days" and "unknown flag" in statement.lower(): errors.append("inline schema failure was misreported as a lexer failure")
        if case_id == "auth-list-invalid-format":
            choices = CHOICES["auth/list/format"]
            if expected_alternatives(statement, choices) != set(choices): errors.append("format expected alternatives missing or not distinct in Expected clause")
        if case_id == "root-invalid-auto":
            if expected_alternatives(statement, BOOLEAN_EXPECTED) != set(BOOLEAN_EXPECTED): errors.append("boolean expected alternatives missing or not distinct in Expected clause")
        if case_id == "debug-paths-invalid-name":
            choices = CHOICES["debug/paths/name"]
            if any(not token(statement, choice) for choice in choices): errors.append("diagnostic choices missing or merged")
    return errors


def make_invalid(case_id, argv, path, subject, value, reasons):
    out = make_help(path)
    local_flags = {row[0] for row in COMMANDS[path].get("flags", [])}
    if case_id in {"mcp-add-missing-name", "mcp-auth-missing-name", "mcp-logout-missing-name", "plugin-add-missing-package", "plugin-remove-missing-package", "service-set-missing-key", "service-set-missing-value", "service-unset-missing-key"}:
        statement = "Missing required argument: " + subject
    elif case_id == "api-request-overflow":
        statement = 'Unexpected positional argument: "m0r1-extra"'
    elif case_id == "serve-empty-cors":
        statement = "Missing value for flag --cors. Expected: Schema validation failed: Expected a value with a length of at least 1."
    elif case_id == "api-missing-request":
        statement = 'Invalid value for argument <operation | method path>: "0 values". Expected: at least 1 value.'
    elif case_id == "auth-list-invalid-format":
        statement = 'Invalid value for flag --format: "m0r1-invalid". Expected: "default" | "json".'
    elif case_id == "root-invalid-auto":
        statement = 'Invalid value for flag --auto: "m0r1-invalid". Expected: "true" | "yes" | "on" | "1" | "y" | "false" | "no" | "off" | "0" | "n".'
    elif case_id == "root-invalid-auto":
        statement = 'Invalid value for flag --auto: "m0r1-invalid". Expected: "true" | "yes" | "on" | "1" | "y" | "false" | "no" | "off" | "0" | "n".'
    else:
        displayed_subject = "--" + subject if subject in local_flags else "<name>" if case_id == "debug-paths-invalid-name" else subject
        statement = "Invalid value for flag " + displayed_subject if subject in local_flags else "Invalid value for argument " + displayed_subject
        if value is not None: statement += ': "' + value + '".'
        statement += " Expected: " + " ".join(reasons) + "."
    heading = "ERROR" if case_id in ("mcp-add-missing-name", "api-header-overflow", "api-request-overflow", "serve-empty-cors") else "ERRORS"
    wrapped = statement.replace(" Expected:", ".\n  Expected:").replace(" Choices:", ".\n  Choices:")
    return out, heading + "\n  " + wrapped + "\n"


def expected_help_argv(path):
    return command_words(path) + ["--help"] if path else ["--help"]


def report_from_env(name):
    path = os.environ.get(name)
    if not path: raise AssertionError("required report input missing: " + name)
    source = Path(path)
    raw = source.read_bytes().decode("utf-8")
    parsed = json.loads(raw)
    if raw != json.dumps(parsed, ensure_ascii=False, indent=2) + "\n": raise AssertionError("report is not canonical UTF-8 JSON")
    return source, parsed


def validate_accepted_history(doc):
    errors = []
    root_keys = ("schema_version", "task", "mode", "status", "failure_code", "identity", "isolation", "cases", "cleanup", "limitations")
    if not canonical_keys(doc, root_keys, "accepted report"): return ["accepted report root schema/order mismatch"]
    if (doc["schema_version"], doc["task"], doc["mode"], doc["status"], doc["failure_code"]) != (1, "M0L", "run", "complete", None): errors.append("accepted report is not the immutable complete original run")
    if doc["limitations"] != M0L_LIMITATIONS: errors.append("accepted M0L limitations mismatch")
    cases = doc["cases"]
    if not isinstance(cases, list): return errors + ["accepted report cases malformed"]
    actual = [(case.get("id"), case.get("argv")) for case in cases if isinstance(case, dict)]
    if actual != M0L_CASES: errors.append("accepted report does not contain the complete ordered 28-case inventory")
    for case in cases:
        fields = ("id", "argv", "qualification", "stdout_base64", "stderr_base64", "exit_code", "signal", "timed_out", "output_limited", "elapsed_ms")
        if not canonical_keys(case, fields, "accepted case"): errors.append("accepted case schema/order mismatch"); continue
        if case["qualification"] != "unproven": errors.append("accepted raw capture qualification changed")
        try:
            if len(base64.b64decode(case["stdout_base64"], validate=True)) > 1048576 or len(base64.b64decode(case["stderr_base64"], validate=True)) > 1048576: errors.append("accepted case output limit exceeded")
        except Exception: errors.append("accepted case stream encoding invalid")
    return errors


def canonical_keys(value, keys, label):
    return isinstance(value, dict) and list(value) == list(keys)


def absolute_path(value):
    return isinstance(value, str) and value.startswith("/")


def hex_digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def path_within(path, root):
    if not absolute_path(path) or not absolute_path(root): return False
    normalized_path = posixpath.normpath(path)
    normalized_root = posixpath.normpath(root)
    return normalized_path == normalized_root or normalized_path.startswith(normalized_root.rstrip("/") + "/")


def valid_null_version_dependency(dep, baseline_root):
    package_root = VERSIONLESS_WORKSPACE_ROOTS.get(dep.get("package"))
    if package_root is None: return False
    normalized_root = posixpath.normpath(baseline_root)
    mapped_root = posixpath.normpath(normalized_root + "/" + package_root)
    resolved = dep.get("resolved")
    realpath = dep.get("realpath")
    if not path_within(resolved, normalized_root) or not path_within(realpath, mapped_root): return False
    return path_within(resolved, mapped_root) or path_within(resolved, posixpath.normpath(normalized_root + "/node_modules"))


def validate_identity(identity):
    errors = []
    keys = ("baseline_commit", "baseline_root", "tree", "source_manifest", "lockfile_sha256", "bun", "resolved_dependencies", "build_profile", "verified")
    if not canonical_keys(identity, keys, "identity"): return ["identity keys/order mismatch"]
    if identity["baseline_commit"] != "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a": errors.append("baseline commit mismatch")
    if not absolute_path(identity["baseline_root"]): errors.append("baseline root is not absolute")
    if not isinstance(identity["tree"], str) or re.fullmatch(r"[0-9a-f]{40}", identity["tree"]) is None: errors.append("invalid tree identity")
    manifest = identity["source_manifest"]
    if not canonical_keys(manifest, ("count", "sha256"), "source manifest") or manifest.get("count") != 7908 or not hex_digest(manifest.get("sha256")): errors.append("source manifest mismatch")
    if not hex_digest(identity["lockfile_sha256"]): errors.append("invalid lockfile digest")
    bun = identity["bun"]
    if not canonical_keys(bun, ("path", "sha256", "version"), "bun") or not absolute_path(bun.get("path")) or not hex_digest(bun.get("sha256")) or not isinstance(bun.get("version"), str) or not bun["version"]: errors.append("invalid Bun identity")
    deps = identity["resolved_dependencies"]
    dep_keys = ("specifier", "from", "resolved", "realpath", "package", "version", "sha256")
    if not isinstance(deps, list): errors.append("dependencies must be a list")
    else:
        if len(deps) != 114: errors.append("resolved dependency inventory count mismatch")
        ordering = []
        for dep in deps:
            if not canonical_keys(dep, dep_keys, "dependency"):
                errors.append("dependency keys/order mismatch"); continue
            if not all(isinstance(dep[k], str) and dep[k] for k in ("specifier", "package")): errors.append("dependency names malformed")
            if not all(absolute_path(dep[k]) for k in ("from", "resolved", "realpath")): errors.append("dependency path not absolute")
            if isinstance(dep["from"], str) and isinstance(dep["specifier"], str): ordering.append((dep["from"], dep["specifier"]))
            if dep["version"] is not None and (not isinstance(dep["version"], str) or not dep["version"]): errors.append("dependency version malformed")
            if dep["version"] is None:
                if not isinstance(identity["baseline_root"], str) or not valid_null_version_dependency(dep, identity["baseline_root"]): errors.append("versionless dependency is not a contained mapped workspace package")
            if not hex_digest(dep["sha256"]): errors.append("dependency digest malformed")
        if len(ordering) != len(deps) or ordering != sorted(set(ordering)): errors.append("dependencies not sorted and unique")
        specifiers = {dep.get("specifier") for dep in deps if isinstance(dep, dict)}
        if not {"@opentui/solid/preload", "@tsconfig/bun/tsconfig.json"}.issubset(specifiers): errors.append("official preload/tsconfig dependency identities missing")
    profile = identity["build_profile"]
    profile_keys = ("cli_name", "version", "channel", "artifact", "conditions", "preload", "define", "bun_config", "tsconfig", "node_modules")
    if not canonical_keys(profile, profile_keys, "build profile"): return errors + ["build profile keys/order mismatch"]
    for key, value in (("cli_name", "opencode"), ("version", "local"), ("channel", "local"), ("artifact", "cli"), ("conditions", "bun-default"), ("preload", ["@opentui/solid/preload"]), ("define", False)):
        if profile[key] != value: errors.append("build profile value mismatch: " + key)
    root = identity["baseline_root"] if isinstance(identity["baseline_root"], str) else ""
    for key, filename in (("bun_config", "bunfig.toml"), ("tsconfig", "tsconfig.json")):
        item = profile[key]
        source = root + "/packages/cli/" + filename
        if not canonical_keys(item, ("source", "effective", "sha256"), key) or item.get("source") != source or item.get("effective") != "/sandbox/cwd/" + filename or not hex_digest(item.get("sha256")): errors.append("invalid build config mount: " + key)
    item = profile["node_modules"]
    if not canonical_keys(item, ("source", "effective", "readonly"), "node_modules") or item.get("source") != root + "/packages/cli/node_modules" or item.get("effective") != "/sandbox/cwd/node_modules" or item.get("readonly") is not True: errors.append("invalid node_modules mount")
    if identity["verified"] is not True: errors.append("identity is not verified")
    return errors


def validate_isolation(isolation, mode):
    errors = []
    keys = ("backend", "tools", "controls", "environment_names", "mounts", "limits", "home_preserved", "uid_preserved")
    if not canonical_keys(isolation, keys, "isolation"): return ["isolation keys/order mismatch"]
    if isolation["backend"] != "unshare+bwrap": errors.append("isolation backend mismatch")
    tools = isolation["tools"]
    if not isinstance(tools, list) or [item.get("name") for item in tools if isinstance(item, dict)] != ["unshare", "bwrap"]: errors.append("isolation tool inventory/order mismatch")
    else:
        for item in tools:
            versions = {"unshare": "2.41.5", "bwrap": "0.12.0"}
            expected_version = versions.get(item.get("name")) if isinstance(item, dict) else None
            if not canonical_keys(item, ("name", "path", "sha256", "version"), "tool") or not absolute_path(item.get("path")) or not hex_digest(item.get("sha256")) or item.get("version") != expected_version: errors.append("tool identity malformed")
    control_names = ("uid_preserved", "home_preserved", "private_cwd", "private_write", "host_canary_hidden", "readonly_input", "ipv4_denied", "ipv6_denied", "pathname_unix_denied", "abstract_unix_denied", "child_environment_allowlisted", "descendant_cleanup")
    controls = isolation["controls"]
    if not isinstance(controls, list) or [x.get("name") for x in controls if isinstance(x, dict)] != list(control_names): errors.append("isolation controls inventory/order mismatch")
    else:
        for item in controls:
            if not canonical_keys(item, ("name", "status", "evidence"), "control") or item.get("status") != "pass" or not isinstance(item.get("evidence"), list) or any(not isinstance(x, str) for x in item["evidence"]): errors.append("control is not a passing measured record")
    env_names = ["HOME", "LANG", "LC_ALL", "NO_COLOR", "OPENCODE_CONFIG_DIR", "OPENCODE_TEST_HOME", "PATH", "PWD", "TEMP", "TERM", "TMP", "TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME"]
    if isolation["environment_names"] != env_names: errors.append("environment name allowlist mismatch")
    mounts = isolation["mounts"]
    if not canonical_keys(mounts, ("readonly", "writable"), "mounts"): errors.append("mounts keys/order mismatch")
    else:
        for key in ("readonly", "writable"):
            items = mounts[key]
            if not isinstance(items, list) or any(not absolute_path(x) for x in items): errors.append("mount list malformed: " + key)
            elif items != sorted(set(items)): errors.append("mount list not sorted and unique: " + key)
        if mode == "run" and not all(path in mounts["readonly"] for path in ("/sandbox/cwd/bunfig.toml", "/sandbox/cwd/tsconfig.json", "/sandbox/cwd/node_modules")): errors.append("official CLI configuration mounts missing")
        if mode == "preflight" and any(path in mounts["readonly"] for path in ("/sandbox/cwd/bunfig.toml", "/sandbox/cwd/tsconfig.json", "/sandbox/cwd/node_modules")): errors.append("application-only mounts present during preflight")
    limits = isolation["limits"]
    if not canonical_keys(limits, ("process_timeout_ms", "stdout_bytes", "stderr_bytes"), "limits") or limits != {"process_timeout_ms": 15000, "stdout_bytes": 1048576, "stderr_bytes": 1048576}: errors.append("isolation limits mismatch")
    if isolation["home_preserved"] is not True or isolation["uid_preserved"] is not True: errors.append("HOME/UID preservation not established")
    return errors


def validate_cleanup(cleanup, complete_expected, resources_acquired=False):
    errors = []
    if not canonical_keys(cleanup, ("processes", "owned_paths", "complete"), "cleanup"): return ["cleanup keys/order mismatch"]
    if not isinstance(cleanup["processes"], list) or not isinstance(cleanup["owned_paths"], list): return ["cleanup collections malformed"]
    pids = []
    for item in cleanup["processes"]:
        if not canonical_keys(item, ("pid", "start_identity", "stopped"), "process") or not isinstance(item.get("pid"), int) or isinstance(item.get("pid"), bool) or item["pid"] <= 0 or not isinstance(item.get("start_identity"), str) or not item["start_identity"] or not isinstance(item.get("stopped"), bool): errors.append("process cleanup record malformed")
        elif complete_expected and item["stopped"] is not True: errors.append("process not stopped in complete cleanup")
        else: pids.append(item["pid"])
    paths = []
    for item in cleanup["owned_paths"]:
        if not canonical_keys(item, ("path", "removed"), "owned path") or not absolute_path(item.get("path")) or not isinstance(item.get("removed"), bool): errors.append("owned path cleanup record malformed")
        elif complete_expected and item["removed"] is not True: errors.append("owned path not removed in complete cleanup")
        else: paths.append(item["path"])
    if pids != sorted(set(pids)) or paths != sorted(set(paths)): errors.append("cleanup records not sorted and unique")
    if not isinstance(cleanup["complete"], bool): errors.append("cleanup completion marker malformed")
    elif complete_expected and cleanup["complete"] is not True: errors.append("cleanup incomplete")
    if resources_acquired and not cleanup["owned_paths"]: errors.append("completed run omits acquired projection/case backing paths")
    if resources_acquired and not cleanup["processes"]: errors.append("completed run omits observed CLI process identities")
    return errors


def validate_transport(doc, mode, task=TASK, limitations=LIMITATIONS):
    errors = []
    root_keys = ("schema_version", "task", "mode", "status", "failure_code", "identity", "isolation", "cases", "cleanup", "limitations")
    if not canonical_keys(doc, root_keys, "report"): return ["top-level keys or order mismatch"]
    if doc["schema_version"] != 1 or doc["task"] != task or doc["mode"] != mode: errors.append("report identity mismatch")
    if doc["status"] not in ("complete", "blocked", "incomplete"): errors.append("invalid status")
    if doc["limitations"] != limitations: errors.append("limitations mismatch")
    if not isinstance(doc["cases"], list): errors.append("cases must be a list"); return errors
    ids = [row.get("id") for row in doc["cases"] if isinstance(row, dict)]
    if len(ids) != len(doc["cases"]): errors.append("malformed case record")
    if (mode == "preflight" or doc["status"] == "blocked") and doc["cases"]: errors.append("preflight/blocked report must contain no captures")
    expected = [(short_id(path), expected_help_argv(path)) for path in NEW_PATHS] + [(row[0], row[1]) for row in INVALID]
    actual = [(row.get("id"), row.get("argv")) for row in doc["cases"] if isinstance(row, dict)]
    if mode == "run":
        if doc["status"] == "complete" and actual != expected: errors.append("complete run inventory/order/argv mismatch")
        if doc["status"] == "incomplete" and actual != expected[:len(actual)]: errors.append("incomplete run must retain an ordered attempted prefix")
    for case in doc["cases"]:
        keys = ("id", "argv", "qualification", "stdout_base64", "stderr_base64", "exit_code", "signal", "timed_out", "output_limited", "elapsed_ms")
        if not canonical_keys(case, keys, "case"): errors.append("case keys/order mismatch"); continue
        if case["qualification"] != "unproven": errors.append("phase-one qualification must remain unproven")
        if not isinstance(case["argv"], list) or any(not isinstance(x, str) for x in case["argv"]): errors.append("case argv malformed")
        for stream in ("stdout_base64", "stderr_base64"):
            try: decoded = base64.b64decode(case[stream], validate=True)
            except Exception: errors.append("invalid base64 stream"); continue
            if len(decoded) > 1048576: errors.append("captured stream exceeds public limit")
        code, sig = case["exit_code"], case["signal"]
        if code is not None and (not isinstance(code, int) or isinstance(code, bool)): errors.append("invalid exit code")
        if sig is not None and not isinstance(sig, str): errors.append("invalid signal")
        if not isinstance(case["timed_out"], bool) or not isinstance(case["output_limited"], bool): errors.append("capture flags malformed")
        if not isinstance(case["elapsed_ms"], int) or isinstance(case["elapsed_ms"], bool) or case["elapsed_ms"] < 0: errors.append("capture elapsed bound invalid")
        if doc["status"] == "complete" and mode == "run" and (case["signal"] is not None or case["timed_out"] or case["output_limited"]): errors.append("complete CLI capture had signal, timeout, or output limit")
    cleanup = doc["cleanup"]
    resources_acquired = mode == "run" and doc["status"] == "complete"
    if isinstance(cleanup, dict): errors.extend(validate_cleanup(cleanup, doc["status"] == "complete", resources_acquired))
    else: errors.append("cleanup must be an object")
    if doc["status"] == "complete":
        if doc["failure_code"] is not None: errors.append("complete report has failure code")
        if not doc["identity"] or not doc["isolation"]: errors.append("complete report lacks identity/isolation")
        else:
            errors.extend(validate_identity(doc["identity"]))
            errors.extend(validate_isolation(doc["isolation"], mode))
        if len(doc["cases"]) != (0 if mode == "preflight" else 62): errors.append("complete report has wrong capture count")
        if not isinstance(doc["cleanup"], dict) or not doc["cleanup"].get("complete"): errors.append("complete report cleanup incomplete")
        if mode == "run" and isinstance(doc["cleanup"], dict) and isinstance(doc["identity"], dict):
            owned = [entry["path"] for entry in doc["cleanup"]["owned_paths"] if isinstance(entry, dict) and isinstance(entry.get("path"), str)]
            dependencies = doc["identity"].get("resolved_dependencies", [])
            if not isinstance(dependencies, list): dependencies = []
            external = [dep[k] for dep in dependencies if isinstance(dep, dict) for k in ("resolved", "realpath") if isinstance(dep.get(k), str)]
            if any(path == dep or path.startswith(dep.rstrip("/") + "/") or dep.startswith(path.rstrip("/") + "/") for path in owned for dep in external): errors.append("cleanup targets an external resolved dependency")
    else:
        if doc["failure_code"] not in ("configuration_missing", "configuration_invalid", "baseline_unavailable", "identity_unverified", "isolation_unavailable", "isolation_failed", "capture_failed", "capture_timeout", "capture_output_limit", "cleanup_failed", "internal_error"):
            errors.append("invalid failure code")
        if doc["failure_code"] in ("configuration_missing", "configuration_invalid", "baseline_unavailable", "identity_unverified", "isolation_unavailable", "isolation_failed") and doc["cases"]: errors.append("pre-capture failure must not contain application captures")
        if doc["failure_code"] in ("configuration_missing", "configuration_invalid", "baseline_unavailable", "identity_unverified", "isolation_unavailable", "isolation_failed") and doc["status"] != "blocked": errors.append("pre-capture failure status must be blocked")
        if doc["failure_code"] in ("capture_failed", "capture_timeout", "capture_output_limit", "cleanup_failed") and doc["status"] != "incomplete": errors.append("capture/cleanup failure status must be incomplete")
        if doc["failure_code"] == "internal_error" and ((doc["cases"] and doc["status"] != "incomplete") or (not doc["cases"] and doc["status"] not in ("blocked", "incomplete"))): errors.append("internal_error status contradicts execution phase")
        if doc["failure_code"] == "cleanup_failed" and isinstance(cleanup, dict) and cleanup.get("complete") is not False: errors.append("cleanup_failed contradicts cleanup result")
        if isinstance(cleanup, dict) and cleanup.get("complete") is False and doc["failure_code"] != "cleanup_failed": errors.append("cleanup failure must override earlier failure code")
        if doc["failure_code"] in ("configuration_missing", "configuration_invalid", "baseline_unavailable") and (doc["identity"] is not None or doc["isolation"] is not None): errors.append("configuration/baseline failure cannot claim identity or isolation evidence")
        if doc["failure_code"] == "capture_timeout" and not any(isinstance(case, dict) and case.get("timed_out") for case in doc["cases"]): errors.append("capture_timeout has no timed-out attempted case")
        if doc["failure_code"] == "capture_output_limit" and not any(isinstance(case, dict) and case.get("output_limited") for case in doc["cases"]): errors.append("capture_output_limit has no limited attempted case")
        if doc["failure_code"] == "capture_failed" and not doc["cases"]: errors.append("capture_failed has no attempted capture record")
    return errors


class M0R1StaticContract(unittest.TestCase):
    def test_inventory_accounting(self):
        self.assertEqual(len(COMMANDS), 45)
        self.assertEqual(len(NEW_PATHS), 39)
        local_flags = [flag for command in COMMANDS.values() for flag in command.get("flags", [])]
        local_args = [arg for command in COMMANDS.values() for arg in command.get("args", [])]
        self.assertEqual(len(local_flags), 93)
        self.assertEqual(len(local_args), 28)
        self.assertEqual(len(local_flags) + len(local_args), 121)
        self.assertEqual(sum(row[1] == B for row in local_flags), 44)
        self.assertEqual(sum(row[1] == S for row in local_flags), 36)
        self.assertEqual(sum(row[1] == I for row in local_flags), 6)
        self.assertEqual(sum(row[1] == C for row in local_flags), 4)
        self.assertEqual(sum(row[1] == K for row in local_flags), 3)
        self.assertEqual(sum(row[2] is not None for row in local_flags), 16)
        self.assertEqual(sum(row[3] for row in local_flags), 5)
        self.assertEqual(sum(row[1] == S for row in local_args), 27)
        self.assertEqual(sum(row[1] == C for row in local_args), 1)

    def test_realistic_help_fixtures_and_mutations(self):
        paths = list(COMMANDS)
        docs = {path: make_help(path) for path in paths}
        docs["update"] = make_help("upgrade")
        self.assertEqual(len(docs), 46)
        for path, doc in docs.items():
            contract_path = "upgrade" if path == "update" else path
            with self.subTest(path=path): self.assertEqual(validate_help(contract_path, doc), [])
        mutations = [
            ("usage", "api", lambda d: d.replace(usage_for("api"), usage_for("api") + " <wrong>", 1)),
            ("section", "api", lambda d: d.replace("GLOBAL FLAGS\n", "", 1)),
            ("description reference is not declaration", "api", lambda d: re.sub(r"(?m)^-H, --header string\s+.*\n", "", d, count=1)),
            ("description reference cannot declare option", "api", lambda d: re.sub(r"(?m)^--data, -d string\s+.*\n", "", d, count=1)),
            ("extra inherited flag", "api", lambda d: d.replace("FLAGS\n", "FLAGS\n--keep-config boolean\n", 1)),
            ("type", "api", lambda d: d.replace("--server string", "--server integer", 1)),
            ("alias", "api", lambda d: d.replace("-H, --header string", "-h, --header string", 1)),
            ("row association swap", "api", lambda d: d.replace("-H, --header string", "-d, --header string", 1).replace("--data, -d string", "-H, --data string", 1)),
            ("type swap", "api", lambda d: d.replace("-H, --header string", "-H, --header integer", 1)),
            ("type in description only", "api", lambda d: d.replace("-H, --header string    Request header", "-H, --header    Request header string", 1)),
            ("alias in description only", "api", lambda d: d.replace("-H, --header string", "--header string", 1)),
            ("hidden declaration", "", lambda d: d.replace("FLAGS\n", "FLAGS\n--yolo boolean\n", 1)),
            ("hidden prose", "mini", lambda d: d.replace("Synthetic public help description.", "Synthetic public help description mentions --demo.")),
            ("argument optionality", "", lambda d: d.replace("directory string    Argument description. (optional)", "directory string    Argument description.", 1)),
            ("conditional heading", "mcp/add", lambda d: d.replace("ARGUMENTS\n", "", 1)),
            ("extra argument row", "plugin/add", lambda d: d.replace("ARGUMENTS\n", "ARGUMENTS\nextra string    Unlisted argument.\n", 1)),
            ("variadic suffix", "mcp/add", lambda d: d.replace("command... string", "command string", 1)),
            ("unexpected conditional heading", "debug", lambda d: d.replace("GLOBAL FLAGS\n", "ARGUMENTS\nunexpected string\nGLOBAL FLAGS\n", 1)),
            ("choice boundary", "upgrade", lambda d: d.replace("brew vp yarn bun pnpm npm curl", "brew vp yarn bun npmpnpm curl", 1)),
            ("debug descriptive choice", "debug/paths", lambda d: d.replace(" repos.", " homegrown.")),
            ("child set", "debug", lambda d: d.replace("SUBCOMMANDS\n", "SUBCOMMANDS\nnot-a-child\n", 1)),
            ("alias split across child rows", "", lambda d: d.replace("upgrade, update    Subcommand description.", "upgrade    First row.\nupdate    Second row.", 1)),
            ("missing annotation", "mini", lambda d: d.replace("Default: 200.", "No default annotation.", 1)),
            ("annotation on wrong row", "mini", lambda d: d.replace("--replay-limit integer    A visible option description. Default: 200.", "--replay-limit integer    A visible option description.").replace("--agent string    A visible option description.", "--agent string    A visible option description. Default: 200.")),
            ("global alias", "api", lambda d: d.replace("--completions    Global option description.", "--completions, -c    Global option description.", 1)),
        ]
        for label, path, mutate in mutations:
            with self.subTest(mutation=label):
                changed = mutate(docs[path])
                self.assertTrue(validate_help(path, changed), "mutation escaped its validator")
        whitespace = docs["api"].replace("operation | method path", "operation  |\n method    path")
        self.assertEqual(validate_help("api", whitespace), [])
        double_heading = docs["api"].replace("GLOBAL FLAGS", "GLOBAL  FLAGS")
        self.assertEqual(validate_help("api", double_heading), [])
        shuffled = docs["api"].replace("--data, -d string    Request body; combine with --header.\n-H, --header string    Request header string; combine with --data using -H.", "-H, --header string    Request header string; combine with --data using -H.\n--data, -d string    Request body; combine with --header.")
        self.assertEqual(validate_help("api", shuffled), [])
        wrapped = docs["api"].replace("Request header string; combine with --data using -H.", "Request header string; combine\n      with --data using -H.")
        self.assertEqual(validate_help("api", wrapped), [])
        boolean_description = docs["uninstall"].replace("--dry-run    A visible option description.", "--dry-run    string and integer describe this boolean option.")
        self.assertEqual(validate_help("uninstall", boolean_description), [])
        debug_wrapped = docs["debug/paths"].replace("db home data config cache state tmp bin log repos.", "db home data config\n      cache state tmp bin log repos.")
        self.assertEqual(validate_help("debug/paths", debug_wrapped), [])
        self.assertEqual(normalize(docs["upgrade"]), normalize(docs["update"]))
        self.assertTrue(validate_help("upgrade", docs["update"].replace("opencode upgrade", "opencode update", 1)))

    def test_all_invalid_fixture_rows_and_mutations(self):
        for case in INVALID:
            case_id, argv, path, subject, value, reasons = case
            stdout, stderr = make_invalid(*case)
            with self.subTest(case=case_id):
                self.assertEqual(validate_invalid(case_id, argv, path, subject, value, reasons, stdout, stderr, 1), [])
        first = INVALID[13]
        stdout, stderr = make_invalid(*first)
        self.assertTrue(validate_invalid(*first, stdout.replace("USAGE", "", 1), stderr, 1))
        self.assertTrue(validate_invalid(*first, stdout, stderr.replace("-1", "-2"), 1))
        overflow = INVALID[18]
        stdout, stderr = make_invalid(*overflow)
        self.assertTrue(validate_invalid(*overflow, stdout, stderr.replace("100", "99"), 1))
        for expected in INVALID:
            case_id, argv, path, subject, value, reasons = expected
            stdout, stderr = make_invalid(*expected)
            displayed = "m0r1-extra" if case_id == "api-request-overflow" else "--" + subject if subject in {row[0] for row in COMMANDS[path].get("flags", [])} else subject
            with self.subTest(diagnostic_mutation=case_id):
                self.assertTrue(validate_invalid(*expected, stdout, stderr.replace(displayed, "", 1), 1))
                if value:
                    self.assertTrue(validate_invalid(*expected, stdout, stderr.replace(value, "", 1), 1))
                if case_id == "serve-empty-cors":
                    changed = stderr.replace("length of at least 1", "length of at least 0", 1)
                elif case_id == "auth-list-invalid-format":
                    changed = stderr.replace('"json"', '"yaml"', 1)
                elif case_id == "root-invalid-auto":
                    changed = stderr.replace('"n"', '"maybe"', 1)
                else:
                    changed = stderr.replace(reasons[-1], "", 1)
                self.assertTrue(validate_invalid(*expected, stdout, changed, 1))
        cors = INVALID[14]
        stdout, stderr = make_invalid(*cors)
        self.assertNotIn("nonempty", stderr.lower())
        self.assertNotIn("string", stderr.lower())
        self.assertTrue(validate_invalid(*cors, stdout, stderr.replace("\n  Expected:", "\n\nExpected:"), 1))
        schema_text = "Expected: Schema validation failed: Expected a value with a length of at least 1"
        for wording in ("nonempty string", "non-empty string", "non empty string", "non-\n    empty string"):
            with self.subTest(cors_wording=wording):
                self.assertEqual(validate_invalid(*cors, stdout, stderr.replace(schema_text, "Expected: " + wording), 1), [])
        self.assertTrue(validate_invalid(*cors, stdout, stderr.replace("length of at least 1", "length of at least 0"), 1))
        self.assertTrue(validate_invalid(*cors, stdout, stderr.replace("Schema validation failed: Expected a value with a length of at least 1", "string"), 1))
        self.assertTrue(validate_invalid(*cors, stdout, stderr.replace("--cors", "--port", 1), 1))
        self.assertTrue(validate_invalid(*cors, stdout, stderr.replace("\n  Expected:", "\n\nExpected:"), 1))
        auth = INVALID[9]
        stdout, stderr = make_invalid(*auth)
        self.assertNotIn("choice", stderr.lower())
        self.assertEqual(validate_invalid(*auth, stdout, stderr, 1), [])
        self.assertTrue(validate_invalid(*auth, stdout, stderr.replace('"m0r1-invalid"', '"m0r1-other"', 1), 1))
        self.assertTrue(validate_invalid(*auth, stdout, stderr.replace("--format", "--model", 1), 1))
        self.assertTrue(validate_invalid(*auth, stdout, stderr.replace('"json"', '"yaml"', 1), 1))
        self.assertTrue(validate_invalid(*auth, stdout, stderr.replace("\n  Expected:", "\n\nExpected:"), 1))
        auto = INVALID[21]
        stdout, stderr = make_invalid(*auto)
        self.assertNotIn("boolean", stderr.lower())
        self.assertEqual(validate_invalid(*auto, stdout, stderr, 1), [])
        self.assertTrue(validate_invalid(*auto, stdout, stderr.replace('"m0r1-invalid"', '"m0r1-other"', 1), 1))
        self.assertTrue(validate_invalid(*auto, stdout, stderr.replace("--auto", "--yolo", 1), 1))
        self.assertTrue(validate_invalid(*auto, stdout, stderr.replace('"n"', '"maybe"', 1), 1))
        self.assertTrue(validate_invalid(*auto, stdout, stderr.replace("\n  Expected:", "\n\nExpected:"), 1))
        port = INVALID[12]
        stdout, stderr = make_invalid(*port)
        self.assertTrue(validate_invalid(*port, stdout, stderr.replace("--port", "--portal", 1), 1))
        self.assertTrue(validate_invalid(*port, stdout, stderr.replace("--port", "--port-extra", 1), 1))
        overflow = INVALID[18]
        stdout, stderr = make_invalid(*overflow)
        self.assertEqual(validate_invalid(*overflow, stdout, stderr, 1), [])
        self.assertTrue(validate_invalid(*overflow, stdout, stderr.replace("101 occurrences", "1101 occurrences", 1), 1))
        self.assertTrue(validate_invalid(*overflow, stdout, stderr.replace("ERROR", "ISSUE", 1), 1))

    def test_command_id_and_tree_fixtures(self):
        self.assertEqual(short_id(""), "help-root")
        self.assertEqual(short_id("session/list"), "help-session-list")
        self.assertEqual(expected_help_argv("debug/agents"), ["debug", "agents", "--help"])
        for parent, children in CHILDREN.items():
            self.assertEqual(len(children), len(set(children)))
            self.assertTrue(all(child for child in children))

    def test_null_version_workspace_path_fixtures(self):
        baseline = "/verified/baseline"
        direct = {"package": "@opencode/script", "resolved": baseline + "/packages/script/index.ts", "realpath": baseline + "/packages/script/index.ts"}
        alias = {"package": "@opencode/script", "resolved": baseline + "/node_modules/@opencode/script/index.ts", "realpath": baseline + "/packages/script/index.ts"}
        self.assertTrue(valid_null_version_dependency(direct, baseline))
        self.assertTrue(valid_null_version_dependency(alias, baseline))
        external = {"package": "external-package", "resolved": baseline + "/node_modules/external-package/index.js", "realpath": baseline + "/node_modules/external-package/index.js"}
        escaped = {"package": "@opencode/script", "resolved": baseline + "/../outside/index.ts", "realpath": baseline + "/packages/script/index.ts"}
        escaped_realpath = {"package": "@opencode/script", "resolved": baseline + "/packages/script/index.ts", "realpath": baseline + "/../outside/index.ts"}
        sibling = {"package": "@opencode/script", "resolved": baseline + "/packages/script-other/index.ts", "realpath": baseline + "/packages/script-other/index.ts"}
        misleading_alias = {"package": "@opencode/script", "resolved": baseline + "/node_modules-other/@opencode/script/index.ts", "realpath": baseline + "/packages/script/index.ts"}
        for invalid in (external, escaped, escaped_realpath, sibling, misleading_alias):
            with self.subTest(invalid=invalid): self.assertFalse(valid_null_version_dependency(invalid, baseline))


class M0R1ControllerNegativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        repo = os.environ.get("OPENCODE_REPO")
        bun = os.environ.get("OPENCODE_BUN")
        if not repo or not bun:
            raise AssertionError("OPENCODE_REPO and OPENCODE_BUN are required for public controller tests")
        cls.controller = Path(repo) / "rust/tools/probe-cli-coverage.ts"
        cls.bun = bun
        if not cls.controller.is_absolute() or not Path(bun).is_absolute():
            raise AssertionError("controller and Bun paths must be absolute")

    def invoke(self, args, config=None):
        with tempfile.TemporaryDirectory(prefix="m0r1-cli-test-") as scratch:
            temp = Path(scratch) / "tmp"
            temp.mkdir()
            env = {
                "PATH": os.environ.get("PATH", ""), "HOME": "/home/btnt51",
                "TMPDIR": str(temp), "TMP": str(temp), "TEMP": str(temp),
                "XDG_CACHE_HOME": str(Path(scratch) / "cache"),
                "XDG_CONFIG_HOME": str(Path(scratch) / "config"),
                "XDG_DATA_HOME": str(Path(scratch) / "data"),
                "XDG_STATE_HOME": str(Path(scratch) / "state"),
            }
            if config is not None: env["OPENCODE_M0L_BASELINE_ROOT"] = config
            return subprocess.run([self.bun, "--no-env-file", str(self.controller), *args], capture_output=True, text=True, env=env, cwd=scratch, timeout=10)

    def assert_canonical_json_stdout(self, result):
        parsed = json.loads(result.stdout)
        self.assertEqual(result.stdout, json.dumps(parsed, ensure_ascii=False, indent=2) + "\n")
        return parsed

    def test_invalid_controller_argv_usage(self):
        for argv in ([], ["--help"], ["--output", "/tmp/out"], ["--preflight", "--run"], ["--preflight", "--preflight"], ["--unknown"], ["--run", "extra"]):
            with self.subTest(argv=argv):
                result = self.invoke(argv)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertEqual(result.stderr, "usage: probe-cli-coverage.ts --preflight|--run\n")

    def test_missing_and_invalid_config_are_publicly_blocked(self):
        missing = self.invoke(["--preflight"])
        self.assertEqual(missing.returncode, 1)
        self.assertEqual(missing.stderr, "")
        doc = self.assert_canonical_json_stdout(missing)
        self.assertEqual(validate_transport(doc, "preflight"), [])
        self.assertEqual(doc["failure_code"], "configuration_missing")
        self.assertEqual(doc["status"], "blocked")
        bad = self.invoke(["--preflight"], "relative-baseline")
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(bad.stderr, "")
        doc = self.assert_canonical_json_stdout(bad)
        self.assertEqual(validate_transport(doc, "preflight"), [])
        self.assertEqual(doc["failure_code"], "configuration_invalid")


class M0R1SavedReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.new_path, cls.new = report_from_env("OPENCODE_M0R1_CLI_REPORT")
        cls.accepted_path, cls.accepted = report_from_env("OPENCODE_M0R1_CLI_ACCEPTED_REPORT")
        cls.preflight_path, cls.preflight = report_from_env("OPENCODE_M0R1_CLI_PREFLIGHT_REPORT")

    def test_preflight_qualification_report(self):
        self.assertEqual(validate_transport(self.preflight, "preflight"), [])
        self.assertEqual(self.preflight["status"], "complete")
        self.assertEqual(self.preflight["cases"], [])
        if os.environ.get("OPENCODE_M0R1_CLI_ALLOW_PREFLIGHT") != "1": self.fail("set OPENCODE_M0R1_CLI_ALLOW_PREFLIGHT=1 for positive preflight gate")

    def test_new_run_transport_and_exact_cases(self):
        self.assertEqual(validate_transport(self.new, "run"), [])
        self.assertEqual(self.new["status"], "complete")

    def test_accepted_history_digest_and_seven_help_paths(self):
        self.assertEqual(hashlib.sha256(self.accepted_path.read_bytes()).hexdigest(), ACCEPTED_SHA256)
        self.assertEqual(validate_accepted_history(self.accepted), [])
        accepted_help = {case["id"]: case for case in self.accepted["cases"] if case["id"].startswith("help-")}
        self.assertEqual(set(accepted_help), {"help-root", "help-upgrade", "help-update", "help-run", "help-stats", "help-session-list", "help-pair"})

    def test_help_documents_against_frozen_contract(self):
        self.assertEqual(hashlib.sha256(self.accepted_path.read_bytes()).hexdigest(), ACCEPTED_SHA256)
        self.assertEqual(validate_accepted_history(self.accepted), [])
        reports = {case["id"]: case for case in self.accepted["cases"] if case["id"] in {"help-root", "help-upgrade", "help-update", "help-run", "help-stats", "help-session-list", "help-pair"}}
        reports.update({case["id"]: case for case in self.new["cases"]})
        for path in list(COMMANDS):
            case = reports[short_id(path)]
            self.assertEqual(case["argv"], expected_help_argv(path))
            stdout = base64.b64decode(case["stdout_base64"], validate=True).decode("utf-8")
            stderr = base64.b64decode(case["stderr_base64"], validate=True).decode("utf-8")
            with self.subTest(path=path): self.assertEqual(validate_help(path, stdout, stderr, case["exit_code"]), [])
        update = base64.b64decode(reports["help-update"]["stdout_base64"], validate=True).decode("utf-8")
        upgrade = base64.b64decode(reports["help-upgrade"]["stdout_base64"], validate=True).decode("utf-8")
        self.assertEqual(reports["help-update"]["argv"], ["update", "--help"])
        self.assertEqual(reports["help-update"]["exit_code"], 0)
        update_stderr = base64.b64decode(reports["help-update"]["stderr_base64"], validate=True).decode("utf-8")
        self.assertEqual(validate_help("upgrade", update, update_stderr, reports["help-update"]["exit_code"]), [])
        self.assertEqual(normalize(update), normalize(upgrade))

    def test_invalid_documents_against_frozen_contract(self):
        cases = {case["id"]: case for case in self.new["cases"]}
        for expected in INVALID:
            case_id, argv, path, subject, value, reasons = expected
            case = cases[case_id]
            self.assertEqual(case["argv"], argv)
            stdout = base64.b64decode(case["stdout_base64"], validate=True).decode("utf-8")
            stderr = base64.b64decode(case["stderr_base64"], validate=True).decode("utf-8")
            with self.subTest(case=case_id): self.assertEqual(validate_invalid(*expected, stdout, stderr, case["exit_code"]), [])

    def test_transport_mutation_guards(self):
        self.assertTrue(validate_transport({"schema_version": 1}, "run"))
        changed = json.loads(json.dumps(self.new))
        changed["limitations"].pop()
        self.assertTrue(validate_transport(changed, "run"))
        changed = json.loads(json.dumps(self.new))
        changed["cases"][0]["qualification"] = "proven"
        self.assertTrue(validate_transport(changed, "run"))
        changed = json.loads(json.dumps(self.new))
        changed["identity"]["verified"] = False
        self.assertTrue(validate_transport(changed, "run"))
        changed = json.loads(json.dumps(self.new))
        changed["isolation"]["controls"][3]["status"] = "fail"
        self.assertTrue(validate_transport(changed, "run"))
        changed = json.loads(json.dumps(self.new))
        changed["cleanup"]["owned_paths"] = []
        changed["cleanup"]["processes"] = []
        self.assertTrue(validate_transport(changed, "run"))
        changed = json.loads(json.dumps(self.new))
        changed["status"] = "incomplete"
        changed["failure_code"] = "internal_error"
        changed["cases"] = changed["cases"][:3]
        self.assertEqual(validate_transport(changed, "run"), [])
        changed = json.loads(json.dumps(self.new))
        changed["status"] = "blocked"
        changed["failure_code"] = "configuration_missing"
        changed["identity"] = None
        changed["isolation"] = None
        changed["cases"] = []
        changed["cleanup"] = {"processes": [], "owned_paths": [], "complete": True}
        self.assertEqual(validate_transport(changed, "run"), [])
        changed["cases"] = [self.new["cases"][0]]
        self.assertTrue(validate_transport(changed, "run"))
        changed = json.loads(json.dumps(self.new))
        changed["status"] = "incomplete"
        changed["failure_code"] = "cleanup_failed"
        changed["cleanup"]["complete"] = False
        changed["cleanup"]["owned_paths"][0]["removed"] = False
        self.assertEqual(validate_transport(changed, "run"), [])
        changed["failure_code"] = "internal_error"
        self.assertTrue(validate_transport(changed, "run"))


if __name__ == "__main__":
    unittest.main()
