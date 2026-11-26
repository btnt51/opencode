"""Join the desktop plugin's public calls to its native observations."""

import argparse
import gzip
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
NATIVE = {
    "add": ["registry.add.list"],
    "list": ["registry.add.list", "registry.remove.list"],
    "t": ["i18n.translate"],
    "plural": ["i18n.plural.one", "i18n.plural.other"],
    "storage.store": ["storage.ready", "storage.reopen"],
    "storage.remove": ["storage.removed"],
    "log.write": ["dm.empty"],
    "serverEndpoints.get": ["serverEndpoint.sidecar", "serverEndpoint.missing"],
    "windows.get": ["windows.get.missing"],
    "windows.list": ["windows.list.initial"],
    "windows.focused": ["windows.focused.initial"],
    "windows.on": ["windows.subscriptions"],
    "embeds.create": ["embeds.create.id", "embeds.capture.hidden"],
    "provide": ["ipc-controls-state-events-withdraw"],
    "onCleanup": ["cleanup-order-b-then-a"],
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    report = json.loads(gzip.decompress(args.report.read_bytes()))
    checks = {item["name"]: item["passed"] for item in report["checks"]}
    assert report["status"] == "passed" and report["exitCode"] == 0 and report["rootRemoved"]
    assert checks and all(checks.values()) and report["authorizationMatched"]
    assert report["cleanup"] == ["stop-requested", "host-stopped"] and not report["sidecarFailures"]
    logs = report["pluginEvents"]
    observations = {e["data"]["id"]: e["data"] for e in logs if e["message"] == "dm.check"}
    assert len(observations) == report["dmCheckCount"] and all(v["passed"] for v in observations.values())
    observed = set(observations) | set(checks) | {e["message"] for e in report["logs"]}
    assert all(set(names) <= observed for names in NATIVE.values())
    output = {f"main.{member}": {"kind": "direct", "observations": names} for member, names in NATIVE.items()}
    wires = {x["tag"] for x in report["requests"]}
    assert len(wires) == len(report["requests"]) == 167
    special = {"rpc": "rpc.sdk.echo", "event.subscribe": "stream.event.subscribe",
               "experimental.session.log": "stream.session.log"}
    context_map = json.loads(gzip.decompress((HERE.parent / "current-public-v232/success-map.json.gz").read_bytes()))
    assert context_map["revision"] == report["baseline"]
    for row in context_map["rows"]:
        if not row["id"].startswith("gui.client."):
            continue
        method = row["id"].removeprefix("gui.client.")
        key = "main.client." + method
        if row["executionAtExactPath"]:
            witness = special.get(method, "http." + method)
            assert witness in observations and (method in special or method in wires)
            output[key] = {"kind": "direct", "observations": [witness]}
            continue
        alias = row["alias"]
        output[key] = {"kind": "same-function", "canonical": "main.client." + alias["canonical"],
                       "declaration": alias["source"]}
    assert all(output[v["canonical"]]["kind"] == "direct" for v in output.values() if v["kind"] == "same-function")
    assert "rpc.call" in wires and "http.rpc.call" in observations
    output["main.client.rpc.call"] = {"kind": "direct", "observations": ["http.rpc.call"],
                                      "compoundMember": "call property on the callable client.rpc"}
    assert len(output) == 211
    result = dict(revision=report["baseline"], receipt=str(args.report.resolve().relative_to(ROOT)),
                  counts={"mainMethods": 15, "sdkCompilerPaths": 195, "sdkPathsInvoked": 169,
                          "sdkEquivalentAliases": 26, "additionalCallablePropertiesInvoked": 1},
                  scope="Actual Electron main plugin and owned SQLite, window and IPC host. "
                        "HTTP, streaming and typed RPC used an authenticated loopback server with controlled responses.",
                  methods=output, ipcProvider=report["ipcControls"])
    assert sum(v["kind"] == "same-function" for v in output.values()) == 26
    (HERE / "method-map.json.gz").write_bytes(gzip.compress(json.dumps(result, sort_keys=True).encode(), mtime=0))


if __name__ == "__main__":
    main()
