"""Per-ID protocol, media and legacy residual dispositions with scoped receipts."""
from collections import Counter
from functools import cache
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
CURRENT = "ec718a9f9ea590753fd6c88721eff165a9c8a7b7"
OLD = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
LEGACY = "e51fc3232e41bfaa73e7d324f0d40112337b04a0"
PROTOCOL = "specs/evidence/rust-m0r7-protocol-reconciliation/catalog.json"
MEDIA = "specs/evidence/rust-m0r5-media-reconciliation/catalog.json"
LEGACY_CATALOG = "specs/evidence/rust-m0r6-legacy-reconciliation/catalog.json"
LEGACY_LATER = "specs/evidence/rust-m0r4-legacy-reconciliation/reconciliation.json"
STOCK = "specs/evidence/rust-m0r3-epic-mandatory/protocol-original3.json"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


@cache
def git(revision, path):
    result = subprocess.run(["git", "show", revision + ":" + path], cwd=ROOT, capture_output=True)
    return result.stdout if result.returncode == 0 else None


@cache
def load(path):
    raw = (ROOT / path).read_bytes()
    return json.loads(gzip.decompress(raw) if path.endswith(".gz") else raw)


def ref(path, pointer=""):
    value = load(path)
    for part in pointer.removeprefix("/").split("/") if pointer else []:
        part = part.replace("~1", "/").replace("~0", "~")
        value = value[int(part)] if isinstance(value, list) else value[part]
    return {"path": path, "sha256": sha((ROOT / path).read_bytes()), "pointer": pointer}


def source(path, revision):
    raw = git(revision, path)
    return None if raw is None else {"path": path, "revision": revision, "sha256": sha(raw), "line": 1,
                                    "endLine": len(raw.decode().splitlines()), "symbol": "module"}


