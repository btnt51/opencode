"""Contract-only ordinary PTY integration scenario.

Invoked by the coordinator's isolated loopback-scenario runner. Result output is
sanitized and never includes credentials or server stdout/stderr.
"""

import argparse
import base64
import errno
import hashlib
import json
import os
import platform
import select
import socket
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


class ScenarioFailure(Exception):
    pass


class WebSocket:
    def __init__(self, url: str, credential: str, deadline: float):
        parsed = urllib.parse.urlsplit(url)
        if parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or not parsed.port:
            raise ScenarioFailure("invalid loopback URL")
        self.deadline = deadline
        self.sock = socket.create_connection(("127.0.0.1", parsed.port), timeout=remaining(deadline))
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        auth = base64.b64encode(f"opencode:{credential}".encode()).decode("ascii")
        path = parsed.path + ("?" + parsed.query if parsed.query else "")
        self.sock.sendall((
            f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{parsed.port}\r\n"
            f"Upgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
            f"Sec-WebSocket-Version: 13\r\nAuthorization: Basic {auth}\r\n\r\n"
        ).encode())
        response = self._read_until(b"\r\n\r\n")
        if not response.startswith(b"HTTP/1.1 101"):
            self.sock.close()
            raise ScenarioFailure("websocket upgrade rejected")
        self.status = 101
        self.cursor_numbers = []
        self.buffer = bytearray(response.split(b"\r\n\r\n", 1)[1])

    def _read_until(self, marker: bytes) -> bytes:
        data = bytearray()
        while marker not in data:
            data.extend(self._recv(4096))
        return bytes(data)

    def _recv(self, count: int) -> bytes:
        self.sock.settimeout(remaining(self.deadline))
        data = self.sock.recv(count)
        if not data:
            raise ScenarioFailure("websocket closed")
        return data

    def send_text(self, value: str) -> None:
        data = value.encode()
        mask = os.urandom(4)
        length = len(data)
        header = bytearray([0x81])
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(length.to_bytes(2, "big"))
        else:
            header.append(0x80 | 127)
            header.extend(length.to_bytes(8, "big"))
        header.extend(mask)
        self.sock.sendall(header + bytes(byte ^ mask[index % 4] for index, byte in enumerate(data)))

    def read_text(self) -> str:
        while len(self.buffer) < 2:
            self.buffer.extend(self._recv(4096))
        first, second = self.buffer[0], self.buffer[1]
        self.buffer = self.buffer[2:]
        length = second & 0x7F
        if length == 126:
            while len(self.buffer) < 2:
                self.buffer.extend(self._recv(4096))
            length = int.from_bytes(self.buffer[:2], "big")
            self.buffer = self.buffer[2:]
        elif length == 127:
            while len(self.buffer) < 8:
                self.buffer.extend(self._recv(4096))
            length = int.from_bytes(self.buffer[:8], "big")
            self.buffer = self.buffer[8:]
        if second & 0x80:
            while len(self.buffer) < 4:
                self.buffer.extend(self._recv(4096))
            mask = self.buffer[:4]
            self.buffer = self.buffer[4:]
        else:
            mask = None
        while len(self.buffer) < length:
            self.buffer.extend(self._recv(max(4096, length - len(self.buffer))))
        data = bytes(self.buffer[:length])
        self.buffer = self.buffer[length:]
        if mask:
            data = bytes(byte ^ mask[index % 4] for index, byte in enumerate(data))
        opcode = first & 0x0F
        if opcode == 8:
            raise ScenarioFailure("websocket closed")
        if opcode not in (1, 2):
            return self.read_text()
        if opcode == 2 and data.startswith(b"\x00"):
            try:
                metadata = json.loads(data[1:])
            except (json.JSONDecodeError, UnicodeDecodeError):
                metadata = None
            if (
                isinstance(metadata, dict)
                and set(metadata) == {"cursor"}
                and type(metadata["cursor"]) is int
                and metadata["cursor"] >= 0
            ):
                self.cursor_numbers.append(metadata["cursor"])
                return ""
        return data.decode("utf-8", errors="replace")

    def wait_for(self, token: str) -> str:
        output = ""
        while token not in output:
            output += self.read_text()
        return output

    def close(self) -> None:
        self.sock.close()


