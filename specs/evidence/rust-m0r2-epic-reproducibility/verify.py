"""Verify retained reference bindings and recompute the controlled 23-gate corpus."""
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from functools import cache
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
SNAPSHOT = "26050b1681c12884db5b47384d98b9c59fc0cfad"
OLD = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
CURRENT = "ec718a9f9ea590753fd6c88721eff165a9c8a7b7"
METHOD = "specs/evidence/rust-m0r4-performance-method/projection.json"
GATES = "specs/evidence/rust-m0r1-performance-gates/projection.json"
COMPARATOR = "specs/evidence/rust-m0r2-performance-gate-reconciliation/projection.json"
ROOTS = {
    "specs/evidence/rust-m0r1-epic-traceability/map.json.gz": "12f8b34702f33962d0c8ac2d985c833b2a39ccc82499e96e44759b563520cfcf",
    "specs/evidence/rust-m0r2-epic-unmapped/features.json.gz": "dbeb1dda73ec66bfbd6c13012339c595cfaff1357cc729486c65366c4b4757f2",
    "specs/evidence/rust-m0r2-epic-unmapped/supplement.json.gz": "f0126629e09a75c386f309b88ce8af44db60105a8b8e7719be66334d4cd886af",
    "specs/evidence/rust-m0r3-epic-accounting/map.json.gz": "0f6777c283204876c06c6bb6d4bdf6aa03fc23fc16822793bbf87f82c4fbea95",
    "specs/evidence/rust-m0r1-parent-status/audit.json.gz": "6d3968cbf2bc904af80bcf79d4de07185442054a4a5dc0dd78c215c9fea6c872",
}
SOURCE_PINS = ()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


@cache
def git(revision, path):
    result = subprocess.run(["git", "show", revision + ":" + path], cwd=ROOT, capture_output=True)
    return result.stdout if result.returncode == 0 else None


@cache
def retained(path, expected=None, revision=None):
    normalized = path.removeprefix(str(ROOT) + "/")
    local = ROOT / normalized
    candidates = []
    if local.is_file():
        raw = local.read_bytes()
        if expected is None or sha(raw) == expected:
            return "retained-workspace", raw
        candidates.append(("retained-workspace", raw))
    for commit in dict.fromkeys([revision, *SOURCE_PINS, SNAPSHOT, OLD, CURRENT, "a4bdf6583a49a2e213a241e9f8d7e075ffe45ad3"]):
        if commit and not Path(normalized).is_absolute():
            data = git(commit, normalized)
            if data is not None and (expected is None or sha(data) == expected):
                return commit, data
    match = next(((origin, data) for origin, data in candidates if expected is None or sha(data) == expected), None)
    require(match is not None, "missing or mismatched retained binding: " + path)
    return match


@cache
def document(path, expected=None, revision=None):
    _, raw = retained(path, expected, revision)
    return json.loads(gzip.decompress(raw) if path.endswith(".gz") else raw)


def resolve(value, pointer):
    for token in pointer.removeprefix("/").split("/") if pointer else []:
        token = token.replace("~1", "/").replace("~0", "~")
        value = value[int(token)] if isinstance(value, list) else value[token]
    return value


def walk(value):
    if isinstance(value, dict):
        yield value
        for item in value.values():
            yield from walk(item)
    if isinstance(value, list):
        for item in value:
            yield from walk(item)


def numeric(values, count):
    require(len(values) == count and count > 0, "numeric sample count")
    require(all(type(value) in [int, float] and math.isfinite(value) and value >= 0 for value in values), "numeric finite/nonnegative")
    return sorted(values)


def evaluate(values, gate, unit):
    require(unit == gate["unit"], "numeric unit")
    ordered = numeric(values, gate["sampleCount"])
    probability = Decimal("0.05") if gate["statistic"] == "p05-nearest-rank" else Decimal("0.95")
    require(gate["statistic"] in ["p05-nearest-rank", "p95-nearest-rank"], "numeric statistic")
    rank = int((probability * len(ordered)).to_integral_value(rounding=ROUND_CEILING))
    require(rank == gate["rank"], "numeric rank")
    require(gate["comparison"] == (">=" if probability == Decimal("0.05") else "<="), "numeric comparator direction")
    actual = ordered[rank - 1]
    return actual, actual >= gate["threshold"] if gate["comparison"] == ">=" else actual <= gate["threshold"]


