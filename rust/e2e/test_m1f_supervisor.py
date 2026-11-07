import json
import os
import queue
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "e2e" / "fixtures" / "m1f" / "host.py"
RUST_BIN = os.environ.get("OPENCODE_RUST_BIN")
REAL_BUN = os.environ.get("OPENCODE_BUN")
REAL_HOST = os.environ.get("OPENCODE_BRIDGE_HOST")


@unittest.skipUnless(RUST_BIN and Path(RUST_BIN).is_file(), "OPENCODE_RUST_BIN is unavailable")
class SupervisorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m1f-")
        self.work = Path(self.temp.name)
        self.children = []
        self.helper_pids = []

    def tearDown(self):
        for process in self.children:
            if process.poll() is None:
                process.kill()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    pass
        for marker in self.work.glob("*.pid"):
            try:
                pids = [int(value) for value in marker.read_text(encoding="utf-8").splitlines()]
            except (OSError, ValueError):
                continue
            for pid in pids:
                if pid_running(pid):
                    try:
                        os.kill(pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
        for pid in self.helper_pids:
            if pid_running(pid):
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        for process in self.children:
            for stream in (process.stdin, process.stdout, process.stderr):
                if stream and not stream.closed:
                    stream.close()
        self.temp.cleanup()

    def host(self, mode):
        target = self.work / f"host-{mode}.py"
        shutil.copyfile(FIXTURE, target)
        return target

    def start(self, mode, read_stdout=True):
        process = subprocess.Popen(
            [RUST_BIN, "bridge", "--bun", sys.executable, "--host", str(self.host(mode))],
            cwd=self.work,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        self.children.append(process)
        if read_stdout:
            lines = queue.Queue()

            def read_lines():
                for line in process.stdout:
                    lines.put(line)
                lines.put(None)

            threading.Thread(target=read_lines, daemon=True).start()
            process._m1f_lines = lines
        return process

    def start_real(self, script=None, workdir=None):
        if not REAL_BUN or not REAL_HOST:
            self.skipTest("real Bun and bridge host paths are unavailable")
        process = subprocess.Popen(
            [RUST_BIN, "bridge", "--bun", REAL_BUN, "--host", REAL_HOST],
            cwd=workdir or self.work,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        self.children.append(process)
        lines = queue.Queue()

        def read_lines():
            for line in process.stdout:
                lines.put(line)
            lines.put(None)

        threading.Thread(target=read_lines, daemon=True).start()
        process._m1f_lines = lines
        return process

    def real_open(self, process, directory):
        self.send(process, {"id": 1, "op": "instance.open", "mode": "legacy", "directory": str(directory), "plugins": [str(FIXTURE.parent / "legacy.ts")]})
        return json.loads(self.line(process))

    def line(self, process, timeout=5):
        try:
            value = process._m1f_lines.get(timeout=timeout)
        except queue.Empty:
            self.fail("timed out waiting for a public JSONL response")
        if value is None:
            self.fail("supervisor closed stdout before the expected public response")
        return value.rstrip("\n")

    def wait_exit(self, process, timeout=5):
        try:
            return process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            self.fail("supervisor did not exit within the five-second contract")

    def send(self, process, request):
        process.stdin.write(json.dumps(request, separators=(",", ":")) + "\n")
        process.stdin.flush()

    def open(self, process):
        self.send(process, {"id": 1, "op": "open", "mode": "promise", "directory": str(self.work), "plugins": []})
        return json.loads(self.line(process))

    def test_unexpected_host_exit_preserves_reply_and_reports_once(self):
        for mode in ("unexpected_exit", "unexpected_exit0"):
            with self.subTest(mode=mode):
                process = self.start(mode)
                opened = self.open(process)
                self.assertFalse(opened["ok"])
                self.assertEqual(opened["error"]["code"], "INSTANCE_FAILED")
                self.send(process, {"id": 2, "op": "rpc.call", "rpcID": "fixture", "method": "echo", "input": "prior"})
                self.send(process, {"id": 3, "op": "rpc.call", "rpcID": "fixture", "method": "echo", "input": "exit"})
                records = []
                deadline = time.monotonic() + 5
                while time.monotonic() < deadline:
                    try:
                        value = process._m1f_lines.get(timeout=max(0.01, deadline - time.monotonic()))
                    except queue.Empty:
                        break
                    if value is None:
                        break
                    records.append(value.rstrip("\n"))
                self.assertNotEqual(self.wait_exit(process), 0)
                replies = [json.loads(row) for row in records]
                self.assertTrue(any(item.get("id") == 2 and item.get("ok") is True for item in replies))
                failures = [item for item in replies if item.get("id") is None and item.get("error", {}).get("code") == "HOST_FAILED"]
                self.assertEqual(len(failures), 1)
                self.assertTrue(failures[0]["error"]["message"])
                self.assertEqual(len(list(self.work.glob(f"{mode}.pid"))[0].read_text(encoding="utf-8").splitlines()), 1)

    def test_invalid_host_frames_are_sanitized_and_fatal(self):
        for mode, code in (("malformed_utf8", "HOST_PROTOCOL_ERROR"), ("malformed_json", "HOST_PROTOCOL_ERROR"), ("invalid_envelope", "HOST_PROTOCOL_ERROR"), ("oversized", "FRAME_TOO_LARGE"), ("incomplete_eof", "HOST_PROTOCOL_ERROR")):
            with self.subTest(mode=mode):
                process = self.start(mode)
                output = []
                while True:
                    try:
                        output.append(self.line(process, 5))
                    except AssertionError:
                        break
                self.assertNotEqual(self.wait_exit(process), 0)
                parsed = []
                for row in output:
                    try:
                        parsed.append(json.loads(row))
                    except json.JSONDecodeError:
                        self.fail("malformed host bytes escaped onto public stdout")
                self.assertTrue(any(item.get("id") is None and item.get("error", {}).get("code") == code for item in parsed))
                diagnostic = next(item["error"]["message"] for item in parsed if item.get("id") is None and item.get("error", {}).get("code") == code)
                self.assertTrue(diagnostic)
                self.assertNotIn("Traceback", diagnostic)
                self.assertNotIn("M1F_SENTINEL_NOT_JSON", diagnostic)
                self.assertNotIn("M1F_SENTINEL_NOT_JSON", "\n".join(output))

    def test_valid_final_reply_without_lf_is_accepted(self):
        process = self.start("final_without_lf")
        self.send(process, {"id": 2, "op": "close"})
        response = json.loads(self.line(process))
        self.assertEqual(response, {"id": 2, "ok": True, "result": None})
        self.assertEqual(self.wait_exit(process), 0)

    def test_valid_event_and_reply_envelopes_are_forwarded(self):
        process = self.start("event")
        self.send(process, {"id": 1, "op": "open", "mode": "promise", "directory": str(self.work), "plugins": []})
        event = json.loads(self.line(process))
        reply = json.loads(self.line(process))
        self.assertEqual(event, {"stream": "test-stream", "seq": 0, "event": {"type": "text-delta", "text": "ok"}})
        self.assertEqual(reply, {"id": 1, "ok": True, "result": None})
        self.send(process, {"id": 2, "op": "close"})
        self.assertTrue(json.loads(self.line(process))["ok"])
        self.assertEqual(self.wait_exit(process), 0)

    def test_extra_metadata_field_on_valid_event_is_forwarded(self):
        process = self.start("event_metadata")
        self.send(process, {"id": 1, "op": "open", "mode": "promise", "directory": str(self.work), "plugins": []})
        event = json.loads(self.line(process))
        self.assertEqual(event, {"stream": "s", "seq": 0, "event": {}, "id": "metadata"})
        self.assertEqual(json.loads(self.line(process)), {"id": 1, "ok": True, "result": None})
        self.send(process, {"id": 2, "op": "close"})
        self.assertTrue(json.loads(self.line(process))["ok"])
        self.assertEqual(self.wait_exit(process), 0)

    def test_external_host_kill_is_reported_once_while_input_remains_open(self):
        process = self.start("block")
        marker = self.work / "block.pid"
        deadline = time.monotonic() + 5
        while not marker.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(marker.exists())
        host_pid = int(marker.read_text(encoding="utf-8").splitlines()[0])
        os.kill(host_pid, signal.SIGKILL)
        records = []
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            try:
                value = process._m1f_lines.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty:
                break
            if value is None:
                break
            records.append(json.loads(value))
        self.assertNotEqual(self.wait_exit(process), 0)
        failures = [item for item in records if item.get("id") is None and item.get("error", {}).get("code") == "HOST_FAILED"]
        self.assertEqual(len(failures), 1)
        self.assertTrue(failures[0]["error"]["message"])

    def test_sigint_and_sigterm_terminate_direct_host(self):
        if sys.platform != "linux":
            self.skipTest("signal lifecycle qualification is Linux-only")
        for sig in (signal.SIGINT, signal.SIGTERM):
            with self.subTest(signal=sig):
                mode = "traffic"
                marker = self.work / f"{mode}.pid"
                marker.unlink(missing_ok=True)
                process = self.start(mode, read_stdout=False)
                deadline = time.monotonic() + 5
                while not marker.exists() and time.monotonic() < deadline:
                    time.sleep(0.02)
                self.assertTrue(marker.exists(), "host did not publish its PID marker")
                host_pid = int(marker.read_text(encoding="utf-8"))
                original = process_identity(host_pid)
                self.assertIsNotNone(original, "host PID identity was not available")
                process.send_signal(sig)
                self.assertNotEqual(self.wait_exit(process), 0)
                self.assertTrue(wait_identity_gone(host_pid, original[0], 5), "direct host was not reaped after supervisor signal")

    def test_sigkill_supervisor_stops_direct_host_including_cpu_busy_host(self):
        if sys.platform != "linux":
            self.skipTest("forced-death qualification is Linux-only")
        for mode in ("block", "cpu"):
            with self.subTest(mode=mode):
                process = self.start(mode)
                marker = self.work / f"{mode}.pid"
                deadline = time.monotonic() + 5
                while not marker.exists() and time.monotonic() < deadline:
                    time.sleep(0.02)
                self.assertTrue(marker.exists(), "host did not publish its PID/start marker")
                host_pid = int(marker.read_text(encoding="utf-8"))
                original = process_identity(host_pid)
                self.assertIsNotNone(original, "host PID identity was not available")
                process.kill()
                process.wait(timeout=2)
                self.assertTrue(wait_identity_nonrunning(host_pid, original[0], 5), "direct host remained running after supervisor SIGKILL")

    def test_killed_host_is_not_restarted_and_side_effect_runs_once(self):
        process = self.start("block")
        marker = self.work / "block.pid"
        deadline = time.monotonic() + 5
        while not marker.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(marker.exists())
        host_pid = int(marker.read_text(encoding="utf-8").splitlines()[0])
        original = process_identity(host_pid)
        self.assertIsNotNone(original, "host PID identity was not available")
        process.kill()
        process.wait(timeout=2)
        self.assertTrue(wait_identity_nonrunning(host_pid, original[0], 5))
        self.assertEqual(len(marker.read_text(encoding="utf-8").splitlines()), 1)

    def test_blocked_output_and_closed_stdout_do_not_strand_host(self):
        if sys.platform != "linux":
            self.skipTest("signal lifecycle qualification is Linux-only")
        process = self.start("traffic", read_stdout=False)
        marker = self.work / "traffic.pid"
        deadline = time.monotonic() + 5
        while not marker.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(marker.exists())
        host_pid = int(marker.read_text(encoding="utf-8").splitlines()[0])
        process.stdout.close()
        self.wait_exit(process)
        deadline = time.monotonic() + 5
        while pid_running(host_pid) and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertFalse(pid_running(host_pid), "closed stdout left the direct host running")

    def test_descendant_holding_pipe_descriptors_cannot_delay_supervisor_exit(self):
        process = self.start("descendant")
        marker = self.work / "descendant.childpid"
        deadline = time.monotonic() + 5
        while not marker.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(marker.exists())
        self.helper_pids.append(int(marker.read_text(encoding="utf-8")))
        self.assertNotEqual(self.wait_exit(process), 0)


@unittest.skipUnless(RUST_BIN and Path(RUST_BIN).is_file() and REAL_BUN and REAL_HOST, "real bridge artifacts are unavailable")
class RealHostTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m1f-real-")
        self.work = Path(self.temp.name)
        self.children = []

    def tearDown(self):
        for process in self.children:
            if process.poll() is None:
                process.kill()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    pass
        for marker in self.work.glob("*.pid"):
            try:
                pids = [int(value) for value in marker.read_text(encoding="utf-8").splitlines()]
            except (OSError, ValueError):
                continue
            for pid in pids:
                if pid_running(pid):
                    try:
                        os.kill(pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
        for process in self.children:
            for stream in (process.stdin, process.stdout, process.stderr):
                if stream and not stream.closed:
                    stream.close()
        self.temp.cleanup()

    def start_real(self, workdir=None):
        process = subprocess.Popen(
            [RUST_BIN, "bridge", "--bun", REAL_BUN, "--host", REAL_HOST],
            cwd=workdir or self.work,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        self.children.append(process)
        lines = queue.Queue()

        def read_lines():
            for line in process.stdout:
                lines.put(line)
            lines.put(None)

        threading.Thread(target=read_lines, daemon=True).start()
        process._m1f_lines = lines
        return process

    def send(self, process, request):
        process.stdin.write(json.dumps(request, separators=(",", ":")) + "\n")
        process.stdin.flush()

    def line(self, process, timeout=60):
        try:
            value = process._m1f_lines.get(timeout=timeout)
        except queue.Empty:
            self.fail("timed out waiting for a public JSONL response")
        if value is None:
            self.fail("supervisor closed stdout before the expected public response")
        return value.rstrip("\n")

    def wait_exit(self, process, timeout=5):
        try:
            return process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            self.fail("supervisor did not exit within the five-second contract")

    def test_graceful_close_and_eof_await_real_legacy_dispose(self):
        for ending in ("close", "eof"):
            with self.subTest(ending=ending):
                directory = self.work / ending
                directory.mkdir()
                marker = directory / "legacy-disposed"
                process = self.start_real(workdir=directory)
                self.send(process, {"id": 1, "op": "instance.open", "mode": "legacy", "directory": str(directory), "plugins": [str(FIXTURE.parent / "legacy.ts")]})
                opened = json.loads(self.line(process))
                self.assertTrue(opened["ok"])
                self.assertFalse(marker.exists())
                if ending == "close":
                    self.send(process, {"id": 2, "op": "close"})
                    close_reply = json.loads(self.line(process))
                    self.assertTrue(close_reply["ok"])
                    self.assertTrue(marker.is_file(), "dispose marker must exist before close acknowledgment")
                else:
                    process.stdin.close()
                self.assertEqual(self.wait_exit(process), 0)
                self.assertTrue(marker.is_file(), "real host dispose did not finish before close/EOF completion")

    def test_six_second_constructor_is_drained_after_pipelined_close_and_eof(self):
        for ending in ("close", "eof"):
            with self.subTest(ending=ending):
                directory = self.work / f"delayed-{ending}"
                directory.mkdir()
                marker = directory / "delayed-disposed"
                process = self.start_real(workdir=directory)
                self.send(process, {"id": 1, "op": "open", "mode": "legacy", "directory": str(directory), "plugins": [str(FIXTURE.parent / "delayed.ts")]})
                if ending == "close":
                    self.send(process, {"id": 2, "op": "close"})
                else:
                    process.stdin.close()
                opened = json.loads(self.line(process, timeout=65))
                self.assertEqual(opened.get("id"), 1)
                self.assertTrue(opened.get("ok"), "pipelined open did not complete successfully")
                if ending == "close":
                    closed = json.loads(self.line(process, timeout=5))
                    self.assertEqual(closed.get("id"), 2)
                    self.assertTrue(closed.get("ok"), "close barrier did not acknowledge after open")
                self.assertEqual(self.wait_exit(process, timeout=65), 0)
                self.assertTrue(marker.is_file(), "delayed constructor cleanup did not finish before exit")

    def test_real_bun_cpu_busy_host_dies_when_supervisor_is_killed(self):
        if sys.platform != "linux":
            self.skipTest("forced-death qualification is Linux-only")
        script = self.work / "cpu-busy.js"
        shutil.copyfile(FIXTURE.parent / "cpu-busy.js", script)
        process = subprocess.Popen(
            [RUST_BIN, "bridge", "--bun", REAL_BUN, "--host", str(script)],
            cwd=self.work,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.children.append(process)
        marker = self.work / "bun-cpu.pid"
        deadline = time.monotonic() + 5
        while not marker.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(marker.exists(), "real Bun host did not publish its PID marker")
        host_pid = int(marker.read_text(encoding="utf-8"))
        original = process_identity(host_pid)
        self.assertIsNotNone(original, "real Bun host PID identity was not available")
        process.kill()
        process.wait(timeout=2)
        self.assertTrue(wait_identity_nonrunning(host_pid, original[0], 5), "real Bun CPU-busy host survived supervisor SIGKILL")


def pid_running(pid):
    record = process_identity(pid)
    return record is not None and record[1] not in ("Z", "X")


def process_identity(pid):
    try:
        stat = Path(f"/proc/{pid}/stat").read_bytes()
    except (FileNotFoundError, ProcessLookupError):
        return None
    closing = stat.rfind(b")")
    if closing < 0:
        return None
    fields = stat[closing + 1 :].split()
    if len(fields) <= 19:
        return None
    return fields[19].decode("ascii"), fields[0].decode("ascii")


def wait_identity_gone(pid, start_time, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        record = process_identity(pid)
        if record is None or record[0] != start_time:
            return True
        time.sleep(0.02)
    return False


def wait_identity_nonrunning(pid, start_time, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        record = process_identity(pid)
        if record is None or record[0] != start_time or record[1] in ("Z", "X"):
            return True
        time.sleep(0.02)
    return False


if __name__ == "__main__":
    unittest.main()