def remaining(deadline: float) -> float:
    value = deadline - time.monotonic()
    if value <= 0:
        raise ScenarioFailure("stage deadline exceeded")
    return value


def verify_binding(binding_path: Path, binary_path: Path) -> dict:
    binding = json.loads(binding_path.read_text())
    binary = binding.get("binary", {})
    content = binary_path.read_bytes()
    if platform.system() != "Linux" or platform.machine().lower() not in ("aarch64", "arm64"):
        raise ScenarioFailure("runner host is not Linux ARM64")
    if binding.get("tupleId") != "B01" or binding.get("version") != "2.0.16":
        raise ScenarioFailure("binding identity mismatch")
    if len(content) != binary.get("bytes") or hashlib.sha256(content).hexdigest() != binary.get("sha256"):
        raise ScenarioFailure("binary binding mismatch")
    return {"status": "passed", "bytes": len(content), "sha256": binary["sha256"]}


def request(url: str, credential: str, method: str = "GET", body=None, timeout: float = 8):
    auth = base64.b64encode(f"opencode:{credential}".encode()).decode("ascii")
    headers = {"Authorization": f"Basic {auth}"}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as error:
        return error.code, None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--owned-root", required=True)
    args = parser.parse_args()
    root = Path(args.owned_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    workspace = root / "workspace"
    result = {
        "requirements": {f"OP{number:02d}": "not-run" for number in range(1, 6)},
        "evidence": {},
        "passed": False,
    }
    process = None
    pty = None
    ws = None
    try:
        result["requirements"]["OP01"] = verify_binding(Path(args.binding), Path(args.binary))
        if not workspace.is_dir():
            raise ScenarioFailure("owned workspace is missing")
        credential = os.environ.get("OPENCODE_PASSWORD")
        if not credential:
            raise ScenarioFailure("credential is unavailable")
        root_url, process = start_server(Path(args.binary), workspace, credential, result["evidence"])
        info_status, info = request(root_url + "/api/info", credential)
        result["evidence"]["api_info_status"] = info_status
        result["evidence"]["product_version"] = info.get("version") if isinstance(info, dict) else None
        if info_status != 200 or not isinstance(info, dict) or info.get("version") != "2.0.16":
            raise ScenarioFailure("server version check failed")

        location = urllib.parse.urlencode({"location[directory]": str(workspace)})
        base = f"{root_url}/api/pty?{location}"
        script = "test -t 0 && test -t 1 || exit 91; stty -echo || exit 92; printf 'OPTY_READY\\n'; read marker; printf 'CHILD_INPUT_BEGIN\\n'; printf 'CHILD:%s\\n' \"$marker\"; printf 'CHILD_INPUT_END\\n'; read size1; printf 'CHILD_SIZE_1_BEGIN\\n'; stty size; printf 'CHILD_SIZE_1_END\\n'; read size2; printf 'CHILD_SIZE_2_BEGIN\\n'; stty size; printf 'CHILD_SIZE_2_END\\n'; exit 23"
        status, created = request(base, credential, "POST", {"command": "/bin/sh", "args": ["-c", script], "cwd": str(workspace)})
        result["evidence"]["pty_create_status"] = status
        data = created.get("data", {}) if isinstance(created, dict) else {}
        if status != 200 or not data.get("id") or not data.get("pid") or data.get("status") != "running":
            raise ScenarioFailure("PTY creation contract failed")
        pty = data
        result["evidence"]["child_pid"] = int(pty["pid"])
        parsed = urllib.parse.urlsplit(root_url)
        pty_url = f"{root_url}/api/pty/{urllib.parse.quote(str(pty['id']))}?{location}"
        ws_url = f"http://127.0.0.1:{parsed.port}/api/pty/{urllib.parse.quote(str(pty['id']))}/connect?{location}&cursor=0"
        ws = WebSocket(ws_url, credential, time.monotonic() + 20)
        result["evidence"]["websocket_status"] = ws.status
        first = ws.wait_for("OPTY_READY")
        ready_lines = normalized_lines(first)
        result["evidence"]["ready_output_lines"] = ready_lines
        result["evidence"]["websocket_cursor_numbers"] = list(ws.cursor_numbers)
        if ready_lines != ["OPTY_READY"]:
            raise ScenarioFailure("PTY child readiness output missing")
        ws.send_text("INPUT_MARKER\n")
        input_output = ws.wait_for("CHILD_INPUT_END")
        input_lines = normalized_lines(input_output)
        result["evidence"]["input_output_lines"] = input_lines
        result["evidence"]["websocket_cursor_numbers"] = list(ws.cursor_numbers)
        if input_lines.count("CHILD:INPUT_MARKER") != 1:
            raise ScenarioFailure("PTY child output did not contain submitted input")
        result["requirements"]["OP02"] = "passed"

        for number, rows, cols, marker in ((1, 24, 80, "SIZE_MARKER_1"), (2, 40, 100, "SIZE_MARKER_2")):
            put_status, _ = request(pty_url, credential, "PUT", {"size": {"rows": rows, "cols": cols}})
            result["evidence"][f"resize_{number}_status"] = put_status
            if put_status != 200:
                raise ScenarioFailure(f"PTY resize {number} did not return HTTP 200")
            ws.send_text(marker + "\n")
            output = ws.wait_for(f"CHILD_SIZE_{number}_END")
            expected = f"{rows} {cols}"
            size_lines = exact_lines_between(
                output,
                f"CHILD_SIZE_{number}_BEGIN",
                f"CHILD_SIZE_{number}_END",
            )
            result["evidence"][f"resize_{number}_child_lines"] = size_lines
            result["evidence"]["websocket_cursor_numbers"] = list(ws.cursor_numbers)
            if size_lines != [expected]:
                raise ScenarioFailure(f"PTY child size {number} mismatch")
        result["requirements"]["OP03"] = "passed"

        status_data = None
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            get_status, response = request(pty_url, credential)
            result["evidence"]["pty_get_status"] = get_status
            if get_status == 200 and isinstance(response, dict):
                status_data = response.get("data", {})
                if status_data.get("status") == "exited":
                    break
            time.sleep(0.1)
        if not status_data or status_data.get("status") != "exited" or status_data.get("exitCode") != 23:
            raise ScenarioFailure("PTY natural exit status mismatch")
        result["evidence"]["pty_exit_status"] = status_data.get("status")
        result["evidence"]["pty_exit_code"] = status_data.get("exitCode")
        get_status, retained = request(pty_url, credential)
        result["evidence"]["retained_get_status"] = get_status
        if get_status != 200 or not isinstance(retained, dict) or retained.get("data", {}).get("exitCode") != 23:
            raise ScenarioFailure("PTY exit state was not retained")
        del_status, _ = request(pty_url, credential, "DELETE")
        gone_status, _ = request(pty_url, credential)
        result["evidence"]["delete_status"] = del_status
        result["evidence"]["deleted_get_status"] = gone_status
        if del_status != 204 or gone_status != 404:
            raise ScenarioFailure("PTY deletion contract failed")
        try:
            os.kill(int(pty["pid"]), 0)
            raise ScenarioFailure("PTY child process remains present after deletion")
        except ProcessLookupError:
            pass
        result["evidence"]["child_pid_absent"] = True
        result["requirements"]["OP04"] = "passed"
        ws.close()
        ws = None

        process.stdin.close()
        try:
            code = process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            raise ScenarioFailure("server did not exit after stdin close")
        if code != 0:
            raise ScenarioFailure("server natural exit code mismatch")
        result["evidence"]["server_exit_code"] = code
        result["evidence"]["server_reaped"] = process.returncode == code
        result["evidence"]["server_natural_exit"] = True
        try:
            os.kill(process.pid, 0)
            result["evidence"]["server_pid_absent"] = False
        except ProcessLookupError:
            result["evidence"]["server_pid_absent"] = True
        if not result["evidence"]["server_pid_absent"]:
            raise ScenarioFailure("server process remains present after exit")
        try:
            with socket.create_connection(("127.0.0.1", parsed.port), timeout=1):
                raise ScenarioFailure("server loopback port still accepts connections")
        except OSError as error:
            result["evidence"]["loopback_refusal_errno"] = error.errno
            result["evidence"]["loopback_refusal_errno_name"] = errno.errorcode.get(error.errno, "UNKNOWN")
            if error.errno != errno.ECONNREFUSED:
                raise ScenarioFailure("server loopback did not return connection refused")
        result["requirements"]["OP05"] = "passed"
        result["passed"] = True
        result["reason"] = "all public contract checks passed"
    except Exception as exc:
        result["reason"] = str(exc) if isinstance(exc, ScenarioFailure) else type(exc).__name__
    finally:
        if ws:
            result["evidence"]["websocket_cursor_numbers"] = list(ws.cursor_numbers)
            ws.close()
        if process and process.poll() is None:
            try:
                if process.stdin and not process.stdin.closed:
                    process.stdin.close()
                process.wait(timeout=3)
            except Exception:
                process.kill()
                process.wait()
        if process:
            result["evidence"].setdefault("server_pid", process.pid)
            result["evidence"]["server_exit_code"] = process.returncode
            result["evidence"]["server_reaped"] = process.returncode is not None
            result["evidence"].setdefault("server_natural_exit", False)
            try:
                os.kill(process.pid, 0)
                result["evidence"]["server_pid_absent"] = False
            except ProcessLookupError:
                result["evidence"]["server_pid_absent"] = True
            if process.stdout and not process.stdout.closed:
                process.stdout.close()
    (root / "result.json").write_text(json.dumps(result, sort_keys=True) + "\n")
    return 0 if result["passed"] else 1


def start_server(binary: Path, root: Path, credential: str, evidence: dict):
    env = os.environ.copy()
    env["OPENCODE_PASSWORD"] = credential
    process = subprocess.Popen(
        [str(binary), "serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"],
        cwd=root,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        bufsize=1,
    )
    evidence["server_pid"] = process.pid
    try:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            ready, _, _ = select.select([process.stdout], [], [], min(0.2, remaining(deadline)))
            if not ready:
                if process.poll() is not None:
                    raise ScenarioFailure("server exited before readiness")
                continue
            line = process.stdout.readline()
            try:
                message = json.loads(line)
            except (json.JSONDecodeError, TypeError):
                continue
            url = message.get("url") if isinstance(message, dict) else None
            parsed = urllib.parse.urlsplit(url or "")
            if parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or not parsed.port:
                raise ScenarioFailure("server readiness URL is invalid")
            return url.rstrip("/"), process
        raise ScenarioFailure("server readiness deadline exceeded")
    except Exception:
        if process.stdin and not process.stdin.closed:
            process.stdin.close()
        if process.poll() is None:
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        evidence["server_exit_code"] = process.returncode
        evidence["server_reaped"] = process.returncode is not None
        evidence["server_natural_exit"] = False
        try:
            os.kill(process.pid, 0)
            evidence["server_pid_absent"] = False
        except ProcessLookupError:
            evidence["server_pid_absent"] = True
        if process.stdout and not process.stdout.closed:
            process.stdout.close()
        raise


def normalized_lines(value: str) -> list[str]:
    import re

    value = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", value)
    return value.replace("\r\n", "\n").replace("\r", "\n").splitlines()


def exact_lines_between(value: str, begin: str, end: str) -> list[str]:
    lines = normalized_lines(value)
    if lines.count(begin) != 1 or lines.count(end) != 1:
        raise ScenarioFailure("terminal output markers are not complete unique lines")
    start = lines.index(begin)
    finish = lines.index(end)
    if finish <= start:
        raise ScenarioFailure("terminal output markers are out of order")
    return lines[start + 1 : finish]


if __name__ == "__main__":
    raise SystemExit(main())