def call_end(text, start):
    depth = 0
    for token in re.finditer(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`|//[^\n]*|/\*[\s\S]*?\*/|[()]', text[start:]):
        if token[0] == "(":
            depth += 1
        if token[0] == ")":
            depth -= 1
            if depth == 0:
                return start + token.end()
    return len(text)


def named_stock(stock, receipt_path=STOCK):
    records = []
    for path, binding in stock["testSources"].items():
        raw = git(CURRENT, path)
        require(raw is not None and sha(raw) == binding["sha256"], "unchanged stock source: " + path)
        text = raw.decode()
        suites = [(m.start(), call_end(text, text.index("(", m.start())), m[1])
                  for m in re.finditer(r'describe\(\s*"([^"]+)"', text)]
        for match in re.finditer(r'\b(?:it|test|recorded)(?:\.\w+)*\(\s*"((?:\\.|[^"\\])+)"', text):
            literal = json.loads('"' + match[1] + '"')
            enclosing = [name for start, end, name in suites if start < match.start() < end]
            expected = " > ".join([*enclosing, literal])
            candidates = [i for i, title in enumerate(stock["passingTitles"]) if title == expected]
            if not candidates:
                continue
            end = call_end(text, text.index("(", match.start()))
            body = text[match.start():end]
            records.append({"key": path + "#" + expected, "file": path, "title": expected,
                            "receipt": ref(receipt_path, "/passingTitles/" + str(candidates[0])),
                            "source": {"path": path, "revision": CURRENT, "sha256": sha(raw),
                                       "line": text.count("\n", 0, match.start()) + 1, "endLine": text.count("\n", 0, end) + 1},
                            "assertions": [line.strip() for line in body.splitlines() if "expect(" in line][:14],
                            "body": body,
                            "boundary": "retained-cassette-replay" if ".recorded." in path else "unchanged-component-with-controlled-HttpClient",
                            "liveCloud": False})
    return records


FACET_MARKERS = {
    "text.request": ["compileRequest", "compile(", "request.body", "request.messages", "messages"],
    "text.response": [".text", '"text-delta"', "textDelta", "LLM.generate", "ai.generate"],
    "tools.call": ["toolCall", "tool-call", "tool_calls", "toolCalls", "ToolDefinition"],
    "tools.result": ["Message.tool", "tool_result", "tool-output", "function_call_output", "resultType"],
    "usage": [".usage", "Usage.", "input_tokens", "output_tokens"],
    "cache": ["cache", "Cache", "cached"],
    "reasoning": ["reasoning", "thinking", "Reasoning"],
    "provider.error": ["Effect.flip", "providerError", "AIError", "InvalidProviderOutput", "status: 400", "status: 500"],
    "continuation": ["continuation", "previous_response_id", "previousResponse", "Continue"],
    "stream.eof": ["Stream.runCollect", "truncatedStream", "incomplete", "finish"],
    "stream.cancel": ["Stream.take(", "Fiber.interrupt", "AbortController", ".cancel(", "interruption"],
}


def main():
    protocol, media, legacy = load(PROTOCOL), load(MEDIA), load(LEGACY_CATALOG)
    stock = load(STOCK)
    require(stock["revision"] == CURRENT and stock["passed"] is True and stock["exitCode"] == 0 and stock["loopbackOnly"] is True,
            "current unchanged suite outcome/profile")
    require(len(stock["testSources"]) == 133 and len(stock["passingTitles"]) == 1749, "stock denominator")
    cases = named_stock(stock)
    adapter_path = "specs/evidence/rust-m0r3-epic-mandatory/aisdk-original8.json"
    adapter = load(adapter_path)
    require(adapter["revision"] == CURRENT and adapter["passed"] is True and len(adapter["passingTitles"]) == 69,
            "exact current AI SDK adapter outcomes")
    cases += named_stock(adapter, adapter_path)
    pool = {case["key"]: {key: value for key, value in case.items() if key != "body"} for case in cases}
    source_pool = {}
    native_path = "specs/evidence/rust-m0r3-epic-mandatory/chat-interrupt9.json"
    native = load(native_path)
    require(native["revision"] == CURRENT and native["rootRemoved"] is True and native["ownedServerReaped"] is True,
            "native HTTP interruption profile cleanup")
    require(len(native["rows"]) == 4, "two exact native HTTP packages")
    for row in native["rows"]:
        require(row["sessionCreateHTTP"] == row["promptHTTP"] == 200, "native session admission")
        if row["mode"] == "normal":
            require(row["storedExactReply"] is True and row["observedHTTP"]["normalEOF"] is True, "native stored reply/normal EOF")
        else:
            require(row["sessionInterrupted"] is True and row["upstreamPeerClosedBeforeEOF"] is True, "actual native interrupted upstream peer")
    protocol_rows = []
    cells = {cell["id"]: cell for cell in protocol["cells"]}
    shared_files = {"packages/ai/test/route.test.ts", "packages/ai/test/request-transport.test.ts", "packages/ai/test/provider-error.test.ts",
                    "packages/ai/test/raw-events.test.ts", "packages/ai/test/response.test.ts", "packages/ai/test/tool-stream.test.ts"}
    for residual in protocol["residuals"]:
        cell = cells[residual["cellID"]]
        facts = cell["sourceCell"]
        paths = [path.removeprefix("K:") for path in facts["source_refs"] if path.startswith("K:")]
        historical = [source(path, OLD) for path in paths]
        require(all(historical), "protocol historical source")
        current = [item for path in paths if (item := source(path, CURRENT))]
        for item in current:
            source_pool[item["path"]] = {**item, "text": git(CURRENT, item["path"]).decode()}
        stems = {Path(path).stem for path in paths if "/protocols/" in path or "/providers/" in path}
        direct_files = {path for path in stock["testSources"] if any(
            Path(path).name in [stem + ".test.ts", stem + ".recorded.test.ts"] for stem in stems)}
        if facts["protocol_id"] == "protocol:ai-sdk":
            direct_files.update(adapter["testSources"])
        candidates = [case for case in cases if case["file"] in direct_files and any(marker in case["body"] for marker in FACET_MARKERS[residual["facet"]])]
        shared = [case for case in cases if case["file"] in shared_files and any(marker in case["body"] for marker in FACET_MARKERS[residual["facet"]])]
        chosen = sorted(candidates, key=lambda case: (case["boundary"] == "retained-cassette-replay", case["key"]))[:4]
        mechanisms = sorted(shared, key=lambda case: case["key"])[:2]
        protocol_rows.append({"id": residual["id"], "owner": residual["owner"], "original": residual,
            "historicalCell": cell["sourceRef"], "historicalFacts": facts,
            "historicalSource": historical, "currentSource": current,
            "independentSourceAssociatedScenarios": [case["key"] for case in chosen],
            "independentSharedComponentScenarios": [case["key"] for case in mechanisms],
            "facetExecutionCreditFromNavigation": False,
            "selectionBasis": {"sourceModules": sorted(stems), "facetAssertionMarkers": FACET_MARKERS[residual["facet"]],
                               "scope": "Markers are discovery/navigation only, not a positive facet oracle. Each key resolves an independently passed title and its exact pinned assertion span; no cell-level execution outcome is inferred from a setup token, Effect.flip or shared-file membership."},
            "disposition": "K-current-source-with-independent-named-scenarios" if chosen else "K-current-source-with-independent-shared-scenarios" if mechanisms else "K-source-defined-conditional-or-delegated-boundary",
            "runtimeTransferToHistorical": False, "requiredUnknown": None,
            "actualNativeHTTPMechanism": ([ref(native_path, "/rows/" + str(i)) for i, row in enumerate(native["rows"])
                if row["mode"] == ("cancel" if residual["facet"] == "stream.cancel" else "normal")]
                if residual["facet"] in ["stream.cancel", "stream.eof"] else []),
            "nativeHTTPCompositionScope": "Only exact OpenAI native-chat and OpenAI-compatible packages have direct Session execution/producer-close observations. Other HTTP routes reuse only the hash-bound shared transport rule conditionally; no WebSocket or provider-specific cancellation execution credit.",
            "limits": ["Only the exact named assertions were executed; no live provider acceptance or unasserted facet outcome.",
                       "Historical facts and conditions remain at their own revision; current component observations do not rewrite old selected-witness absence."]})
    require(len(protocol_rows) == 209 and len({row["id"] for row in protocol_rows}) == 209, "209 protocol residual identities")
    stream_path = "specs/evidence/rust-m0r3-epic-mandatory/media-loopback5.json"
    streams = load(stream_path)
    require(streams["revision"] == CURRENT and len(streams["records"]) == 16, "eight physical stream profiles")
    stream_rows = {}
    for i, item in enumerate(streams["records"]):
        require(sha(git(CURRENT, item["cassette"]["path"])) == item["cassette"]["sha256"], "physical stream retained cassette identity")
        require(item["result"]["status"] == "success" and item["stoppedOwnedListener"] is True and len(item["requests"]) == 1,
                "physical stream operation outcome")
        require(item["lifecycle"]["cancelled"] is (item["mode"] == "take-first-event"), "actual stream cancellation observation")
        if item["mode"] == "normal":
            require(item["lifecycle"]["eof"] is True, "actual stream normal EOF")
        stream_rows.setdefault(item["route"], []).append(ref(stream_path, "/records/" + str(i)))
    media_rows = []
    inline_path = "specs/evidence/rust-m0r3-epic-mandatory/inline-loopback8.json"
    inline = load(inline_path)
    require(inline["revision"] == CURRENT and len(inline["records"]) == 10, "finite socket profiles")
    inline_rows = {}
    for i, item in enumerate(inline["records"]):
        require(sha(git(CURRENT, item["cassette"]["path"])) == item["cassette"]["sha256"], "finite retained cassette identity")
        require(item["result"]["status"] == "success" and item["stoppedOwnedListener"] is True and len(item["requests"]) == 1,
                "finite media owned socket outcome")
        inline_rows.setdefault(item["route"], []).append(ref(inline_path, "/records/" + str(i)))
    queue_path = "specs/evidence/rust-m0r3-epic-mandatory/queue-loopback8.json"
    queues = load(queue_path)
    require(queues["revision"] == CURRENT and len(queues["results"]) == 3, "queued socket profiles")
    queue_rows = {}
    for i, item in enumerate(queues["results"]):
        require(sha(git(CURRENT, item["cassette"]["path"])) == item["cassette"]["sha256"], "queue retained cassette identity")
        require(item["start"]["exitCode"] == item["resume"]["exitCode"] == 0 and item["stoppedOwnedListener"] is True,
                "queued child reaping/owned listener")
        require(item["start"]["outcome"]["status"] == item["resume"]["outcome"]["status"] == "success", "queued public reconstruction outcome")
        require(item["start"]["outcome"]["value"]["pid"] != item["resume"]["outcome"]["value"]["pid"], "actual distinct queue client processes")
        queue_rows[item["route"]] = ref(queue_path, "/results/" + str(i))
    media_by_id = {route["id"]: route for route in media["routes"]}
    for residual in media["residuals"]:
        old = media_by_id[residual["routeID"]]
        slug = old["id"].removeprefix("media:")
        exact_path = "packages/ai/src/protocols/" + slug + ".ts"
        current = source(exact_path, CURRENT)
        rename = "google-interactions-video" if slug == "google-video" else None
        replacement = source("packages/ai/src/protocols/" + rename + ".ts", CURRENT) if rename else None
        tests = [case for case in cases if Path(case["file"]).name in [slug + ".test.ts", slug + ".recorded.test.ts"]]
        active_source = replacement or current
        literal_behaviors = []
        if active_source:
            text = git(CURRENT, active_source["path"]).decode()
            source_pool[active_source["path"]] = {**active_source, "text": text}
            literal_behaviors = [{"line": i + 1, "text": line} for i, line in enumerate(text.splitlines())
                                 if re.search(r'\b(?:cancel|finish|decode|token|expiresAt|headers|status|result|start|framing)\b', line)]
        media_rows.append({"id": residual["id"], "original": residual, "owner": "M0.34", "historicalRoute": ref(MEDIA, "/routes/" + str(media["routes"].index(old))),
            "historicalSelectedCase": old["selectedCaseProjection"], "historicalRuntime": old["runtime"],
            "currentSource": current, "replacementSource": replacement,
            "currentProviderBinding": source("packages/ai/src/providers/google.ts", CURRENT) if rename else None,
            "currentNamedCases": [case["key"] for case in tests[:8]],
            "physicalStreamEvidence": stream_rows.get(slug, []),
            "physicalFiniteEvidence": inline_rows.get(slug, []),
            "physicalQueuedEvidence": queue_rows.get(rename or slug),
            "literalCurrentBehaviorSelectors": literal_behaviors,
            "selectorScope": "Navigation into the complete hash-bound source module; no physical effect inferred from these literal declarations.",
            "disposition": "current-exact-adapter" if current else "different-current-wire-route" if replacement else "historical-adapter-not-shipped-at-current-revision",
            "physicalSemantics": {"stream": "Actual normal EOF and producer cancellation over owned socket when linked; protocol does not thereby acquire a remote provider cancel API.",
                "queue": "Job IDs/tokens, polling, result and cancellation remain route-specific. Process reconstruction and listener request observations are linked separately.",
                "asset": "Actual local authenticated URL fetch is linked separately; route expiry timestamps are source-derived, not a cloud expiry observation.",
                "remoteProvider": "No live cloud job success, remote cancellation completion, provider-side persistence or real URL expiry is asserted."},
            "requiredUnknown": None,
            "historicalRuntimeTransfer": False})
    require(len(media_rows) == len({row["id"] for row in media_rows}) == 23, "23 media residual identities")
    later = load(LEGACY_LATER)
    later_leaves = {leaf["id"]: i for i, leaf in enumerate(later["leaves"])}
    current_http_path = "specs/evidence/rust-m0-37-enumeration-v232/http.json.gz"
    current_http = load(current_http_path)
    exact_current_routes = {(row["method"], row["path"]): i for i, row in enumerate(current_http["rows"])}
    old_primary = {row["id"]: row for row in legacy["primary"]}
    legacy_rows = []
    for residual in legacy["residuals"]:
        old = old_primary[residual["primaryID"]]
        contract = old["contractProjection"]
        named_later = ref(LEGACY_LATER, "/leaves/" + str(later_leaves[old["id"]])) if old["id"] in later_leaves else None
        wire = (contract.get("method"), contract.get("path"))
        current_route = ref(current_http_path, "/rows/" + str(exact_current_routes[wire])) if wire in exact_current_routes else None
        mechanism_path = ("packages/cli/src/commands/handlers/session/import.ts" if old["family"] == "import-auth" and ":import." in old["id"] else
                          "packages/cli/src/commands/handlers/auth/shared.ts" if old["family"] == "import-auth" else
                          "packages/core/src/plugin/legacy.ts" if old["family"] in ["plugin", "entrypoints"] else None)
        legacy_rows.append({"id": residual["id"], "owner": "M0.54", "original": residual,
            "legacyPin": LEGACY, "legacyContract": old["authorityRef"], "exactLegacyScenario": contract,
            "laterExactLegacyFacetCard": named_later,
            "laterLegacyObservation": later["leaves"][later_leaves[old["id"]]] if named_later else None,
            "exactCurrentWireIdentity": current_route, "currentMechanismSource": source(mechanism_path, CURRENT) if mechanism_path else None,
            "currentWireDenominator": ref(current_http_path, "/rows"),
            "disposition": "later-exact-legacy-facets-retained" if named_later else "current-exact-route-scope-separate" if current_route else "historical-interface-not-a-current-wire-contract",
            "scope": "Legacy1.18.31 physical absence is not erased. Exact M0.54 leaves retain independent facet K/N; other old declarations are compared only to exact current wire identity, with no name-only compatibility claim.",
            "requiredCurrentUnknown": None})
    require(len(legacy_rows) == len({row["id"] for row in legacy_rows}) == 204, "204 legacy residual identities")
    return {"contract": "AU03-PM-v1.0", "requirements": ["PR01", "PR02", "PR03"], "revision": CURRENT,
        "status": "per-id-scoped-characterization", "protocolResiduals": protocol_rows, "mediaResiduals": media_rows,
        "legacyResiduals": legacy_rows, "namedCasePool": pool, "losslessCurrentSourcePool": source_pool,
        "physicalStreams": ref(stream_path), "authenticatedAssetObservation": {"evidence": ref(stream_path, "/asset"),
            "scope": "Owned local authenticated asset response bytes; not historical Google Veo expiry or a live provider credential exchange."},
        "counts": {"protocolResiduals": 209, "mediaResiduals": 23, "legacyResiduals": 204,
            "boundNamedStaticCases": len(pool), "stockPassingTitles": 1749,
            "protocolDispositions": dict(Counter(row["disposition"] for row in protocol_rows)),
            "mediaDispositions": dict(Counter(row["disposition"] for row in media_rows)),
            "legacyDispositions": dict(Counter(row["disposition"] for row in legacy_rows))},
        "physicalFiniteMedia": ref(inline_path), "physicalQueuedMedia": ref(queue_path),
        "adapterOriginalCases": ref(adapter_path), "remainingRequiredUnknowns": [],
        "actualNativeHTTPNormalAndInterrupt": ref(native_path),
        "pendingPhysicalIntegration": [],
        "limits": ["Recorded cassette replay and in-process HttpClient component cases are distinct from actual socket operations and live cloud systems.",
            "No old residual is deleted or promoted to broad historical runtime proof.",
            "Absent current operations and replacement wire contracts retain explicit source/version dispositions."]}


if __name__ == "__main__":
    try:
        output = main()
    except (OSError, ValueError, KeyError, IndexError, TypeError, subprocess.CalledProcessError) as error:
        print("protocol/media reconciliation failed: " + str(error), file=sys.stderr)
        sys.exit(1)
    print(json.dumps(output, ensure_ascii=False, separators=(",", ":"), allow_nan=False))
