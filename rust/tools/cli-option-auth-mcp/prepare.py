#!/usr/bin/env python3
"""Freeze the public M0.29.c preparation inputs without executing an application."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import tarfile
from contracts import complete

VERSION = "1.1.4"
BASELINE = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
FORM_HASH = "a61f52ea6270068dffd085060838cbccef87e511b27aab96ceaf55d3ad0cdf37"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encoded(data):
    return base64.b64encode(data).decode("ascii")


def prepare(root, original):
    sources = []

    def read(relative):
        path = root / relative
        if "native-instructions" in path.parts or path.name == "baseline-observations.json":
            raise ValueError("forbidden input")
        data = path.read_bytes()
        sources.append({"path": str(relative), "sha256": sha(data)})
        return data

    def load(relative):
        return json.loads(read(relative))

    prefix = Path("rust/target/qualification")
    old = prefix / "m0r1-option-readonly-aggregate-v105-r1"
    source = load(prefix / "m0r1-option-auth-mcp-preparation-v110/public-obligations-source.json")
    proposal = load(old / "next-c-proposal.json")
    answers = load(old / "next-c-answers.json")
    read(old / "next-c-public-corpus-plan-v101.md")
    records = source["rows"]
    if [r["id"] for r in records] != proposal["record_ids"]:
        raise ValueError("source record order differs from proposal")
    if len(records) != 21 or sum(len(r["obligations"]) for r in records) != 65:
        raise ValueError("source must contain 21 records and 65 variants")
    for relative in ["packages/cli/src/commands/handlers/mcp/add.ts", "packages/cli/src/commands/handlers/auth/shared.ts"]:
        data = (original / relative).read_bytes()
        sources.append({"path": "Original/" + relative, "sha256": sha(data)})

    rows = []

    def add(case_id, argv, purposes, fixture="auth-selected", overlay=None):
        rows.append({"id": case_id, "argv": argv, "cwd": "/sandbox/cwd", "environment_overlay": overlay or {},
                     "environment_unset": ["OPENCODE_PASSWORD", "OPENCODE_SERVER_PASSWORD"] if not overlay else [],
                     "fixture_id": fixture, "reset_recipe_id": fixture,
                     "purposes": [{"record_id": "remaining:cli:" + p, "variant_indexes": indexes} for p, indexes in purposes],
                     "disposition": "execute", "outcome_status": "capture_required",
                     "predicate_ids": ["execution", "preservation", "purpose-bound-state"],
                     "observation_schema": "observation-v1"})

    for owner in ["login", "logout", "switch"]:
        sibling = ["owned-form", "--method", "form", "--answer", "v=x"] if owner == "login" else ["owned-auth", "A_ID" if owner == "logout" else "B_ID"]
        owner_id = "auth/" + owner + ":param:"
        forms = [
            ("omitted", [], [(owner_id + "standalone", [0]), (owner_id + "server", [0])]),
            ("standalone", ["--standalone"], [(owner_id + "standalone", [1, 2])]),
            ("explicit-false", ["--server", "http://127.0.0.1:49375", "--standalone=false"], [(owner_id + "server", [1]), (owner_id + "standalone", [2])]),
            ("negated", ["--server", "http://127.0.0.1:49375", "--no-standalone"], [(owner_id + "standalone", [2])]),
            ("empty-server", ["--server", ""], [(owner_id + "server", [2])]),
            ("missing-server", ["--server"], [(owner_id + "server", [2])]),
            ("conflict", ["--server", "http://127.0.0.1:49375", "--standalone"], [(owner_id + "server", [1]), (owner_id + "standalone", [1])]),
            ("pre-command", None, [(owner_id + "server", [1])]),
            ("refused", ["--server", "http://127.0.0.1:49379"], [(owner_id + "server", [1])]),
            ("unauthorized", ["--server", "http://127.0.0.1:49377"], [(owner_id + "server", [1])]),
        ]
        for name, flags, purposes in forms:
            argv = ["--server", "http://127.0.0.1:49375", "auth", owner] + sibling if flags is None else ["auth", owner] + sibling + flags
            add("auth-" + owner + "-connection-" + name, argv, purposes)
    login = "auth/login:param:"
    for name, args, param, indexes in [
        ("target-omitted", ["--method", "form", "--answer", "v=x"], "target", [0]),
        ("target-empty", ["", "--method", "form", "--answer", "v=x"], "target", [2]),
        ("method-omitted", ["owned-form", "--answer", "v=x"], "method", [0]),
        ("method-empty", ["owned-form", "--method", "", "--answer", "v=x"], "method", [2]),
        ("method-missing", ["owned-form", "--method"], "method", [2]),
    ]:
        add("auth-login-" + name, ["auth", "login"] + args, [(login + param, indexes)], "form-required")
    answer_values = [
        ("omitted", [], [0], "form-hidden-default"), ("single", ["v=a=b"], [1, 2], "form-required"),
        ("empty", [""], [2], "form-required"), ("missing", None, [2], "form-required"),
        ("repeated", ["v=first", "v=last"], [3], "form-required"),
        ("100", [f"v=c{i:03d}" for i in range(100)], [3], "form-required"),
        ("101", [f"v=c{i:03d}" for i in range(101)], [3], "form-required"),
        ("malformed", ["broken"], [2], "form-required"),
    ]
    for name, values, indexes, fixture in answer_values:
        argv = ["auth", "login", "owned-form", "--method", "form"]
        argv += ["--answer"] if values is None else [part for value in values for part in ["--answer", value]]
        add("auth-login-answer-" + name, argv, [(login + "answer", indexes)], fixture)
    for owner in ["logout", "switch"]:
        for param in ["target", "credential"]:
            for kind in ["omitted", "empty"]:
                args = ([] if kind == "omitted" else [""]) if param == "target" else ["owned-auth"] + ([] if kind == "omitted" else [""])
                add("auth-" + owner + "-" + param + "-" + kind, ["auth", owner] + args,
                    [("auth/" + owner + ":param:" + param, [0] if kind == "omitted" else [2])])
    mcp = "mcp/add:param:"
    remote = ["--url", "http://127.0.0.1:49378/mcp"]
    mcp_cases = [
        ("name-omitted", remote, "name", [0]), ("name-empty", [""] + remote, "name", [2]),
        ("command-zero-remote", ["owned"] + remote, "command", [0, 2]),
        ("command-zero", ["owned"], "command", [0, 2]),
        ("command-one", ["owned", "--", "owned-command"], "command", [1, 2]),
        ("command-many", ["owned", "--", "owned-command", "-y", "arg"], "command", [3]),
        ("command-empty", ["owned", "--", ""], "command", [2]),
        ("url-empty", ["owned", "--url", ""], "url", [2]),
        ("url-missing", ["owned", "--url"], "url", [2]),
        ("url-invalid", ["owned", "--url", "not-a-url"], "url", [2]),
    ]
    for param in ["header", "env"]:
        for kind, values in [("single", ["K=V"]), ("repeated", ["K=V", "L=W"]), ("malformed", ["broken"]), ("empty", [""]), ("missing", None)]:
            base = ["owned"] + (remote if param == "header" else [])
            flags = ["--" + param] if values is None else [part for value in values for part in ["--" + param, value]]
            args = base + flags + (["--", "owned-command"] if param == "env" and values is not None else [])
            mcp_cases.append((param + "-" + kind, args, param, [1] if kind == "single" else [2]))
    for name, flag in [("true", "--global"), ("false", "--global=false"), ("negated", "--no-global")]:
        mcp_cases.append(("global-" + name, ["owned", flag] + remote, "global", [1, 2]))
    for name, args, param, indexes in mcp_cases:
        add("mcp-add-" + name, ["mcp", "add"] + args, [(mcp + param, indexes)], "mcp-config")
    for owner in ["auth", "logout"]:
        for kind, args, indexes in [("omitted", [], [0]), ("empty", [""], [2]), ("valid", ["owned"], [1])]:
            add("mcp-" + owner + "-name-" + kind, ["mcp", owner] + args, [("mcp/" + owner + ":param:name", indexes)], "mcp-oauth")
    if len(rows) != 80 or len({r["id"] for r in rows}) != 80:
        raise ValueError("corpus must contain exactly 80 distinct rows")
    # Add explicit sibling purposes; these are obligations, not inferred acceptance.
    for row in rows:
        owner = row["argv"][1] if row["argv"][:1] == ["auth"] else None
        if owner in ["login", "logout", "switch"] and "owned-" in " ".join(row["argv"]):
            row["purposes"].append({"record_id": "remaining:cli:auth/" + owner + ":param:target", "variant_indexes": [1]})
        if owner == "login" and "form" in row["argv"]:
            row["purposes"].append({"record_id": "remaining:cli:" + login + "method", "variant_indexes": [1]})
        if owner in ["logout", "switch"] and any(x in row["argv"] for x in ["A_ID", "B_ID"]):
            row["purposes"].append({"record_id": "remaining:cli:auth/" + owner + ":param:credential", "variant_indexes": [1]})
    for row in rows:
        if row["id"].startswith("mcp-add-"):
            argv = row["argv"]
            if len(argv) > 2 and argv[2] == "owned":
                row["purposes"].append({"record_id": "remaining:cli:" + mcp + "name", "variant_indexes": [1]})
            for param in ["url", "header", "env", "global"]:
                if not any(token == "--" + param or token.startswith("--" + param + "=") or token == "--no-" + param for token in argv):
                    row["purposes"].append({"record_id": "remaining:cli:" + mcp + param, "variant_indexes": [0]})
            if "--url" in argv and "http://127.0.0.1:49378/mcp" in argv:
                row["purposes"].append({"record_id": "remaining:cli:" + mcp + "url", "variant_indexes": [1]})
    compound_variant_purposes = {
        "auth-login-target-omitted": "auth/login:param:target",
        "auth-logout-target-omitted": "auth/logout:param:target",
        "auth-logout-credential-omitted": "auth/logout:param:credential",
        "auth-switch-target-omitted": "auth/switch:param:target",
        "auth-switch-credential-omitted": "auth/switch:param:credential",
        "mcp-add-name-omitted": "mcp/add:param:name",
        "mcp-add-header-single": "mcp/add:param:header",
        "mcp-add-env-single": "mcp/add:param:env",
        "mcp-auth-name-omitted": "mcp/auth:param:name",
        "mcp-logout-name-omitted": "mcp/logout:param:name",
    }
    for row in rows:
        if row["id"] in compound_variant_purposes:
            row["purposes"].append({"record_id": "remaining:cli:" + compound_variant_purposes[row["id"]], "variant_indexes": [2]})
    mappings = []
    for record in records:
        for obligation in record["obligations"]:
            case_ids = [r["id"] for r in rows if any(p["record_id"] == record["id"] and obligation["variant_index"] in p["variant_indexes"] for p in r["purposes"])]
            boundary = record["id"].endswith("mcp/add:param:command") and obligation["variant_index"] == 3
            mappings.append({**obligation, "planned_case_ids": case_ids, "status": "planned" if case_ids else "unresolved", "boundary_not_applicable": "No nonnegative command count lies outside [0,infinity); max is null." if boundary else None})

    # Read only four exact-purpose report observations, never publish operations or streams.
    archive = Path("specs/evidence/rust-m0r1-auth-v15/result.tar.gz")
    read(archive)
    bindings = []
    with tarfile.open(root / archive) as bundle:
        member = answers["auth_answer"]["member"]
        report_bytes = bundle.extractfile(member).read()
        if sha(report_bytes) != FORM_HASH:
            raise ValueError("qualified form report hash mismatch")
        report = json.loads(report_bytes)
        for observation in answers["auth_answer"]["observations"]:
            index = int(observation["pointer"].split("/")[2])
            case = report["cases"][index]
            if case["id"] != observation["case"]:
                raise ValueError("qualified case pointer mismatch")
            step = case["steps"][0]
            result = step["result"]
            marker = next(f for f in step["after"]["files"] if f["path"] == "/sandbox/markers/form-answer.json")
            bindings.append({"id": case["id"], "status": "candidate_not_accepted", "artifact": str(archive), "member": member,
                "member_sha256": FORM_HASH, "pointer": observation["pointer"], "purpose": observation["proven"],
                "argv": step["argv"], "environment_overlay": step.get("environment_overlay"), "cwd": step.get("cwd"),
                "result_descriptor": {"kind": "process", "exit_code": result["exit_code"], "signal": result["signal"], "timed_out": result["timed_out"], "output_limited": result["output_limited"]},
                "marker": marker, "unresolved": ["exact qualification join and original fixture/reset schema approval"]})
    fixture_prefix = prefix / "m0r1-auth-inputs-v15-r4"
    manifest = load(fixture_prefix / "manifest.json")
    fixtures = []
    for case_id in ["F01", "F06", "F08", "F09"]:
        fixture = next(f for f in manifest["fixtures"] if f["case_id"] == case_id)
        files = []
        for item in fixture["files"]:
            # Only this declared fixture's files; do not follow arbitrary source_path values.
            relative = fixture_prefix / case_id / Path(item["sandbox_path"]).relative_to("/sandbox")
            content = read(relative)
            if sha(content) != item["sha256"]:
                raise ValueError("fixture file hash mismatch: " + str(relative))
            files.append({"path": item["sandbox_path"], "mode": item["mode"], "sha256": sha(content), "bytes_base64": encoded(content)})
        fixtures.append({"id": "qualified-" + case_id, "files": files, "environment_overlay": fixture["environment_overlay"],
            "initial_accounts": fixture["initial_accounts"], "aliases": fixture["aliases"], "observation_paths": fixture["observation_paths"]})
    gaps = [
        {"id": "selected-auth-fixtures", "requirements": ["OPTC02"], "detail": "Independent U/V/private fixture launch, account seed and sentinel, exact password overlays, A_ID/B_ID binding, reset and actual401 endpoint recipes require approval; qualified form fixtures do not establish them."},
        {"id": "mcp-oauth-fixtures", "requirements": ["OPTC04"], "detail": "Owned loopback OAuth endpoint implementation, credential baseline schema and reset lifecycle are not frozen by the supplied source plan."},
        {"id": "reuse-joins", "requirements": ["OPTC01"], "detail": "Candidate evidence is curated but exact qualification/original-environment/schema joins remain unaccepted; all rows remain execute."},
        {"id": "purpose-predicates", "requirements": ["OPTC05"], "detail": "Full per-row connection order and unrelated-state predicates require frozen selected-auth/MCP fixture contracts."},
    ]
    unmapped = [m["id"] for m in mappings if not m["planned_case_ids"] and not m["boundary_not_applicable"]]
    if unmapped:
        gaps.append({"id": "unmapped-variants", "requirements": ["OPTC01"], "detail": unmapped})
    documents = {
        "obligations.json": {"records": records, "variant_bindings": mappings},
        "case-plan.json": {"cases": rows},
        "execution-mask.json": {"rows": [{"case_id": r["id"], "disposition": r["disposition"], "reason": "No exact reuse join accepted"} for r in rows]},
        "reuse-bindings.json": {"bindings": bindings, "accepted_reuse_count": 0},
        "fixtures.json": {"qualified_form_fixtures": fixtures, "reset_policy": "Fresh owned namespace and file/account baselines before each mutating row; stop owned processes and verify owned root absent after each row.", "runtime_fixture_status": "blocked", "unresolved": gaps},
        "predicate-contracts.json": {"predicates": [
            {"id": "execution", "definition": "Record actual exit_code, signal, timed_out and output_limited; capture_required outcomes supply no guessed exit or diagnostic assertions."},
            {"id": "preservation", "definition": "Compare all predeclared unrelated file bytes and full account connection order before and after; unexplained changes fail."},
            {"id": "purpose-bound-state", "definition": "Evaluate each mapped obligation against actual selected endpoint, account addition/activation/removal or complete MCP config and destination; parser success alone is insufficient.", "status": "blocked_pending_fixture_contracts"},
            {"id": "syntax-admission", "definition": "Observe false/negated syntax admission before asserting project destination; rejected syntax requires captured diagnostic and unchanged state."}], "command_boundary": answers["mcp_command"]},
        "observation-schema.json": {"id": "observation-v1", "type": "object", "required": ["case_id", "argv", "cwd", "environment_overlay", "result", "before", "after", "selection", "cleanup"], "properties": {
            "case_id": {"type": "string"}, "argv": {"type": "array", "items": {"type": "string"}}, "cwd": {"type": "string"}, "environment_overlay": {"type": "object"},
            "result": {"type": "object", "required": ["exit_code", "signal", "timed_out", "output_limited", "stdout_base64", "stderr_sha256"]},
            "before": {"type": "object", "required": ["files", "accounts"]}, "after": {"type": "object", "required": ["files", "accounts"]},
            "selection": {"type": "object", "required": ["endpoint_id", "evidence"]}, "cleanup": {"type": "object", "required": ["owned_processes_absent", "owned_root_absent"]}}, "status": "partial_pending_fixture_state_schemas"},
    }
    documents["input-manifest.json"] = {"schema_version": 1, "task": "M0.29.c", "version": VERSION, "baseline_commit": BASELINE,
        "runtime_ready": False, "status": "preparation_blocked", "counts": {"records": 21, "variants": 65, "planned_rows": 80}, "records": 21, "original_variants": 65, "prospective_rows": 80,
        "execute_count": 80, "accepted_reuse_count": 0, "documents": {}, "sources": sorted(sources, key=lambda x: x["path"]), "unresolved": gaps,
        "lifecycle": {"application_execution": "forbidden during preparation", "runtime_go": "Root approval after complete fixture/schema/input validation and review CLEAR", "outcomes": "capture_required until observed"}}
    complete(documents, read, report, manifest)
    documents["input-manifest.json"]["sources"] = sorted(sources, key=lambda x: x["path"])
    return documents


def validate_normative(normative, documents):
    if not isinstance(normative, dict) or normative.get("schema_version") != 1 or normative.get("task") != "M0.29.c":
        raise ValueError("normative-header")
    if normative.get("contract_version", normative.get("version")) != VERSION or normative.get("baseline_commit") != BASELINE:
        raise ValueError("normative-identity")
    def entries(name):
        value = normative[name]
        if isinstance(value, dict):
            return [{**item, "id": item.get("id", key)} for key, item in value.items()]
        if isinstance(value, list):
            return value
        raise ValueError("normative-collection")
    originals = entries("original_records")
    cases = entries("case_contracts")
    resets = entries("reset_contracts")
    reuse = entries("reuse_contracts")
    predicates = entries("predicate_contracts")
    def identity(item):
        return item.get("case_id", item.get("record_id", item.get("id")))
    if len(originals) != 21 or {identity(item) for item in originals} != {item["id"] for item in documents["obligations.json"]["records"]}:
        raise ValueError("normative-records")
    for original in originals:
        expected = next(item for item in documents["obligations.json"]["records"] if item["id"] == identity(original))
        if original.get("declaration") != expected["declaration"] or original.get("original_input_variants") != expected["original_input_variants"]:
            raise ValueError("normative-original-contract")
    if len(cases) != 80 or {identity(item) for item in cases} != {item["id"] for item in documents["case-plan.json"]["cases"]}:
        raise ValueError("normative-cases")
    if len(reuse) != 8 or {identity(item) for item in reuse} != {item["id"] for item in documents["case-plan.json"]["cases"] if item["disposition"] == "accepted_reuse"}:
        raise ValueError("normative-reuse")
    if len(resets) != 72 or not predicates:
        raise ValueError("normative-contracts")
    counts = normative["counts"]
    if any(counts.get(key) != value for key, value in {"records": 21, "variants": 65, "planned_rows": 80}.items()):
        raise ValueError("normative-counts")
    if normative.get("execute_count", counts.get("execute", counts.get("execute_count"))) != 72 or normative.get("accepted_reuse_count", counts.get("accepted_reuse", counts.get("accepted_reuse_count"))) != 8:
        raise ValueError("normative-dispositions")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--original-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--normative-source", type=Path, help="Separate Root-curated normative anchor JSON; never generated or qualified by this tool")
    args = parser.parse_args()
    documents = prepare(args.source_root.resolve(), args.original_root.resolve())
    manifest = documents["input-manifest.json"]
    manifest["normative_source"] = None
    normative_bytes = None
    if args.normative_source:
        try:
            normative_bytes = args.normative_source.read_bytes()
            normative = json.loads(normative_bytes)
            validate_normative(normative, documents)
        except (OSError, ValueError, TypeError, KeyError):
            manifest["unresolved"].append({"id": "invalid-normative-source", "requirements": ["OPTC05", "OPTC06"], "detail": "Root normative input has an invalid or incomplete header, anchors or counts."})
        else:
            manifest["normative_source"] = {"path": "original-obligations-source.json", "bytes": len(normative_bytes), "sha256": sha(normative_bytes)}
            manifest["unresolved"] = [gap for gap in manifest["unresolved"] if gap["id"] not in ["root-normative-source", "normative-source"]]
    else:
        manifest["unresolved"].append({"id": "normative-source", "requirements": ["OPTC05", "OPTC06"], "detail": "Separate Root-curated normative anchor source must be supplied through --normative-source; tool-generated data is not independently qualified."})
    manifest["runtime_ready"] = not manifest["unresolved"]
    manifest["status"] = "preparation_ready" if manifest["runtime_ready"] else "preparation_blocked"
    documents["fixtures.json"]["runtime_fixture_status"] = "frozen-recipes" if manifest["runtime_ready"] else "frozen-recipes-pending-root-normative-source"
    args.output.mkdir(parents=True, exist_ok=True)
    if manifest["normative_source"] is not None:
        (args.output / "original-obligations-source.json").write_bytes(normative_bytes)
    for name, document in documents.items():
        if name == "input-manifest.json":
            continue
        data = (json.dumps(document, indent=2, sort_keys=True) + "\n").encode()
        (args.output / name).write_bytes(data)
        documents["input-manifest.json"]["documents"][name] = {"path": name, "bytes": len(data), "sha256": sha(data)}
    (args.output / "input-manifest.json").write_text(json.dumps(documents["input-manifest.json"], indent=2, sort_keys=True) + "\n")
    print(json.dumps({"entrypoint": str(args.output / "input-manifest.json"), "runtime_ready": manifest["runtime_ready"], "rows": 80, "unresolved": len(manifest["unresolved"])}))


if __name__ == "__main__":
    main()
