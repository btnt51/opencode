#!/usr/bin/env python3
"""Public-contract checks for the M0.49.r04 fixture reconciliation bundle."""

import argparse
import hashlib
import json
import sqlite3
import sys
from pathlib import Path


class CheckFailure(Exception):
    def __init__(self, case, field):
        self.case = case
        self.field = field


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def digest_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def pointer_value(document, pointer):
    if pointer == "":
        return document
    if not pointer.startswith("/"):
        raise ValueError("pointer")
    index = 0
    while index < len(pointer):
        if pointer[index] == "~":
            if index + 1 >= len(pointer) or pointer[index + 1] not in "01":
                raise ValueError("pointer")
            index += 2
            continue
        index += 1
    value = document
    for token in pointer[1:].split("/"):
        token = token.replace("~1", "/").replace("~0", "~")
        if isinstance(value, list):
            if not token.isdigit() or (len(token) > 1 and token.startswith("0")):
                raise ValueError("pointer")
            value = value[int(token)]
        else:
            value = value[token]
    return value


def escape_pointer(value):
    return str(value).replace("~", "~0").replace("/", "~1")


def scalar_pointers(value, prefix):
    if isinstance(value, dict):
        return {path for key, item in value.items() for path in scalar_pointers(item, prefix + "/" + escape_pointer(key))}
    if isinstance(value, list):
        return {path for index, item in enumerate(value) for path in scalar_pointers(item, prefix + "/" + str(index))}
    return {prefix}


