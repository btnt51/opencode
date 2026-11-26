"""Reconcile historical accepted clauses without broadening their boundaries."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys


REVISION = "a4bdf6583a49a2e213a241e9f8d7e075ffe45ad3"
PIN = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"


def encoded(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def bounded(value, pointer):
    """Keep exact small observations; explicitly identify larger omitted values."""
    data = encoded(value)
    if len(data) <= 16384:
        return value
    if isinstance(value, dict):
        return {
            key: bounded(item, pointer + "/" + key.replace("~", "~0").replace("/", "~1"))
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [bounded(item, pointer + "/" + str(index)) for index, item in enumerate(value)]
    return {"omitted_value": {"locator": pointer, "json_bytes": len(data), "sha256": digest(data)}}


def main():
    root = Path(__file__).resolve().parents[3]
    raw = subprocess.check_output(
        ["git", "show", REVISION + ":rust/baseline.evidence.json"], cwd=root
    )
    original = json.loads(raw)
    claims = original["claims"]
    require(original["baseline_commit"] == PIN, "historical baseline revision")
    require(len(claims) == 348 and len({c["id"] for c in claims}) == 348, "historical claim count/IDs")
    unmapped = [claim for claim in claims if not claim["mappings"]]
    require(len(unmapped) == 34, "historical unmapped count")
    require(sum(c["id"].startswith("G") for c in unmapped) == 10, "M0G count")
    require(sum(c["id"].startswith("M0F") for c in unmapped) == 24, "M0F count")
    reports = {}
    rows = []
    for claim in unmapped:
        family = "m0g" if claim["id"].startswith("G") else "m0f"
        path = claim["report"]["path"]
        expected = "rust/target/qualification/" + (
            "m0g-final-corpus-r4/report.json" if family == "m0g" else "m0f-runner-full-r1/report.json"
        )
        require(path == expected, "unexpected retained report")
        if path not in reports:
            report_bytes = (root / path).read_bytes()
            report = json.loads(report_bytes)
            require(report["baseline_commit"] == PIN and report["provenance"]["head"] == PIN, "receipt revision")
            require(report["provenance"]["verified"] is True, "receipt provenance")
            require(report["status"] == "pass" and report["errors"] == [], "receipt outcome")
            require(len({op["id"] for op in report["operations"]}) == len(report["operations"]), "duplicate operations")
            reports[path] = {
                "sha256": digest(report_bytes), "baseline_commit": PIN,
                "status": report["status"], "summary": report["summary"],
                "cleanup": report["cleanup"], "errors": report["errors"],
                "observations": {}, "source": report,
            }
        retained = reports[path]
        report = retained["source"]
        pointer = claim["report"]["locator"]
        parts = pointer.split("/")
        require(len(parts) == 3 and parts[1] == "clauses", "clause pointer")
        clause = report["clauses"][int(parts[2])]
        require(clause["id"] == claim["id"], "receipt clause identity")
        require(claim["outcome"] == "accepted" and clause["status"] == "pass", "clause outcome")
        require(bool(clause["operation_ids"]), "clause operation references")
        contract = (root / claim["contract"]["path"]).read_text()
        if family == "m0g" or claim["id"] == "M0F03.runner-gap":
            require(claim["id"] in contract, "contract clause locator")
        else:
            case, suffix = claim["id"].split(".", 1)
            require(any("| " + case + " |" in line and "." + suffix in line for line in contract.splitlines()), "contract catalogue locator")
        acceptance = (root / claim["acceptance"]["path"]).read_text()
        require(claim["acceptance"]["locator"].removeprefix("paragraph beginning ") in acceptance, "acceptance locator")
        references = []
        for op_id in clause["operation_ids"]:
            matches = [(i, op) for i, op in enumerate(report["operations"]) if op["id"] == op_id]
            require(len(matches) == 1, "missing receipt operation")
            index, operation = matches[0]
            op_pointer = "/operations/" + str(index)
            require(operation["case_id"] == claim["id"].split(".")[0], "operation case")
            if op_pointer not in retained["observations"]:
                # Raw serialized traces duplicate structured request/response data.
                retained["observations"][op_pointer] = bounded(
                    {key: value for key, value in operation.items() if key != "raw"}, op_pointer
                )
            references.append(op_pointer)
        rows.append({
            "key": "supplement:" + family + ":" + claim["id"],
            "original_claim": claim, "contract": claim["contract"],
            "acceptance": claim["acceptance"], "report": claim["report"],
            "source_report_sha256": retained["sha256"], "receipt": clause,
            "observation_pointers": references,
            "operation_reference_count": len(references),
            "unique_operation_count": len(set(references)),
            "relationship": "exact_accepted_clause_only", "runtime_parity": False,
        })
    require(len({row["key"] for row in rows}) == 34, "supplement identities")
    for retained in reports.values():
        del retained["source"]
    return {
        "schema_version": 1, "requirements": ["TR02", "TR04"],
        "original": {"revision": REVISION, "path": "rust/baseline.evidence.json", "sha256": digest(raw),
                     "claims_total": 348, "linked_claims": 314, "unmapped_claims": 34,
                     "registry": original["registry"]},
        "scope": "Supplemental clause links only; original mappings, versions, scopes and remaining gaps are preserved. No HTTP/plugin substitution or native runtime parity.",
        "historical_profiles": {
            "m0g": {"contract": "specs/rust-m0g-tester-brief.md", "version": "v1.0 with accepted v1.2/v1.3 clarifications", "acceptance": "specs/rust-m0g-closure.md"},
            "m0f_v1_2": {"contract": "specs/rust-m0f-public-contract.md", "acceptance": "specs/rust-m0f-closure.md", "outcome": "29 pass/1 required unproven; runner-gap unchanged in that historical profile"},
            "m0f_v1_3": {"contract": "specs/rust-m0f-runner-public-contract.md", "acceptance": "specs/rust-m0f-runner-closure.md", "outcome": "30 pass; supported Linux/euid1000 permission denial; unsupported-host dynamic profile untested"},
        },
        "observation_policy": "Exact structured operations shared by report pointer; raw duplicate traces excluded. JSON scalar values over 16384 bytes replaced by explicit canonical-JSON byte count/hash and original report pointer.",
        "rows": rows, "reports": reports,
    }


if __name__ == "__main__":
    try:
        result = main()
    except (OSError, ValueError, KeyError, IndexError, subprocess.CalledProcessError) as error:
        print("supplement reconciliation failed: " + str(error), file=sys.stderr)
        sys.exit(1)
    sys.stdout.buffer.write(encoded(result) + b"\n")
