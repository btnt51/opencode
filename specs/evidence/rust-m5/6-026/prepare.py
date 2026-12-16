"""Детерминированные входные данные локального реестра 6-026."""

import base64
import gzip
import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path

directory = Path(sys.argv[1])
directory.mkdir(parents=True, exist_ok=True)
origin = "http://127.0.0.1:49376"
plugin, helper, leaf = ["fixture-dependency-" + suffix for suffix in ("plugin", "helper", "leaf")]
registry = {}
inputs = {}
archives = {}


def document(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def package(name, version, dependencies, source):
    entry = "server.js" if name == plugin else "index.js"
    exports = {"./server": "./server.js"} if name == plugin else "./index.js"
    manifest = {"name": name, "version": version, "type": "module", "exports": exports}
    if dependencies:
        manifest["dependencies"] = dependencies
    files = {"package.json": document(manifest), entry: source.encode()}
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for filename, body in files.items():
            info = tarfile.TarInfo("package/" + filename)
            info.size = len(body)
            info.mode = 0o644
            tar.addfile(info, io.BytesIO(body))
    data = gzip.compress(buf.getvalue(), mtime=0)
    key = f"{name}-{version}.tgz"
    url = f"/{name}/-/{key}"
    dist = {
        "tarball": origin + url,
        "shasum": hashlib.sha1(data).hexdigest(),
        "integrity": "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode(),
    }
    registry.setdefault(name, {"name": name, "versions": {}})["versions"][version] = {**manifest, "dist": dist}
    (directory / key).write_bytes(data)
    inputs[url] = {"file": key, "sha256": digest(data), "bytes": len(data)}
    archives[name + "@" + version] = {
        "manifest": manifest,
        "dist": dist,
        "files": {filename: digest(body) for filename, body in files.items()},
    }


package(plugin, "1.0.0", {helper: "^1.0.0", leaf: "1.0.0"}, """import { version as direct, value } from "fixture-dependency-leaf"
import { nested, version as helper, compute } from "fixture-dependency-helper"

export default {
  id: "fixture.dependencies",
  async setup() {
    await Bun.write("/sandbox/markers/dependencies.json", JSON.stringify({
      id: "fixture.dependencies",
      helper,
      direct,
      nested,
      result: value + compute(4),
    }) + "\\n")
  },
}
""")
for version, deps, source in [
    ("1.1.0", {leaf: "2.0.0"}, """import { version as nested, value } from "fixture-dependency-leaf"
export { nested }
export const version = "1.1.0"
export const compute = (x) => value * x
"""),
    ("2.0.0", {}, """export const version = "2.0.0"
export const nested = "not-used"
export const compute = (x) => -x
"""),
]:
    package(helper, version, deps, source)
for version, number in [("1.0.0", 3), ("2.0.0", 11)]:
    package(leaf, version, {}, f'export const version = "{version}"\nexport const value = {number}\n')
for name, data in registry.items():
    data["dist-tags"] = {"latest": "1.0.0" if name == plugin else "2.0.0"}
    body = document(data)
    key = name + ".json"
    (directory / key).write_bytes(body)
    inputs["/" + name] = {"file": key, "sha256": digest(body), "bytes": len(body)}
manifest = {"origin": origin, "target": plugin + "@1.0.0", "inputs": inputs, "archives": archives}
(directory / "inputs.json").write_bytes(document(manifest))