def run(manifest_path, report_path):
    root = manifest_path.resolve().parents[3]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    sha_cache = {}
    json_cache = {}
    report = {"status": "failed", "cases": [], "counts": {}, "findings": [], "finalSweep": {}}
    active_case = "manifest"
    case_results = []
    case_result_index = {}

    def require(condition, case, field):
        if not condition:
            raise CheckFailure(case, field)

    def resolve(ref, case, field, decode=False):
        require(isinstance(ref, dict), case, field)
        relative = ref.get("path")
        expected_sha = ref.get("sha256")
        pointer = ref.get("pointer")
        require(isinstance(relative, str) and isinstance(expected_sha, str), case, field)
        require(isinstance(pointer, str), case, field)
        path = (root / relative).resolve()
        require(path == root or root in path.parents, case, field)
        actual_sha = sha_cache.get(path)
        if actual_sha is None:
            actual_sha = digest_file(path)
            sha_cache[path] = actual_sha
        require(actual_sha == expected_sha, case, field + ".sha256")
        if not decode:
            require(pointer == "", case, field + ".pointer")
            return path
        if path not in json_cache:
            json_cache[path] = json.loads(path.read_text(encoding="utf-8"))
        try:
            return pointer_value(json_cache[path], pointer)
        except (KeyError, IndexError, ValueError, TypeError):
            raise CheckFailure(case, field + ".pointer")

    try:
        require(manifest.get("version") == 1, "manifest", "version")
        require(manifest.get("task") == "M0.49.r04", "manifest", "task")
        required_counts = {"masters": 117, "lineages": {"current": 48, "historical": 57, "bridge": 10, "next": 2}, "outcomes": {"positive_readback": 101, "expected_rejection": 16}}
        require(manifest.get("counts") == required_counts, "manifest", "counts")
        candidate = resolve(manifest.get("candidate"), "manifest", "candidate", True)
        oracle = resolve(manifest.get("oracle"), "manifest", "oracle", True)
        require(oracle.get("version") == 1 and oracle.get("task") == "M0.49.r04", "oracle", "version/task")
        dependencies = manifest.get("dependencies", [])
        require(len(dependencies) == 250, "manifest", "dependencies.count")
        authorized = set()
        for index, ref in enumerate(dependencies):
            require(ref.get("pointer") == "", "manifest", "dependencies[" + str(index) + "].pointer")
            resolve(ref, "manifest", "dependencies[" + str(index) + "]")
            authorized.add((ref.get("path"), ref.get("sha256")))
        candidate_dependencies = candidate.get("dependencies", [])
        require(len(candidate_dependencies) == 38914, "candidate", "dependencies.count")
        for index, ref in enumerate(candidate_dependencies):
            require((ref.get("path"), ref.get("sha256")) in authorized, "candidate", "dependencies.authorization")
            extension = Path(ref.get("path", "")).suffix.lower()
            if extension == ".json":
                resolve(ref, "candidate", "dependencies[" + str(index) + "]", ref.get("pointer") != "")
            else:
                resolve(ref, "candidate", "dependencies[" + str(index) + "]")

        expected_ids = set(oracle.get("cases", {}))
        candidate_cases = candidate.get("cases", {})
        require(len(expected_ids) == 117, "inventory", "caseCount")
        require(set(candidate_cases) == expected_ids, "inventory", "caseIDs")
        category_counts = {"current": 0, "historical": 0, "bridge": 0, "next": 0}
        statuses = {"positive_readback": 0, "expected_rejection": 0}
        event_counts = {"populated": 0, "absent": 0}
        instruction_counts = {"populated": 0, "absent": 0}
        plugin_counts = {"writer-compatible": 0, "writer-absent": 0, "storage-absent": 0}
        job_counts = {"writer-compatible": 0, "writer-absent": 0, "storage-absent": 0}
        claim_counts = {"modern-claim": 0, "historical-suspension": 0, "next-import": 0, "absent": 0}
        resume_values = 0
        sequence_counts = {"present": 0, "absent": 0}
        master_paths = {}

        for case_id in sorted(expected_ids):
            active_case = case_id
            expected = oracle["cases"][case_id]
            actual = candidate_cases[case_id]
            for shared in ("lineage", "master", "outcome", "tables", "derivatives", "runtime"):
                require(actual.get(shared) == expected.get(shared), case_id, shared)
            category = expected.get("lineage")
            require(category in category_counts, case_id, "lineage")
            category_counts[category] += 1
            status = expected.get("outcome")
            require(status in statuses, case_id, "outcome")
            statuses[status] += 1
            runtime = actual.get("runtime", {})
            require(runtime.get("r01") == status, case_id, "runtime.r01")
            require(runtime.get("r02") == ("selected-native-observation" if case_id == "current:20260923013825_project_time_active" else "structural"), case_id, "runtime.r02")
            require(runtime.get("r03") == "structural-storage", case_id, "runtime.r03")
            derivatives = actual.get("derivatives", {})
            require(isinstance(derivatives.get("r02"), dict) and derivatives["r02"], case_id, "sections.derivatives.r02")
            require(isinstance(derivatives.get("r03"), dict) and derivatives["r03"], case_id, "sections.derivatives.r03")
            event_store = derivatives["r02"].get("eventStore", {})
            event_status = event_store.get("status")
            require(event_status in event_counts, case_id, "derivatives.r02.eventStore.status")
            event_counts[event_status] += 1
            if event_status == "absent":
                require(isinstance(event_store.get("reason"), str) and event_store["reason"], case_id, "derivatives.r02.eventStore.reason")
            applicability = derivatives["r03"].get("applicability", {})
            for key, bucket in (("instructions", instruction_counts), ("plugin", plugin_counts), ("job", job_counts)):
                value = applicability.get(key)
                require(value in bucket, case_id, "derivatives.r03.applicability." + key)
                bucket[value] += 1
            claim = applicability.get("claim", {})
            claim_status = claim.get("applicability")
            require(claim_status in claim_counts, case_id, "derivatives.r03.applicability.claim.applicability")
            claim_counts[claim_status] += 1
            if "resume_attempts" in claim.get("values", {}):
                resume_values += 1

            master = actual.get("master")
            require((master.get("path"), master.get("sha256")) in authorized, case_id, "master.authorization")
            master_path = resolve(master, case_id, "master")
            master_paths.setdefault(master_path, {"sha256": master["sha256"], "cases": []})["cases"].append(case_id)
            require(actual.get("masterHashAfter") == master["sha256"], case_id, "masterHashAfter")
            bindings = actual.get("bindings", {})
            required_bindings = {"r01", "r02Recipe", "r02Receipt", "r03Recipe", "r03Receipt"}
            allowed_bindings = required_bindings | {"endpoint", "journal", "seed"}
            require(required_bindings <= set(bindings) and set(bindings) <= allowed_bindings, case_id, "bindings")
            for name, ref in bindings.items():
                require((ref.get("path"), ref.get("sha256")) in authorized, case_id, "bindings." + name + ".authorization")
                extension = Path(ref.get("path", "")).suffix.lower()
                if extension == ".json":
                    resolve(ref, case_id, "bindings." + name, ref.get("pointer") != "")
                else:
                    resolve(ref, case_id, "bindings." + name)

            provenance = actual.get("provenance")
            require(isinstance(provenance, list), case_id, "provenance")
            seen_targets = set()
            for item in provenance:
                require(isinstance(item, dict), case_id, "provenance")
                require("scope" in item and "derivation" in item, case_id, "provenance.shape")
                require(item.get("classification") in {"synthetic", "journal-metadata", "empty-sensitive-table"}, case_id, "provenance.classification")
                origin = item.get("origin")
                require((origin.get("path"), origin.get("sha256")) in authorized, case_id, "provenance.origin.authorization")
                require(Path(origin.get("path", "")).suffix.lower() == ".json", case_id, "provenance.origin.path")
                resolve(origin, case_id, "provenance.origin", True)
                target = item.get("pointer")
                require(isinstance(target, str) and target.startswith("/"), case_id, "provenance.pointer")
                try:
                    pointer_value(actual, target)
                except (KeyError, IndexError, ValueError, TypeError):
                    raise CheckFailure(case_id, "provenance.pointer")
                require(target not in seen_targets, case_id, "provenance.pointer")
                seen_targets.add(target)

            sequence_label = actual.get("sqliteSequence")
            require(sequence_label in {"present; inventoried with all tables", "absent; sqlite_master contains no sqlite_sequence table"}, case_id, "sqliteSequence")
            sequence_counts["present" if sequence_label.startswith("present;") else "absent"] += 1
            required_targets = set()
            for table_name, table in actual.get("tables", {}).items():
                for row_index, row in enumerate(table.get("rows", [])):
                    for column in row:
                        required_targets.add("/tables/" + escape_pointer(table_name) + "/rows/" + str(row_index) + "/" + escape_pointer(column))
            for section, key in (("r02", "inserts"), ("r03", "operations")):
                value = derivatives[section].get(key)
                if value is not None:
                    required_targets.update(scalar_pointers(value, "/derivatives/" + section + "/" + key))
            require(required_targets <= seen_targets, case_id, "provenance.coverage")
            case_result_index[case_id] = len(case_results)
            case_results.append({"id": case_id, "status": "pending"})

        require(category_counts == {"current": 48, "historical": 57, "bridge": 10, "next": 2}, "inventory", "lineageCounts")
        require(statuses == {"positive_readback": 101, "expected_rejection": 16}, "inventory", "outcomeCounts")
        require(event_counts == {"populated": 97, "absent": 20}, "inventory", "eventStatusCounts")
        require(instruction_counts == {"populated": 55, "absent": 62}, "inventory", "instructionCounts")
        require(plugin_counts == {"writer-compatible": 20, "writer-absent": 5, "storage-absent": 92}, "inventory", "pluginCounts")
        require(job_counts == {"writer-compatible": 20, "writer-absent": 5, "storage-absent": 92}, "inventory", "jobCounts")
        require(claim_counts == {"modern-claim": 20, "historical-suspension": 8, "next-import": 1, "absent": 88}, "inventory", "claimCounts")
        require(resume_values == 14, "inventory", "resumeAttemptCount")
        require(sequence_counts == {"present": 4, "absent": 113}, "inventory", "sqliteSequenceCounts")
        require(candidate.get("findings") == [], "candidate", "findings")
        limits = candidate.get("limits")
        require(isinstance(limits, list) and limits and all(isinstance(item, str) and item for item in limits), "candidate", "limits")
        require(candidate.get("counts") == required_counts and candidate.get("counts") == manifest["counts"], "candidate", "counts")

        report["cases"] = case_results
        report["counts"].update(category_counts)
        report["counts"].update(statuses)
        report["counts"].update({"events": event_counts, "instructions": instruction_counts, "plugin": plugin_counts, "job": job_counts, "claim": claim_counts, "resume_attempts": resume_values})
        report["counts"]["sqliteSequence"] = sequence_counts

        for path, master_info in master_paths.items():
            active_case = master_info["cases"][0]
            uri = "file:" + str(path) + "?mode=ro&immutable=1"
            connection = sqlite3.connect(uri, uri=True)
            try:
                tables = connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND (name NOT LIKE 'sqlite_%' OR name='sqlite_sequence') ORDER BY name").fetchall()
                observed = {}
                for (table_name,) in tables:
                    columns = [row[1] for row in connection.execute("PRAGMA table_info(" + json.dumps(table_name) + ")").fetchall()]
                    rows = [dict(zip(columns, row)) for row in connection.execute("SELECT * FROM " + quote_identifier(table_name)).fetchall()]
                    rows.sort(key=canonical)
                    observed[table_name] = {"columns": columns, "rows": rows}
                for case_id in master_info["cases"]:
                    active_case = case_id
                    actual = candidate_cases[case_id]
                    require(observed == actual["tables"], case_id, "tables")
                    has_sequence = connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sqlite_sequence'").fetchone() is not None
                    expected_sequence = actual["sqliteSequence"].startswith("present;")
                    require(has_sequence == expected_sequence, case_id, "sqliteSequence")
                    if has_sequence:
                        sequence_rows = connection.execute("SELECT name, seq FROM sqlite_sequence ORDER BY name").fetchall()
                        require(sequence_rows == [], case_id, "sqliteSequence.rows")
                    case_results[case_result_index[case_id]]["status"] = "passed"
            finally:
                connection.close()

        for path, master_info in master_paths.items():
            expected_sha = master_info["sha256"]
            actual_sha = digest_file(path)
            report["finalSweep"][str(path.relative_to(root))] = actual_sha == expected_sha
            require(actual_sha == expected_sha, "finalSweep", "master.sha256")

        report["status"] = "passed"
    except CheckFailure as failure:
        report["cases"] = case_results
        if failure.case in case_result_index:
            case_results[case_result_index[failure.case]]["status"] = "failed"
        report["findings"].append({"case": failure.case, "field": failure.field})
    except Exception:
        report["cases"] = case_results
        report["findings"].append({"case": active_case, "field": "public-input-or-validation"})

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "cases": len(report["cases"]), "counts": report["counts"], "findings": report["findings"]}, ensure_ascii=False))
    return 0 if report["status"] == "passed" else 1


def quote_identifier(value):
    return '"' + value.replace('"', '""') + '"'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    return run(args.manifest, args.report)


if __name__ == "__main__":
    sys.exit(main())
