"""Public-contract adjudication for the 28 M0L CLI reference captures."""
import base64
import hashlib
import json
import os
import re
import unittest
from pathlib import Path

REPORT_SHA256 = "6b7f91014ddae6002d325b317de1661f3925568963337d0c089d316029323faf"
HERE = Path(__file__).parent
FIXTURE = HERE / "fixtures" / "m0l-phase2-expectations.json"
REQUIRED_HELP_HEADINGS = ("DESCRIPTION", "USAGE", "FLAGS", "GLOBAL FLAGS")
SECTION_HEADINGS = (*REQUIRED_HELP_HEADINGS, "ARGUMENTS", "SUBCOMMANDS")


def load_expectations():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def decode_report(raw):
    return json.loads(raw)


def has_token(text, token):
    normalized_text = normalized_space(text)
    normalized_token = normalized_space(token)
    pattern = r"(?<![\w-])" + re.escape(normalized_token).replace(r"\ ", r"\s+") + r"(?![\w-])"
    return re.search(pattern, normalized_text, re.IGNORECASE) is not None


def diagnostic_statements(stderr):
    statements = []
    for raw_line in stderr.splitlines():
        line = raw_line.strip()
        if not line or re.fullmatch(r"ERRORS?", line, re.IGNORECASE):
            continue
        line = re.sub(r"^(?:[-*]\s*)", "", line)
        if re.match(r"^(?:invalid value|missing value|missing required argument|unrecognized|expected)\b", line, re.IGNORECASE):
            statements.append(line)
        elif statements:
            statements[-1] += " " + line
        else:
            statements.append(line)
    return [re.sub(r"\s+", " ", statement).strip() for statement in statements]


def contains_phrase(text, phrase):
    normalized = re.sub(r"\s+", " ", text).casefold()
    phrase = re.sub(r"\s+", " ", phrase).casefold()
    return phrase in normalized


def normalized_space(text):
    return re.sub(r"\s+", " ", text).strip()


def section_map(text):
    lines = text.splitlines()
    headings = {}
    for index, line in enumerate(lines):
        normalized = re.sub(r"[ \t]+", " ", line).strip().upper()
        if normalized in SECTION_HEADINGS:
            headings.setdefault(normalized, []).append(index)
    sections = {}
    for heading, indexes in headings.items():
        for index in indexes:
            end = next((i for i in range(index + 1, len(lines))
                        if re.sub(r"[ \t]+", " ", lines[i]).strip().upper() in SECTION_HEADINGS), len(lines))
            sections.setdefault(heading, []).append(" ".join(lines[index + 1:end]))
    return sections


def adjudicate(report, expectations):
    errors = []
    expected = expectations["cases"]
    cases = report.get("cases")
    if not isinstance(cases, list):
        return ["cases must be an array"]
    if len(cases) != len(expected):
        errors.append(f"expected {len(expected)} cases, got {len(cases)}")
    decoded = []
    for index, spec in enumerate(expected):
        if index >= len(cases):
            errors.append(f"missing case {spec['id']}")
            continue
        case = cases[index]
        label = spec["id"]
        if case.get("id") != spec["id"]:
            errors.append(f"case {index} identity mismatch: expected {label}")
        if case.get("argv") != spec["argv"]:
            errors.append(f"{label}: argv mismatch")
        if case.get("qualification") != "unproven":
            errors.append(f"{label}: qualification must remain unproven")
        if case.get("exit_code") != spec["exit_code"]:
            errors.append(f"{label}: wrong exit status")
        if case.get("signal") is not None or case.get("timed_out") is not False or case.get("output_limited") is not False:
            errors.append(f"{label}: signal, timeout, or output limit observed")
        try:
            stdout = base64.b64decode(case["stdout_base64"], validate=True).decode("utf-8")
            stderr = base64.b64decode(case["stderr_base64"], validate=True).decode("utf-8")
        except (KeyError, ValueError, UnicodeDecodeError):
            errors.append(f"{label}: streams must be valid base64 UTF-8")
            decoded.append((spec, "", ""))
            continue
        decoded.append((spec, stdout, stderr))
        if any(re.search(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07]*(?:\x07|\x1b\\))", text) for text in (stdout, stderr)):
            errors.append(f"{label}: ANSI escape found")
        if spec["exit_code"] == 0 and stderr:
            errors.append(f"{label}: help stderr must be empty")
        if spec["exit_code"] == 1 and not stderr:
            errors.append(f"{label}: diagnostic stderr is empty")
        for term in spec["stdout_all"]:
            if not has_token(stdout, term):
                errors.append(f"{label}: missing stdout criterion {term}")
        for term in spec["stdout_forbidden"]:
            if has_token(stdout, term):
                errors.append(f"{label}: forbidden help option {term}")
        for pattern in spec["stdout_regex"]:
            if not re.search(pattern, stdout, re.IGNORECASE):
                errors.append(f"{label}: missing stdout pattern {pattern}")
        sections = section_map(stdout)
        usage_parts = sections.get("USAGE", [])
        if len(usage_parts) != 1:
            errors.append(f"{label}: USAGE must be one standalone section")
        elif normalized_space(usage_parts[0]) != spec["usage"]:
            errors.append(f"{label}: usage syntax mismatch")
        for heading in REQUIRED_HELP_HEADINGS:
            contents = sections.get(heading, [])
            if len(contents) != 1 or not normalized_space(contents[0]):
                errors.append(f"{label}: missing or empty {heading} section")
        if spec["stderr_heading"] and not any(re.fullmatch(r"\s*ERRORS?\s*", line, re.IGNORECASE) for line in stderr.splitlines()):
            errors.append(f"{label}: missing standalone error heading")
        statements = diagnostic_statements(stderr)
        for group in spec["diagnostic_groups"]:
            if not any(all(contains_phrase(statement, term) if " " in term else has_token(statement, term) for term in group) for statement in statements):
                errors.append(f"{label}: missing related diagnostic {group[0]}")
    by_id = {spec["id"]: stdout for spec, stdout, _ in decoded}
    if "help-upgrade" in by_id and "help-update" in by_id and normalized_space(by_id["help-upgrade"]) != normalized_space(by_id["help-update"]):
        errors.append("upgrade/update help documents diverge")
    return errors


