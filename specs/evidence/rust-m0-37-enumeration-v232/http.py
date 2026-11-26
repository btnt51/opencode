"""Enumerate exact historical/current HTTP identities and bounded evidence scopes."""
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
CORPUS = "a4bdf6583a49a2e213a241e9f8d7e075ffe45ad3"
OLD = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
CURRENT = "ec718a9f9ea590753fd6c88721eff165a9c8a7b7"
BASE = "specs/evidence/rust-m0r2-plugin-success/"
CARDS = BASE + "http-complete-v232/public-cases.json"
RUN = BASE + "http-complete-v232/runtime31/result.json"
SUCCESS = BASE + "current-public-v232/success-map.json.gz"
EFFECTS = "specs/evidence/rust-m0r4-plugin-effects/current-public-v232/map.json.gz"
ERRORS = "specs/evidence/rust-m0r3-plugin-rejections/current-public-v232/map.json.gz"
RECONCILIATION = "specs/evidence/rust-m0r4-http-reconciliation/catalog.json"
EXCEPTIONS = {"event.subscribe", "pty.connect", "experimental.persistentPty.connect",
              "experimental.session.log", "experimental.mcp.client", "experimental.generate.textLegacy"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value):
    return hashlib.sha256(value).hexdigest()


@cache
def git(revision, path):
    return subprocess.check_output(["git", "show", revision + ":" + path], cwd=ROOT)


@cache
def load(path):
    raw = (ROOT / path).read_bytes()
    return json.loads(gzip.decompress(raw) if path.endswith(".gz") else raw)


def resolve(value, pointer):
    for token in pointer.removeprefix("/").split("/") if pointer else []:
        token = token.replace("~1", "/").replace("~0", "~")
        value = value[int(token)] if isinstance(value, list) else value[token]
    return value


def ref(path, pointer=""):
    resolve(load(path), pointer)
    return {"path": path, "pointer": pointer, "sha256": digest((ROOT / path).read_bytes())}


def escape(value):
    return value.replace("~", "~0").replace("/", "~1")


def route(value):
    return re.sub(r":([A-Za-z0-9_]+)", r"{\1}", value)


def span(path, text, start, end, symbol):
    return {"path": path, "revision": CURRENT, "sha256": digest(text.encode()),
            "symbol": symbol, "line": text.count("\n", 0, start) + 1,
            "endLine": text.count("\n", 0, end) + 1,
            "excerpt": text[start:end]}