def public_values(value, field):
    values = [value]
    for segment in field.split("."):
        array = segment.endswith("[]")
        key = segment.removesuffix("[]")
        values = [item for parent in values for item in (parent[key] if array else [parent[key]])]
    return values


def recompute_resources(raw):
    samples = raw["samples"]
    require(all(a["monotonic_seconds"] < b["monotonic_seconds"] for a, b in zip(samples, samples[1:])), "resource sample freshness/order")
    page = raw["units"]["page_size_bytes"]
    ticks = raw["units"]["clock_ticks_per_second"]
    pid = raw["backend"]["pid"]
    backend = lambda sample: next((p for p in sample["processes"] if p["pid"] == pid), None)
    result = {}
    for name, windows, start_key, end_key in [
        ("serial", raw["serial_windows"], "admission_monotonic", "idle_monotonic"),
        ("batch", raw["batch_windows"], "started_monotonic", "finished_monotonic"),
    ]:
        rows = []
        for window in windows:
            start, end = window[start_key], window[end_key]
            left = max((s for s in samples if s["monotonic_seconds"] <= start), key=lambda s: s["monotonic_seconds"])
            right = min((s for s in samples if s["monotonic_seconds"] >= end), key=lambda s: s["monotonic_seconds"])
            before, after = backend(left), backend(right)
            require(before is not None and after is not None and before["starttime"] == after["starttime"], "CPU backend identity bracket")
            interior = [s for s in samples if start <= s["monotonic_seconds"] <= end]
            rows.append({"backendCpuSeconds": (after["utime_ticks"] + after["stime_ticks"] - before["utime_ticks"] - before["stime_ticks"]) / ticks,
                         "backendSampledPeakRssBytes": max((backend(s) or {"rss_pages": 0})["rss_pages"] * page for s in interior),
                         "processTreeSampledPeakRssBytes": max(sum(p["rss_pages"] for p in s["processes"]) * page for s in interior)})
        result[name] = rows
    result["sampling"] = {
        "backendSampledPeakRssBytes": max((backend(s) or {"rss_pages": 0})["rss_pages"] * page for s in samples),
        "processTreeSampledPeakRssBytes": max(sum(p["rss_pages"] for p in s["processes"]) * page for s in samples),
    }
    return result