def synthetic_case(spec):
    options = " ".join(spec["stdout_all"])
    stdout = "\n".join(("DESCRIPTION", "CLI command help", "USAGE", spec["usage"], "FLAGS", options or "options", "GLOBAL FLAGS", "--help -h --version -v --wizard --completions --log-level --print-logs"))
    if spec["id"] == "help-pair":
        stdout += " HTTP(S)"
    stderr = "" if spec["exit_code"] == 0 else "ERROR\n" + "\n".join(" ".join(group) for group in spec["diagnostic_groups"])
    enc = lambda value: base64.b64encode(value.encode("utf-8")).decode("ascii")
    return {"id": spec["id"], "argv": spec["argv"], "qualification": "unproven",
            "stdout_base64": enc(stdout), "stderr_base64": enc(stderr),
            "exit_code": spec["exit_code"], "signal": None, "timed_out": False,
            "output_limited": False, "elapsed_ms": 1}


def report_for(expectations):
    return {"cases": [synthetic_case(spec) for spec in expectations["cases"]]}


def get_stream(case, field):
    return base64.b64decode(case[field]).decode("utf-8")


def set_stdout(case, text):
    case["stdout_base64"] = base64.b64encode(text.encode("utf-8")).decode("ascii")


def set_stderr(case, text):
    case["stderr_base64"] = base64.b64encode(text.encode("utf-8")).decode("ascii")


class PublicContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.expectations = load_expectations()

    def test_supplied_report_is_pinned_and_adjudicated(self):
        path = os.environ.get("OPENCODE_M0L_PHASE2_REPORT")
        self.assertTrue(path, "OPENCODE_M0L_PHASE2_REPORT is required")
        raw = Path(path).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), REPORT_SHA256, "report digest mismatch")
        report = decode_report(raw.decode("utf-8"))
        self.assertEqual(report.get("schema_version"), 1)
        self.assertEqual(report.get("task"), "M0L")
        self.assertEqual(report.get("mode"), "run")
        self.assertEqual(report.get("status"), "complete")
        self.assertEqual(adjudicate(report, self.expectations), [])

    def test_fixture_has_all_28_unique_cases_and_stable_owners(self):
        cases = self.expectations["cases"]
        self.assertEqual(len(cases), 28)
        self.assertEqual(len({case["id"] for case in cases}), 28)
        self.assertEqual([case["id"] for case in cases[:7]], ["help-root", "help-upgrade", "help-update", "help-run", "help-stats", "help-session-list", "help-pair"])
        self.assertEqual(cases[1]["owner"], cases[2]["owner"])
        self.assertTrue(all(case["owner"].startswith("cli:") for case in cases))

    def test_synthetic_contract_and_layout_variants_pass(self):
        report = report_for(self.expectations)
        self.assertEqual(adjudicate(report, self.expectations), [])
        index = next(i for i, case in enumerate(report["cases"]) if case["id"] == "help-session-list")
        for case in report["cases"]:
            stdout = get_stream(case, "stdout_base64")
            if "session list" in normalized_space(stdout):
                stdout = re.sub(r"session\s+list", "session\n list", stdout, flags=re.IGNORECASE)
                set_stdout(case, stdout.replace("GLOBAL FLAGS", "GLOBAL  FLAGS"))
        self.assertEqual(adjudicate(report, self.expectations), [])

    def test_required_headings_and_content_mutations_fail_for_invalid_stdout(self):
        for heading in REQUIRED_HELP_HEADINGS:
            report = report_for(self.expectations)
            index = next(i for i, spec in enumerate(self.expectations["cases"]) if spec["id"] == "session-list-invalid-format")
            case = report["cases"][index]
            stdout = get_stream(case, "stdout_base64")
            if heading == "USAGE":
                stdout = stdout.replace("USAGE\n", "", 1)
            else:
                stdout = stdout.replace(heading, "REMOVED", 1)
            set_stdout(case, stdout)
            self.assertTrue(adjudicate(report, self.expectations), heading)
        for heading, content in (
            ("DESCRIPTION", "CLI command help"),
            ("USAGE", "opencode session list [flags]"),
            ("FLAGS", "options"),
            ("GLOBAL FLAGS", "--help -h --version -v --wizard --completions --log-level --print-logs"),
        ):
            report = report_for(self.expectations)
            index = next(i for i, spec in enumerate(self.expectations["cases"]) if spec["id"] == "session-list-invalid-format")
            case = report["cases"][index]
            stdout = get_stream(case, "stdout_base64")
            set_stdout(case, stdout.replace(content, "", 1))
            self.assertTrue(adjudicate(report, self.expectations), heading)

    def test_incidental_usage_and_usage_syntax_mutations_fail(self):
        report = report_for(self.expectations)
        case = report["cases"][0]
        stdout = get_stream(case, "stdout_base64")
        set_stdout(case, stdout.replace("USAGE\nopencode", "Usage: opencode", 1))
        self.assertTrue(adjudicate(report, self.expectations))
        for case_id, old, new in [
            ("help-root", "opencode <subcommand> [flags] [<directory>]", "opencode [flags] <subcommand> [<directory>]"),
            ("help-run", "[<message...>]", "<message>"),
            ("session-delete-missing-id", "<sessionID>", "[<sessionID>]"),
            ("session-import-missing-file", "<file>", "[<file>]"),
            ("help-upgrade", "[<target>]", "<target>"),
        ]:
            report = report_for(self.expectations)
            index = next(i for i, spec in enumerate(self.expectations["cases"]) if spec["id"] == case_id)
            stdout = get_stream(report["cases"][index], "stdout_base64")
            set_stdout(report["cases"][index], stdout.replace(old, new, 1))
            self.assertTrue(adjudicate(report, self.expectations), case_id)

    def test_usage_order_and_extra_command_tokens_fail(self):
        for changed in ("opencode update upgrade [flags] [<target>]", "opencode upgrade extra [flags] [<target>]"):
            report = report_for(self.expectations)
            index = 1
            stdout = get_stream(report["cases"][index], "stdout_base64")
            set_stdout(report["cases"][index], stdout.replace(self.expectations["cases"][index]["usage"], changed, 1))
            self.assertTrue(adjudicate(report, self.expectations), changed)

    def test_upgrade_update_help_must_be_entirely_equivalent(self):
        report = report_for(self.expectations)
        index = next(i for i, spec in enumerate(self.expectations["cases"]) if spec["id"] == "help-update")
        stdout = get_stream(report["cases"][index], "stdout_base64") + "\n--one-sided-option"
        set_stdout(report["cases"][index], stdout)
        self.assertTrue(adjudicate(report, self.expectations))

    def test_option_alias_and_short_alias_mutations_are_rejected(self):
        for case_id, needle, replacement in [("help-run", "--standalone", "standalone"), ("help-root", "-c", "--completions")]:
            report = report_for(self.expectations)
            index = next(i for i, spec in enumerate(self.expectations["cases"]) if spec["id"] == case_id)
            stdout = get_stream(report["cases"][index], "stdout_base64")
            set_stdout(report["cases"][index], re.sub(r"(?<![\w-])" + re.escape(needle) + r"(?![\w-])", replacement, stdout, count=1))
            self.assertTrue(adjudicate(report, self.expectations), case_id)

    def test_choice_bound_and_url_reason_mutations_fail(self):
        for case_id, field, needle, replacement in [
            ("upgrade-invalid-method", "stderr_base64", " npm ", " pnpm "),
            ("stats-zero-limit", "stderr_base64", "greater than or equal to 1", ""),
            ("pair-query", "stderr_base64", "query", ""),
        ]:
            report = report_for(self.expectations)
            index = next(i for i, spec in enumerate(self.expectations["cases"]) if spec["id"] == case_id)
            stream = get_stream(report["cases"][index], field)
            set_stderr(report["cases"][index], stream.replace(needle, replacement, 1))
            self.assertTrue(adjudicate(report, self.expectations), case_id)

    def test_each_negative_days_diagnostic_statement_is_required(self):
        for removed in ("missing value for flag --days expected integer", "unrecognized -1 opencode stats"):
            report = report_for(self.expectations)
            index = next(i for i, spec in enumerate(self.expectations["cases"]) if spec["id"] == "stats-negative-days")
            stderr = get_stream(report["cases"][index], "stderr_base64")
            set_stderr(report["cases"][index], stderr.replace(removed, "unrelated", 1))
            self.assertTrue(adjudicate(report, self.expectations), removed)

    def test_missing_case_status_stream_and_identity_mutations_fail(self):
        report = report_for(self.expectations)
        report["cases"].pop()
        self.assertTrue(adjudicate(report, self.expectations))
        for mutate in (
            lambda case: case.update(exit_code=1),
            lambda case: case.update(id="wrong-command"),
            lambda case: set_stderr(case, "ERROR\nunexpected"),
        ):
            report = report_for(self.expectations)
            mutate(report["cases"][0])
            self.assertTrue(adjudicate(report, self.expectations))


if __name__ == "__main__":
    unittest.main()
