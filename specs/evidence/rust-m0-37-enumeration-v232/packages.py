"""Reconcile package declarations and their entrypoints across the two release inventories."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
CHECKOUT = ROOT / "rust/target/v2-base-upgrade"
ORIGINAL = "a4bdf6583a49a2e213a241e9f8d7e075ffe45ad3"
CURRENT = "ec718a9f9ea590753fd6c88721eff165a9c8a7b7"
OWNERS = "specs/evidence/rust-m0r2-capability-ownership/projection.json"


def git(*args):
    return subprocess.check_output(["git", "-C", CHECKOUT, *args])


def manifest(revision, path):
    raw = git("show", f"{revision}:{path}")
    return json.loads(raw), {"revision": revision, "path": path, "sha256": hashlib.sha256(raw).hexdigest()}


def entrypoints(package):
    exports = package.get("exports")
    if exports is None:
        return {"main": package.get("main"), "bin": package.get("bin")}
    return {"exports": exports, "main": package.get("main"), "bin": package.get("bin")}


def main():
    original, archive = manifest(ORIGINAL, "rust/baseline.inventory.json")
    workspace, workspace_ref = manifest(CURRENT, "package.json")
    globs = workspace["workspaces"]["packages"]
    paths = git("ls-tree", "-r", "--name-only", CURRENT).decode().splitlines()
    current = {}
    for path in paths:
        if not path.endswith("/package.json"):
            continue
        parent = PurePosixPath(path).parent
        if not any(len(parent.parts) == len(pattern.split("/")) and parent.match(pattern) for pattern in globs):
            continue
        package, ref = manifest(CURRENT, path)
        name = package["name"]
        if name in current:
            raise ValueError("Duplicate workspace package " + name)
        public = entrypoints(package)
        current[name] = {
            "id": "package:" + name, "manifest": ref, "privateWorkspace": package.get("private", False),
            "packageDescription": package.get("description"), "declaredEntrypoints": public,
            "scenario": {"input": name, "action": "Resolve the workspace manifest and inspect its declared entrypoints", "expected": public},
        }

    ownership = json.loads((ROOT / OWNERS).read_bytes())["ownership"]["packages"]
    records = []
    for i, package in enumerate(original["packages"]):
        name = package["name"]
        key = "package:" + name
        if key not in ownership:
            raise ValueError("Missing historical architecture owner for " + key)
        role = ownership[key]
        records.append({
            "id": key, "archivedPointer": "/packages/" + str(i), "originalPath": package["path"],
            "role": role["role"], "currentOwner": role["currentOwner"], "targetOwner": role["targetOwner"],
            "stages": role["phases"], "ownerRef": {"file": OWNERS, "pointer": "/ownership/packages/" + key.replace("/", "~1")},
            "currentDisposition": "same-workspace-name" if name in current else "historical-name-absent-from-current-workspaces",
            "currentManifest": current[name]["manifest"] if name in current else None,
            "scenario": {"input": package["path"], "action": "Read the archived manifest", "expectedPackageName": name},
        })
    if len(records) != 41 or len({r["id"] for r in records}) != 41:
        raise ValueError("Invalid original package denominator")
    old_names = {r["name"] for r in original["packages"]}
    return {
        "original": archive, "currentWorkspace": workspace_ref, "workspacePatterns": globs,
        "historicalPackages": records, "currentPackages": list(current.values()),
        "addedWorkspaceNames": sorted(set(current) - old_names), "droppedWorkspaceNames": sorted(old_names - set(current)),
        "facetContracts": {
            "scenario": "Inspect the named package manifest at its bound revision; its exact name/entrypoints are the expected result.",
            "errors": "Resolution of a subpath is defined by the bound exports/conditions, when present. The manifest declaration does not execute package operations.",
            "ordering": "The catalog reads one immutable manifest; it defines no execution or event sequence.",
            "side_effects": "Reading this declaration yields metadata. No runtime effect is attributed to the package name.",
            "lifecycle": "The catalogued declaration is static. Executable entrypoints are catalogued independently under their runtime capabilities.",
        },
    }


if __name__ == "__main__":
    json.dump(main(), sys.stdout, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    sys.stdout.write("\n")