def main():
    global SOURCE_PINS
    verified, external, nested_metadata = {}, [], []
    requested = []

    def binding(item, context):
        requested.append((item, context))

    def verify_binding(item, context):
        path = item.get("path", item.get("file"))
        expected = item.get("sha256")
        if not isinstance(path, str) or not isinstance(expected, str) or len(expected) != 64:
            return
        if path.startswith("package/"):
            nested_metadata.append({"path": path, "sha256": expected, "selectedBy": context,
                "representation": "Archive-relative package entrypoint metadata inside the bound corpus manifest, not a repository Input.",
                "memberBytesReplayed": False,
                "scope": "Retained at accepted package/manifest boundary; actual unchanged-plugin cases are verified independently below."})
            return
        if Path(path).is_absolute() and not path.startswith(str(ROOT) + "/"):
            external.append({"path": path, "scope": "historical external execution identity; not a retained relative Input"})
            return
        origin, raw = retained(path, expected, item.get("commit", item.get("revision")))
        if type(item.get("bytes")) is int:
            require(len(raw) == item["bytes"], "retained byte count: " + path)
        pointer = item.get("pointer", item.get("locator", ""))
        observation = None
        if isinstance(pointer, str) and (not pointer or pointer.startswith("/")) and (path.endswith(".json") or path.endswith(".json.gz")):
            observation = resolve(document(path, expected, item.get("commit", item.get("revision"))), pointer)
        key = path + "@" + expected + "#" + str(pointer)
        verified[key] = {"path": path, "sha256": expected, "origin": origin, "pointer": pointer, "selectedBy": context,
                         "observationType": type(observation).__name__}

    manifests = {path: document(path, expected) for path, expected in ROOTS.items()}
    pins = {value for manifest in manifests.values() for item in walk(manifest)
            for key, value in item.items() if key in {
                "source_pin", "commit", "revision", "baseline", "baseline_commit", "forkRevision", "publishedRevision"
            } and isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value)}
    SOURCE_PINS = tuple(sorted(pins))
    for path, value in manifests.items():
        binding({"path": path, "sha256": ROOTS[path]}, "accepted immutable root")
        for item in walk(value):
            binding(item, path)
    trace = manifests[next(iter(ROOTS))]
    representatives = []
    for group, story_ids in trace["groups"].items():
        stories = [story for story in trace["stories"] if story["story"] in story_ids]
        representative = max(stories, key=lambda row: len(row["selectedArtifacts"]))
        representatives.append({key: representative[key] for key in ["story", "group", "scopeKind", "scenarios", "limits", "versionBinding"]})
        for selected in representative["selectedArtifacts"]:
            item = selected["artifact"]
            artifact = document(item["path"], item["sha256"]) if item["path"].endswith((".json", ".json.gz")) else None
            for child in walk(artifact):
                binding(child, group + ":" + representative["story"])
    method, gates, comparator = document(METHOD), document(GATES), document(COMPARATOR)
    for path, value in [(METHOD, method), (GATES, gates), (COMPARATOR, comparator)]:
        for item in walk(value):
            binding(item, path)
    inputs = {name: document(item["path"], item["sha256"]) for name, item in method["inputReceipts"].items()}
    resource_path = inputs["resources"]["evidence"][0]
    binding(resource_path, "raw resource samples")
    raw_resources = document(resource_path["path"], resource_path["sha256"])
    resource_values = recompute_resources(raw_resources)
    require(inputs["fixed"]["result"] == "passed" and inputs["recovery"]["status"] == "passed", "controlled workload outcomes")
    require(gates["profile"]["host"] == method["host"] and gates["profile"]["method"] == method["method"], "controlled profile freshness")
    require(gates["profile"] == comparator["profile"] and gates["baseline"] == method["baseline"] == OLD, "gate profile revision")
    require(len(method["metrics"]) == len(gates["gates"]) == len(comparator["metrics"]) == 23, "23 numeric identities")
    results = []
    for metric, gate, accepted in zip(method["metrics"], gates["gates"], comparator["metrics"]):
        require(metric["id"] == gate["metric"] == accepted["metric"], "metric identity/order")
        source = resource_values if metric["source"] == "resources" else inputs[metric["source"]]
        values = public_values(source, metric["publicField"])
        require(values == metric["samples"], "raw sample derivation: " + metric["id"])
        actual, passed = evaluate(values, gate, metric["unit"])
        ordered = sorted(values)
        calculated = {"count": len(values), "min": min(values), "max": max(values), "mean": statistics.mean(values),
                      "median": statistics.median(values), "populationSD": statistics.pstdev(values),
                      "p95NearestRank": ordered[math.ceil(.95 * len(values)) - 1]}
        require(all(math.isclose(calculated[key], expected, rel_tol=1e-12, abs_tol=1e-12) for key, expected in metric["statistics"].items()), "recomputed statistics")
        require(actual == gate["baselineStatistic"] == accepted["actual"] and passed and accepted["passed"] is True, "recomputed gate result")
        resolution = Decimal(str(gate["roundingResolution"]))
        outward = (Decimal(str(actual)) / resolution).to_integral_value(rounding=ROUND_FLOOR if gate["comparison"] == ">=" else ROUND_CEILING) * resolution
        require(outward == Decimal(str(gate["threshold"])), "outward threshold rounding")
        require(all(accepted[key] == gate[key] for key in ["unit", "sampleCount", "rank", "statistic", "threshold", "comparison"]), "comparator fields")
        results.append({"metric": metric["id"], "source": method["inputReceipts"][metric["source"]],
                        "publicField": metric["publicField"], "samples": values, "statistics": calculated,
                        "unit": metric["unit"], "actual": actual, "threshold": gate["threshold"], "comparison": gate["comparison"], "passed": passed})
    guards = {}
    first = gates["gates"][0]
    for name, values, unit in [
        ("missing", [], first["unit"]), ("wrong-count", [0], first["unit"]),
        ("nonfinite", [float("nan")] * 10, first["unit"]), ("negative", [-1] * 10, first["unit"]),
        ("wrong-unit", [0] * 10, "bytes"),
    ]:
        try:
            evaluate(values, first, unit)
        except ValueError:
            guards[name] = True
        else:
            raise ValueError("numeric guard accepted " + name)
    guards["upper-equality"] = evaluate([first["threshold"]] * 10, first, first["unit"])[1]
    guards["upper-violation"] = not evaluate([first["threshold"] + 1] * 10, first, first["unit"])[1]
    lower = next(gate for gate in gates["gates"] if gate["comparison"] == ">=")
    guards["lower-equality"] = evaluate([lower["threshold"]] * 5, lower, lower["unit"])[1]
    guards["lower-violation"] = not evaluate([0] * 5, lower, lower["unit"])[1]
    require(all(guards.values()), "numeric guard behavior")
    status = manifests["specs/evidence/rust-m0r1-parent-status/audit.json.gz"]
    corpus_path = "specs/rust-epic1-unchanged-plugin-corpus.json"
    corpus_raw = git(SNAPSHOT, corpus_path)
    require(corpus_raw is not None, "immutable unchanged corpus manifest")
    corpus_hash = sha(corpus_raw)
    binding({"path": corpus_path, "sha256": corpus_hash, "commit": SNAPSHOT}, "immutable unchanged package manifest")
    special = {"unchangedPlugins": document(corpus_path, corpus_hash, SNAPSHOT),
               "workerdVersions": status["workerdVersions"]}
    for item in walk(special):
        binding(item, "unchanged plugins / Workerd / actual binary")
    workerd = {key: document(item["path"], item["sha256"]) for key, item in status["workerdVersions"].items() if isinstance(item, dict) and "path" in item}
    binary_record = workerd["verifiedCliCandidate"]["binary"]
    binding(binary_record, "actual accepted repaired Linux ARM64 executable")
    _, binary_bytes = retained(binary_record["path"], binary_record["sha256"])
    require(binary_bytes[:4] == b"\x7fELF" and binary_bytes[4] == 2 and binary_bytes[5] == 1,
            "actual executable ELF64 little-endian identity")
    require(int.from_bytes(binary_bytes[18:20], "little") == 183, "actual executable AArch64 machine")
    plugin_observations = []
    current_plugins = special["unchangedPlugins"]["nextV2Reference"]
    for name in ["direnvLatestAttempt", "magicContextLatestAttempt", "aftLatestAttempt", "publishedRuntimeEvidence"]:
        path = current_plugins[name]
        raw = git(SNAPSHOT, path)
        require(raw is not None, "immutable unchanged plugin receipt: " + path)
        expected = sha(raw)
        binding({"path": path, "sha256": expected, "commit": SNAPSHOT}, "actual unchanged plugin observation")
        observation = document(path, expected, SNAPSHOT)
        plugin_observations.append({"case": name, "path": path, "sha256": expected, "observation": observation})
    for item, context in requested:
        verify_binding(item, context)
    return {"schema_version": 1, "task": "M0.65.r02", "story": "1-172", "requirements": ["AU02", "AU04"],
            "status": "verified-retained-reference-reproducibility", "snapshot171": SNAPSHOT,
            "rootBindings": ROOTS, "explicitSourcePins": SOURCE_PINS,
            "verifiedReferences": list(verified.values()), "externalIdentities": external,
            "acceptedNestedMetadata": nested_metadata,
            "groupRepresentatives": representatives, "numeric": {"total": 23, "passed": 23, "metrics": results, "guards": guards,
                "freshness": "Exact accepted input hashes, controlled profile/revision, monotonic procfs order and frozen cohorts; no wall-clock expiry or future Rust measurement invented.",
                "resourceRawStatus": {"passed": raw_resources["passed"], "observation_status": raw_resources["observation_status"],
                    "scope": "Accepted derived bracketed CPU/RSS observations; original pending aggregate flag is preserved, not promoted."},
                "profile": gates["profile"], "limits": method["limitations"], "rustCandidateMeasured": False},
            "specialObservations": {**special, "unchangedPluginActualReceipts": plugin_observations, "workerdRetainedOutcomes": workerd,
                "actualBinaryVerification": {**binary_record, "elfClass": "ELF64", "endianness": "little", "machine": "AArch64",
                    "scope": "Retained repaired candidate executable bytes verified; immutable Original Workerd startup failure remains separate."}},
            "limits": ["No new Original or application executions.", "Historical source/observation scopes remain distinct from current reference and repaired candidates.",
                       "External transient execution identities are not claimed retained artifacts.", "1-171 is the immutable status-only snapshot; M0.37 completeness and final1-173 acceptance remain separate."]}


if __name__ == "__main__":
    try:
        output = main()
    except (OSError, ValueError, KeyError, IndexError, TypeError, subprocess.CalledProcessError) as error:
        print("reference reproducibility failed: " + str(error), file=sys.stderr)
        sys.exit(1)
    print(json.dumps(output, ensure_ascii=False, separators=(",", ":"), allow_nan=False))
