import json
import select
import subprocess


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
            raise AssertionError("public bridge operation failed")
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
