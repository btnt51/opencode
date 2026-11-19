"""Run the unmodified pinned B04 release build and bind its public artifact."""
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import time
import zipfile

repo = Path.cwd()
evidence = repo / "specs/evidence/rust-m0r2-platform-b04"
prior = repo / "specs/evidence/rust-m0r2-platform-tuples/build-B01-attempt1.json"
base = json.loads(prior.read_text())
scratch = repo / "rust/target/qualification/m0r2-platform-B04-attempt6"
cwd = Path(base["cwd"])
source = cwd.parents[1]
outdir = scratch / "out"
archive = scratch / "downloads/bun-linux-aarch64-musl.zip"


def binding(path):
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"path": str(path), "sha256": digest, "bytes": path.stat().st_size}


def persist(name, data):
    path = evidence / name
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2)
        stream.write("\n")


def anchors():
    return {name: binding(source / name)["sha256"] for name in base["source_sha256_before"]}


def run():
    assert not outdir.exists()
    assert anchors() == base["source_sha256_before"]
    official = binding(archive)
    assert official["sha256"] == "71760b6c8ea30623b81a4907cb815d48e2ea266f2e73e751534a44a0607950df"
    with zipfile.ZipFile(archive) as zipped:
        with zipped.open("bun-linux-aarch64-musl/bun") as compiler:
            official_compiler = hashlib.file_digest(compiler, "sha256").hexdigest()

    env = {
        **base["environment"],
        "XDG_CACHE_HOME": str(scratch / "cache"),
        "XDG_DATA_HOME": str(scratch / "data"),
        "XDG_CONFIG_HOME": str(scratch / "config"),
        "XDG_STATE_HOME": str(scratch / "state"),
        "TMPDIR": str(scratch / "tmp"),
        "BUN_COMPILE_RELEASE": "bun-v1.4.2",
    }
    for name in ("XDG_CACHE_HOME", "XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME", "TMPDIR"):
        Path(env[name]).mkdir(exist_ok=False)
    argv = [
        base["argv"][0], "--no-env-file", "run", "script/build.ts",
        "--target=opencode-linux-arm64-musl", "--skip-install", f"--outdir={outdir}",
    ]
    receipt = {
        "task": "M0.36.r02", "tupleID": "B04", "attempt": 6,
        "baselineCommit": base["baselineCommit"], "appVersion": "2.0.16",
        "argv": argv, "cwd": str(cwd), "environment": env,
        "sourceBefore": anchors(), "officialArchive": official,
        "officialCompilerSHA256": official_compiler,
        "startedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "capSeconds": 600,
    }
    persist("build-intent6.json", receipt)
    stdout = evidence / "build6.stdout"
    stderr = evidence / "build6.stderr"
    start = time.monotonic()
    code = None
    expired = False
    with stdout.open("xb") as out, stderr.open("xb") as err:
        try:
            code = subprocess.run(argv, cwd=cwd, env=env, stdout=out, stderr=err,
                                  timeout=600, check=False).returncode
        except subprocess.TimeoutExpired:
            expired = True
    receipt.update(
        exitCode=code, timedOut=expired, elapsedMs=round((time.monotonic()-start)*1000),
        stdout=binding(stdout), stderr=binding(stderr), sourceAfter=anchors(),
    )
    if code != 0:
        persist("build6.json", receipt)
        print({"exitCode": code, "timedOut": expired})
        return 1

    built = outdir / "cli-linux-arm64-musl"
    binary = built / "bin/opencode"
    compiler = outdir / ".bun/bun-v1.4.2/bun-linux-aarch64-musl/bun"
    package = built / "package.json"
    elf = subprocess.check_output(["/usr/bin/readelf", "-W", "-h", "-l", "-d", str(binary)], text=True)
    receipt.update(
        artifact=binding(binary), compiler=binding(compiler),
        package={**binding(package), "version": json.loads(package.read_text())["version"]},
        webIndex=binding(source / "packages/app/dist/index.html"),
        elf=elf,
    )
    persist("build6.json", receipt)
    assert receipt["compiler"]["sha256"] == official_compiler
    assert receipt["sourceAfter"] == receipt["sourceBefore"]
    assert receipt["package"]["version"] == "2.0.16" and "AArch64" in elf
    assert "ld-linux" not in elf
    print({"exitCode": code, "elapsedMs": receipt["elapsedMs"], "bytes": receipt["artifact"]["bytes"]})
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
