import json
import os
import select
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path


def settings():
    root = Path(__file__).resolve().parents[3]

    def configured_path(name, default, kind):
        value = os.environ.get(name, str(default))
        if not value:
            raise RuntimeError(f"{name} must not be empty")
        path = Path(value).expanduser().resolve()
        if kind == "file" and not path.is_file():
            raise RuntimeError(f"{name} must name an existing file: {path}")
        if kind == "program" and (not path.is_file() or not os.access(path, os.X_OK)):
            raise RuntimeError(f"{name} must name an executable program: {path}")
        return path

    rust = configured_path("OPENCODE_RUST_BIN", root / "target" / "release" / "opencode-rust", "program")
    host = configured_path("OPENCODE_BRIDGE_HOST", root / "bridge-host" / "main.ts", "file")
    bun_value = os.environ.get("OPENCODE_BUN")
    if bun_value is not None:
        bun = configured_path("OPENCODE_BUN", bun_value, "program")
    else:
        found = shutil.which("bun")
        if not found:
            raise RuntimeError("bun was not found in PATH; set OPENCODE_BUN to an executable")
        bun = configured_path("OPENCODE_BUN", found, "program")
    return root, rust, bun, host


class Bridge:
    def __init__(self, binary, bun, host, cwd):
        self.process = subprocess.Popen(
            [str(binary), "bridge", "--bun", str(bun), "--host", str(host)],
            cwd=cwd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        self.next_id = 1

    def __enter__(self):
        return self

    def __exit__(self, exception_type, exception, traceback):
        if exception is not None:
            self.abort()
        return False

    def call(self, op, timeout=10, **fields):
        request_id = self.next_id
        self.next_id += 1
        self.process.stdin.write(json.dumps({"id": request_id, "op": op, **fields}) + "\n")
        self.process.stdin.flush()
        ready, _, _ = select.select([self.process.stdout], [], [], timeout)
        if not ready:
            raise AssertionError("bridge operation exceeded the public response timeout")
        line = self.process.stdout.readline()
        if not line:
            raise AssertionError("bridge closed stdout before replying")
        response = json.loads(line)
        if response.get("id") != request_id:
            raise AssertionError("bridge reply id did not match request")
        if response.get("ok") is not True or "result" not in response:
            code = response.get("error", {}).get("code") if isinstance(response.get("error"), dict) else None
            raise AssertionError(f"public bridge operation {op} failed with code {code}")
        return response["result"]

    def finish(self):
        try:
            ready, _, _ = select.select([self.process.stdout], [], [], 10)
            if not ready or self.process.stdout.readline() != "":
                raise AssertionError("bridge did not close stdout after close")
            self.process.communicate(timeout=10)
            if self.process.returncode != 0:
                raise AssertionError("bridge did not exit successfully")
            for pipe in (self.process.stdin, self.process.stdout, self.process.stderr):
                if not pipe.closed:
                    pipe.close()
            if not all(pipe.closed for pipe in (self.process.stdin, self.process.stdout, self.process.stderr)):
                raise AssertionError("bridge pipes were not closed")
        except subprocess.TimeoutExpired:
            self.abort()
            raise AssertionError("bridge did not exit within the cleanup limit")
        except BaseException:
            self.abort()
            raise

    def abort(self):
        try:
            if self.process.poll() is None:
                if self.process.stdin and not self.process.stdin.closed:
                    try:
                        self.process.stdin.close()
                    except BaseException:
                        pass
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=5)
        except BaseException:
            pass
        finally:
            for pipe in (self.process.stdin, self.process.stdout, self.process.stderr):
                try:
                    if not pipe.closed:
                        pipe.close()
                except BaseException:
                    pass

    def dispose(self, instance):
        self.call("instance.dispose", instance=instance)

    def close(self):
        self.call("close")
        self.finish()


@contextmanager
def session(binary, bun, host, cwd, mode, plugin):
    with tempfile.TemporaryDirectory(prefix="agent-context-") as temp:
        workspace = str(Path(temp).resolve())
        bridge = Bridge(binary, bun, host, cwd)
        instance = None
        try:
            opened = bridge.call(
                "instance.open",
                timeout=70,
                mode=mode,
                directory=workspace,
                plugins=[str(Path(plugin).resolve())],
            )
            instance = opened.get("instance")
            if not isinstance(instance, str):
                raise AssertionError("public bridge did not return an instance handle")
            yield bridge, workspace, instance
            bridge.dispose(instance)
            instance = None
            bridge.close()
        except BaseException:
            bridge.abort()
            raise
