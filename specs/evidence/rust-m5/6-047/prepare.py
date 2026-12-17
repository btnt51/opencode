"""Материалы для локального запуска. Не изменяет исходные фикстуры."""
import hashlib
import json
from pathlib import Path
import sys
import tarfile

src = Path(__file__).parent
out = Path(sys.argv[1])
remote = Path("specs/fixtures/rust-m0r1-plugin-remote")
def digest(data):
    return hashlib.sha256(data).hexdigest()

def store(path, body):
    target = out / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(body)

def manifest(path, value):
    store(path, (json.dumps(value, indent=2) + "\n").encode())

archive = remote / "opaque-inputs.tar"
assert digest(archive.read_bytes()) == "e79ff14a079391146b5e2725876238edb872f2b9867353d468d0d41bd7dfa503"
with tarfile.open(archive) as tar:
    for member in tar:
        if member.name.startswith("git/plugin.git/"):
            assert member.isfile() and ".." not in Path(member.name).parts
            store(member.name, tar.extractfile(member).read())
    j = tar.extractfile("sentinel/package.json").read()
    good = tar.extractfile("sentinel/server.js").read()
    other = tar.extractfile("packages/R/A/server.js").read()
git = json.loads((src.parent / "6-010/attempt-01.json").read_bytes())["fixture"]
published = git["published"]
store("git/plugin.git/refs/heads/moving", (published + "\n").encode())
refs = (published + "\trefs/heads/moving\n").encode()
assert digest(refs) == git["server_info_sha256"]
store("git/plugin.git/info/refs", refs)
store("fixtures/j/package.json", j)
store("fixtures/j/server.js", good)
local = json.loads(j)
local["exports"] = {".": "./index.js", "./server": "./selected.js"}
manifest("fixtures/exports/package.json", local)
store("fixtures/exports/selected.js", good)
del local["exports"]
manifest("fixtures/fallback/package.json", local)
store("fixtures/fallback/server.js", good)
for name in ("exports/index.js", "exports/server.js", "fallback/index.js"):
    store("fixtures/" + name, other)
prior = json.loads((src.parent / "6-009/attempt-01.json").read_bytes())["fixture"]["entries"]
assert all(digest((out / "fixtures" / name).read_bytes()) == expected for name,expected in prior.items())
manifest("broken/package.json", {"name":"fixture-broken","version":"1.0.0","type":"module","exports":{"./server":"./broken.js"}})
store("broken/broken.js", b'import "./absent.js"\nexport { default } from "./server.js"\n')
store("broken/index.js", other)
store("broken/server.js", other)
assert not (out / "broken/absent.js").exists()
files = {str(p.relative_to(out)): digest(p.read_bytes()) for p in sorted(out.rglob("*")) if p.is_file()}
inputs = dict(good="/sandbox/fixtures/j", targets={
    "registry":"m0r1-missing-plugin@1.0.0",
    "dependency":"fixture-dependency-plugin@1.0.0",
    "local":"/sandbox/broken",
    "git":"git+http://127.0.0.1:49377/plugin.git#" + "f" * 40,
}, leaf="/fixture-dependency-leaf/-/fixture-dependency-leaf-2.0.0.tgz", files=files)
encoded = json.dumps(inputs, indent=2) + "\n"
dest = src / "inputs.json"
if dest.exists():
    assert dest.read_text() == encoded
else:
    dest.write_text(encoded)
print(len(files), digest(encoded.encode()))
