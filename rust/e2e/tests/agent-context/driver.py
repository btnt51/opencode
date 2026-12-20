import json
import select
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path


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