def call_end(text, opening):
    # Tokenize quoted literals/comments before counting call parentheses. Template
    # contents stay opaque: their interpolation cannot close the surrounding call.
    tokens = re.finditer(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`|//[^\n]*|/\*[\s\S]*?\*/|[()]', text[opening:])
    depth = 0
    for token in tokens:
        if token[0] == "(":
            depth += 1
        if token[0] == ")":
            depth -= 1
            if depth == 0:
                return opening + token.end()
    raise ValueError("unterminated source call")


@cache
def current_sources():
    paths = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", CURRENT,
                                    "packages/protocol/src/groups", "packages/server/src/handlers",
                                    "packages/core/src"], cwd=ROOT).decode().splitlines()
    texts = {path: git(CURRENT, path).decode() for path in paths if path.endswith(".ts")
             and not path.startswith("packages/core/")}
    endpoints, handlers = {}, {}
    for path, text in texts.items():
        constants = dict(re.findall(r'const\s+(\w+)\s*=\s*"([^"]+)"', text))
        for match in re.finditer(r'HttpApiEndpoint\.(get|post|put|patch|delete)\(\s*"([^"]+)",\s*("[^"]+"|`[^`]+`|\w+)', text):
            value = match[3]
            template = value[1:-1] if value[0] in '"`' else constants[value]
            template = re.sub(r'\$\{(\w+)\}', lambda item: constants[item[1]], template)
            key = (match[1].upper(), route(template))
            require(key not in endpoints, "duplicate protocol route")
            end = call_end(text, text.index("(", match.start()))
            endpoints[key] = (match[2], span(path, text, match.start(), end, match[2]))
        for match in re.finditer(r'\.handle(?:Raw)?\(\s*"([^"]+)"', text):
            end = call_end(text, text.index("(", match.start()))
            handlers.setdefault(match[1], []).append(span(path, text, match.start(), end, match[1]))
    return set(paths), texts, endpoints, handlers


def source_contract(method, path):
    paths, texts, endpoints, handlers = current_sources()
    require((method, path) in endpoints, "missing protocol source: " + path)
    symbol, endpoint = endpoints[(method, path)]
    require(len(handlers.get(symbol, [])) == 1, "missing/ambiguous handler: " + symbol)
    handler = handlers[symbol][0]
    text = texts[handler["path"]]
    # Include local named handlers shared by aliases, with their owning module
    # context. This preserves helper error mappings and scope-finalizer setup.
    handler_module = {"path": handler["path"], "revision": CURRENT, "sha256": digest(text.encode()),
                      "symbol": "handler-module-and-local-helpers", "line": 1, "endLine": len(text.splitlines())}
    helpers = []
    alias = re.search(r'\.handle(?:Raw)?\("[^"]+",\s*(\w+)\s*\)$', handler["excerpt"])
    if alias:
        definition = re.search(r'const\s+' + re.escape(alias[1]) + r'\s*=\s*', text)
        if definition:
            opening = text.find("(", definition.end())
            end = call_end(text, opening)
            # Effect.fn("name")(body) has a second application carrying behavior.
            following = re.match(r'\s*\(', text[end:])
            if following:
                end = call_end(text, end + following.end() - 1)
            helpers.append(span(handler["path"], text, definition.start(), end, alias[1]))
    relevant = handler["excerpt"] + "\n" + "\n".join(helper["excerpt"] for helper in helpers)
    bindings = re.findall(r'const\s+(\w+)\s*=\s*yield\*\s+(\w+)\.Service', text)
    delegates = []
    for imported, module in re.findall(r'import\s+(?:type\s+)?\{([^}]+)\}\s+from\s+"(@opencode/core/[^\"]+)"', text):
        names = [name.strip() for name in imported.split(",")]
        for name in names:
            if not re.search(r'\b' + re.escape(name) + r'\b', relevant) and not any(
                module_name == name and re.search(r'\b' + re.escape(variable) + r'\b', relevant)
                for variable, module_name in bindings
            ):
                continue
            stem = "packages/core/src/" + module.removeprefix("@opencode/core/")
            resolved = next((candidate for candidate in [stem + ".ts", stem + "/index.ts"] if candidate in paths), None)
            if resolved:
                source = git(CURRENT, resolved)
                delegates.append({"path": resolved, "revision": CURRENT, "sha256": digest(source),
                                  "symbol": name + ".Service/module", "line": 1,
                                  "endLine": len(source.decode().splitlines()),
                                  "scope": "Imported service implementation and declarations; actual receiver/call is recorded in handler span. No inferred runtime observation."})
    return {"endpoint": endpoint, "handler": handler, "handlerModule": handler_module,
            "localHelpers": helpers, "serviceModules": delegates}


def main():
    behavior = json.loads(git(CORPUS, "rust/baseline.behavior.json"))
    historical_http = json.loads(git(CORPUS, "rust/baseline.http.json"))
    old_features = [f for f in behavior["features"] if f["family"] == "http"]
    old_catalog = load(RECONCILIATION)
    require(old_catalog["baseline"] == OLD and len(old_catalog["operations"]) == 136, "old reconciliation identity/count")
    openapi_bytes = git(CURRENT, "packages/protocol/openapi.json")
    openapi = json.loads(openapi_bytes)
    operations = [(verb.upper(), path, op) for path, methods in openapi["paths"].items()
                  for verb, op in methods.items() if isinstance(op, dict) and "operationId" in op]
    require(len(operations) == 173 and len({op["operationId"] for _, _, op in operations}) == 173, "current operation identities")
    current_by_route = {(method, path): op for method, path, op in operations}
    require(len(current_by_route) == 173 and len(old_features) == 136, "route counts")
    cards, runtime = load(CARDS), load(RUN)
    require(cards["revision"] == CURRENT and cards["openapiSha256"] == digest(openapi_bytes), "card revision/hash")
    require(runtime["baseline"] == CURRENT and runtime["status"] == "passed", "wire receipt revision/status")
    card_index = {c["operationId"]: (i, c) for i, c in enumerate(cards["cases"])}
    require(len(card_index) == len(cards["cases"]) == 167, "public card identities")
    require({op["operationId"] for _, _, op in operations} - card_index.keys() == EXCEPTIONS, "six exceptional identities")
    maps = {path: {row["id"]: (i, row) for i, row in enumerate(load(path)["rows"])}
            for path in [SUCCESS, EFFECTS, ERRORS]}
    joins = []
    for feature in old_features:
        signature = json.loads(feature["signatures"][0])
        method, path = signature["method"], route(signature["path"])
        matches = [(i, row) for i, row in enumerate(old_catalog["operations"])
                   if row["source"]["path"] == feature["source"]["path"]
                   and row["source"]["line"] == feature["source"]["line"]
                   and row["method"] == method and row["path"] == path]
        require(len(matches) == 1, "exact old source/line/route join: " + feature["id"])
        index, old_row = matches[0]
        source = git(OLD, feature["source"]["path"])
        require(digest(source) == old_row["source"]["sha256"], "old source digest")
        require(subprocess.check_output(["git", "show", feature["source"]["blob"]], cwd=ROOT) == source, "old declaration blob")
        source_line = source.decode().splitlines()[feature["source"]["line"] - 1]
        require(signature["source"] == {"path": feature["source"]["path"], "line": feature["source"]["line"]}, "signature source identity")
        require((method, path) in current_by_route, "current exact method/path missing")
        current = current_by_route[(method, path)]
        kind = "line-only-exact-source-route" if "#line-" in feature["id"] else (
            "stable-operation-method-path" if signature["operation_id"] == current["operationId"] else "renamed-operation-exact-method-path")
        facets = [{"id": feature["id"] + "#" + item["field"], "pointer": "/unresolved/" + str(i), **item}
                  for i, item in enumerate(behavior["unresolved"]) if item["feature_id"] == feature["id"]]
        require(len(facets) == 5, "historical HTTP facet slots")
        joins.append({"historicalFeatureID": feature["id"], "historicalOperationID": signature["operation_id"],
                      "historicalOpenAPIOperationID": old_row["openapiID"],
                      "sourceIDComparison": "stable" if signature["operation_id"] == current["operationId"] else "renamed",
                      "openAPIIDComparison": "stable" if old_row["openapiID"] == current["operationId"] else "renamed",
                      "currentOperationID": current["operationId"], "method": method, "path": path, "join": kind,
                      "oldSource": {**feature["source"], "revision": OLD, "lineText": source_line},
                      "oldReconciliation": ref(RECONCILIATION, "/operations/" + str(index)),
                      "owner": feature["owner"], "historicalScenario": feature["scenario"],
                      "historicalFacets": facets, "historicalRuntimeTransfer": False})
    counts = dict(Counter(row["join"] for row in joins))
    require(len(joins) == 136 and len({(row["method"], row["path"]) for row in joins}) == 136,
            "historical/current exact route partition")
    audit_routes = {(r["method"], r["path"]) for key in ["matched", "openapi_only"] for r in historical_http[key]}
    require(audit_routes == {(row["method"], row["path"]) for row in joins}, "historical audit route identities")
    rows = []
    for method, path, operation in sorted(operations, key=lambda row: row[2]["operationId"]):
        name = operation["operationId"]
        owner = {"team": "HTTP public-contract owner", "domain": name.split(".")[0], "target": "rust_bridge", "stage": "M0.37"}
        contract = {"revision": CURRENT, "path": "packages/protocol/openapi.json", "sha256": digest(openapi_bytes),
                    "pointer": "/paths/" + escape(path) + "/" + method.lower()}
        source = source_contract(method, path)
        facets = {facet: {"K": [contract], "N": [], "requiredGap": None} for facet in ["success", "errors", "ordering", "side_effects", "lifecycle"]}
        scenario = {"id": "http-v232:" + name, "description": method + " " + path,
                    "boundary": "Exact public HTTP identity; SDK/wire fixtures and backend behavior remain separate."}
        if name in card_index:
            card_number, card = card_index[name]
            require(card["verb"] == method, "card method mismatch")
            sdk_path = card["sdkPath"]
            requests = [(i, request) for i, request in enumerate(runtime["requests"]) if request["id"] == sdk_path]
            require(len(requests) == 1 and sdk_path in runtime["results"], "actual wire/result identity")
            request_number, request = requests[0]
            require(request["verb"] == method and request["path"] == card["path"], "actual request method/path")
            scenario["input"] = card["input"]
            scenario["expectedStatus"] = card["status"]
            scenario["expectedResponse"] = card["response"]
            facets["success"]["K"].append(ref(CARDS, "/cases/" + str(card_number)))
            facets["success"]["N"] = [ref(RUN, "/requests/" + str(request_number)), ref(RUN, "/results/" + escape(sdk_path))]
            facets["success"]["scope"] = "Actual loaded TUI SDK wire request and fixture result only; no backend effect proof."
            sdk_path = card["sdkPath"]
        else:
            sdk_path = name
            scenario["description"] += "; stream/transport/compatibility boundary requires its own applicable witness"
        related = []
        for map_path in maps:
            key = "tui.client." + sdk_path
            if key in maps[map_path]:
                index, record = maps[map_path][key]
                related.append({"kind": "independent-client-boundary", "evidence": ref(map_path, "/rows/" + str(index)),
                                "scope": record.get("scope", record.get("claim", record.get("limits"))),
                                "httpBackendTransfer": False})
                # Exact client receipts establish only their stated client boundary.
                if map_path == ERRORS:
                    facets["errors"]["K"].append(ref(map_path, "/rows/" + str(index)))
                    for witness in record.get("sdk", {}).get("evidence", []):
                        facets["errors"]["N"].append({**ref(witness["file"], witness["pointer"]),
                            "scope": witness.get("scope"),
                            "boundary": "Exact Promise SDK fixture error channel; no backend denial or loaded-host execution transfer"})
                if map_path == SUCCESS and name in EXCEPTIONS:
                    for witness in record.get("witnesses", []):
                        facets["success"]["N"].append({**ref(witness["file"], witness["pointer"]),
                            "scope": record["scope"], "boundary": "Exact recorded client stream boundary"})
        for observation in facets.values():
            observation["K"].extend([source["endpoint"], source["handler"], source["handlerModule"]])
            observation["K"].extend(source["localHelpers"])
            observation["applicability"] = "Source contract; runtime evidence required only for a claimed observed effect, persistence, restart or resource cleanup."
        scenario["publicBehavior"] = operation.get("description", operation.get("summary"))
        scenario["publicParameters"] = operation.get("parameters", [])
        scenario["requestBody"] = operation.get("requestBody")
        scenario["declaredResponses"] = operation["responses"]
        facets["errors"]["publicCases"] = {status: response for status, response in operation["responses"].items() if not status.startswith("2")}
        facets["errors"]["rule"] = "Declared status/schema errors and exact handler guards/catchTag/mapError branches; malformed required inputs are governed by the endpoint schemas, with no fabricated runtime denial."
        facets["ordering"]["rule"] = "Only the lexical service calls, yields and transformations in the exact handler span and its named helper module. Delegated order belongs to the recorded service module; no stronger concurrent or durable ordering is asserted."
        facets["side_effects"]["publicExpectation"] = operation.get("description", operation.get("summary"))
        facets["side_effects"]["K"].extend(source["serviceModules"])
        facets["side_effects"]["rule"] = "Public operation delegates through the recorded handler/service; source establishes the mutation/read contract. Fixture wire output does not assert actual mutation or persistence."
        resource = bool(operation.get("x-websocket")) or bool(re.search(
            r'\b(?:Stream|Socket)\.|runPtySocket|acquireRelease|addFinalizer', source["handler"]["excerpt"])) or any(
            media in {"text/event-stream", "application/x-ndjson"}
            for response in operation["responses"].values() for media in response.get("content", {}))
        facets["lifecycle"]["requestClass"] = "owned-stream-or-upgrade" if resource else "finite-response"
        facets["lifecycle"]["owner"] = source["handlerModule"]
        facets["lifecycle"]["rule"] = ("Resource acquisition, cancellation, interruption and finalization remain at the exact handler/helper owner; actual cleanup observations are retained separately by profile." if resource else
            "Finite HTTP response with declared body/status and handler completion; any longer-lived resource created by the service remains owned by that service, not by the completed request.")
        for facet, observation in facets.items():
            observation["epistemicLimit"] = "No additional actual HTTP backend " + facet + " outcome is inferred from source or recording-fetch evidence."
        rows.append({"id": name, "method": method, "path": path, "owner": owner, "scenario": scenario,
                     "sourceContract": source, "facets": facets, "independentBoundaryEvidence": related, "exceptional": name in EXCEPTIONS})
    # Domain receipts are explicit independent observations, never per-route effect upgrades.
    domains = []
    for domain, artifact in [
        ("session-command", "specs/evidence/rust-m0r4-plugin-effects/session-command-v232/projection.json"),
        ("session-operations", "specs/evidence/rust-m0r4-plugin-effects/session-operations-v232/projection.json"),
        ("service-effects", "specs/evidence/rust-m0r4-plugin-effects/service-effects-v232/projection.json"),
        ("instructions", "specs/evidence/rust-m0r3-plugin-rejections/replacement-instructions-v232/projection.json"),
    ]:
        document = load(artifact)
        require(document["baseline"] == CURRENT and document["result"] == "passed", "domain receipt identity/outcome")
        domains.append({"domain": domain, "revision": CURRENT, "boundary": "Independent service/plugin receiver; no automatic HTTP runtime transfer",
                        "observations": [{"evidence": ref(artifact, "/boundObservations/" + str(i)),
                                          "outcome": item["asserted"], "passed": item["passed"],
                                          "cleanup": {"ownedRootAbsent": item["ownedRootAbsent"]}}
                                         for i, item in enumerate(document["boundObservations"])]})
    domain_links = {
        "session.command": ("session-command", 0),
        "session.remove": ("session-operations", 0),
        "session.compact": ("session-operations", 1),
        "session.list": ("session-operations", 2),
        "session.create": ("session-operations", 3),
        "experimental.session.instructions.entry.list": ("instructions", 2),
        "experimental.session.instructions.entry.put": ("instructions", 2),
        "experimental.session.instructions.entry.remove": ("instructions", 2),
    }
    for row in rows:
        if row["id"] in domain_links:
            domain, index = domain_links[row["id"]]
            observation = next(item for item in domains if item["domain"] == domain)["observations"][index]
            row["independentBoundaryEvidence"].append({"kind": "current-service-runtime", **observation,
                "boundary": "Exact underlying service/plugin scenario, independent of HTTP fixture; route backend execution remains unproven",
                "httpBackendTransfer": False})
            row["facets"]["side_effects"]["N"].append({**observation["evidence"],
                "outcome": observation["outcome"], "boundary": "Independent service/plugin effect only, not HTTP end-to-end"})
    special_authorities = {
        "event.subscribe": "specs/rust-m0r6-sse-reconciliation-qualification.json",
        "experimental.session.log": "specs/rust-m0r6-sse-reconciliation-qualification.json",
        "pty.connect": "specs/rust-m0r5-transport-reconnect-qualification.json",
        "experimental.persistentPty.connect": "specs/rust-m0r5-transport-reconnect-qualification.json",
        "experimental.generate.textLegacy": "specs/rust-m0r7-protocol-reconciliation-qualification.json",
    }
    for row in rows:
        if row["id"] in special_authorities:
            artifact = special_authorities[row["id"]]
            document = load(artifact)
            require(document["status"] == "accepted" and document["baseline"] == OLD, "older special qualification")
            row["independentBoundaryEvidence"].append({"kind": "older-qualified-profile", "evidence": ref(artifact),
                "revision": OLD, "scope": document.get("scope", document.get("evidence_kind")),
                "httpBackendTransfer": False, "runtimeExecuted": document.get("runtime_executed", True)})
            if row["id"] != "experimental.generate.textLegacy":
                row["facets"]["lifecycle"]["N"].append({**ref(artifact), "revision": OLD,
                    "scope": document.get("scope"), "boundary": "Actual older qualified transport profile; no automatic current-version runtime transfer"})
        if row["id"] in {"event.subscribe", "experimental.session.log"}:
            artifact = BASE + "gui-stream-v232/run52.json.gz"
            document = load(artifact)
            require(document["revision"] == CURRENT and document["status"] == "passed", "current GUI stream receipt")
            row["independentBoundaryEvidence"].append({"kind": "current-GUI-controlled-stream", "evidence": ref(artifact, "/fixture"),
                "scope": "Mounted GUI controlled stream delivery and cleanup; fixture event/log observations, not general backend lifecycle.", "httpBackendTransfer": False})
            row["facets"]["lifecycle"]["N"].append({**ref(artifact, "/fixture/cleaned"), "revision": CURRENT,
                "boundary": "Actual mounted GUI fixture disposal only, not backend stream cleanup"})
    server_receipt = "specs/evidence/rust-m0-37-enumeration-v232/server-handlers13.json"
    server_run = load(server_receipt)
    require(server_run["revision"] == CURRENT and server_run["passed"] is True and server_run["exitCode"] == 0,
            "current server suite receipt")
    named_cases = {
        "experimental.mcp.client": ("client-mcp", [
            "attaches a client MCP server for the lifetime of its socket",
            "closes a client MCP socket with 1012 on reload and reattaches to the fresh location",
            "accepts a single-use ticket instead of credentials",
            "rejects an invalid client name",
            "closes with 1011 when the client rejects initialize",
            "shuts the server down while a client is attached",
        ]),
        "fs.read": ("fs", [
            "streams files with Range, conditional requests, confinement, and multi-megabyte byte integrity",
            "serves file reads as downloads with explicit content headers",
            "opens no file for HEAD and closes it when a download is aborted",
        ]),
        "experimental.persistentPty.read": ("persistent-pty", [
            "reads the latest controlled terminal with optional physical line counts through the SDK",
        ]),
        "experimental.persistentPty.create": ("persistent-pty", [
            "creates two persistent terminals for one session through the client API",
            "isolates servers sharing a database and preserves terminals only through explicit restart handoff",
            "boots fresh on restart when the handed-off registration is gone",
        ]),
    }
    for row in rows:
        if row["id"] not in named_cases:
            continue
        filename, titles = named_cases[row["id"]]
        test_path = "packages/server/test/" + filename + ".test.ts"
        test_source = git(CURRENT, test_path)
        require(digest(test_source) == server_run["testSources"][test_path]["sha256"], "named test source identity")
        test_text = test_source.decode()
        for title in titles:
            require(title in server_run["passingTitles"], "missing named passing case: " + title)
            match = next((item for item in re.finditer(r'(?:it|test|smoke)(?:\.\w+)*\(\s*"([^"]+)"', test_text)
                          if item[1] == title), None)
            require(match is not None, "named test source span: " + title)
            end = call_end(test_text, test_text.index("(", match.start()))
            witness = {**ref(server_receipt, "/passingTitles/" + str(server_run["passingTitles"].index(title))),
                       "title": title, "source": span(test_path, test_text, match.start(), end, title),
                       "scope": "Only assertions in the exact named current server test; listener, in-process HTTP and service boundaries remain as implemented in this source, no wider domain credit."}
            if match[0].startswith("smoke("):
                wrapper = re.search(r'^const smoke = .+$', test_text, re.MULTILINE)
                require(wrapper is not None, "smoke wrapper definition")
                witness["wrapper"] = span(test_path, test_text, wrapper.start(), wrapper.end(), "smoke")
                witness["executionBasis"] = "Exact bound passing-title result; wrapper can skip on unsupported hosts, but no skipped title is counted here."
            row["independentBoundaryEvidence"].append({"kind": "current-named-server-test", **witness})
            row["facets"]["lifecycle"]["N"].append(witness)
    # A source-only alias is complete as an identity/contract scenario. It makes
    # no claim that the deprecated URL itself was invoked by a runtime witness.
    require(len(rows) == 173 and sum(len(row["historicalFacets"]) for row in joins) == 680, "final enumeration counts")
    return {"contract": "CE1.1", "requirements": ["CE01", "CE02", "CE03", "CE04"],
            "task": "M0.37-parent-enumeration", "revision": CURRENT, "historicalRevision": OLD,
            "inputs": [{"path": p, "revision": CORPUS, "sha256": digest(git(CORPUS, p))}
                       for p in ["rust/baseline.behavior.json", "rust/baseline.http.json"]],
            "counts": {"historicalHTTP": 136, "historicalFacets": 680, "currentHTTP": 173, "ordinaryCards": 167, "exceptions": 6,
                       "joins": counts,
                       "sourceIDComparisonsAll136": dict(Counter(row["sourceIDComparison"] for row in joins)),
                       "openAPIIDComparisonsAll136": dict(Counter(row["openAPIIDComparison"] for row in joins)),
                       "comparisonScope": "Both historical source/declaration and old public OpenAPI operation IDs compared independently against current OpenAPI IDs, across all 136 exact verb/template pairs; line-only feature keys remain separately identified.",
                       "currentWithoutHistoricalHTTPFeature": len({r["id"] for r in rows} - {j["currentOperationID"] for j in joins})},
            "historicalJoins": joins, "rows": rows, "independentDomainEvidence": domains,
            "currentServerSuite": ref(server_receipt),
            "requiredGaps": [facet["requiredGap"] for row in rows for facet in row["facets"].values() if facet["requiredGap"]],
            "limits": ["Exact identity enumeration and bounded scenarios; parent M0.37 remains open.",
                       "Historical 680 facet records retain their original unresolved status and target/stage.",
                       "Wire requests and fixture outputs do not establish genuine backend side effects, ordering or lifecycle.",
                       "Older qualified and current service/plugin evidence retain their version and receiver scopes.",
                       "No R8 story bypass, native Rust qualification, or universal runtime transfer."]}


if __name__ == "__main__":
    try:
        output = main()
    except (OSError, ValueError, KeyError, IndexError, subprocess.CalledProcessError) as error:
        print("HTTP enumeration failed: " + str(error), file=sys.stderr)
        sys.exit(1)
    print(json.dumps(output, ensure_ascii=False, separators=(",", ":")))
