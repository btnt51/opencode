import base64
import datetime as dt
import hashlib
import http.client
import json
import os
import socket
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import test_mcp_list


class TestStats(unittest.TestCase):
    def test_stats(self):
        execution_start = dt.datetime.now(dt.timezone.utc)
        inner = test_mcp_list.TestMcpList("test_three_profiles")
        self.inner = inner
        self.addCleanup(self._cleanup_inner)
        inner.setUp()
        inner.profile_roots = {"empty": inner.root / "project"}
        inner.bootstrap = inner.profile_roots["empty"]
        inner._configure_environment()
        inner._install_runtime()

        self.root = inner.root
        self.artifact_dir = Path(os.environ["ROOT_TUI_ARTIFACT_DIR"])
        self.artifact_dir.mkdir(parents=True, exist_ok=True)
        self.evidence_path = self.artifact_dir / "stats-public-evidence.json"
        self.evidence = inner.evidence
        self.stats_evidence = {
            "task": "M0.20",
            "fixture_sha256": hashlib.sha256(Path(os.environ["ROOT_STATS_FIXTURE_PATH"]).read_bytes()).hexdigest(),
            "oracles_sha256": hashlib.sha256(Path(os.environ["ROOT_STATS_ORACLES_PATH"]).read_bytes()).hexdigest(),
            "operations": [],
        }
        self.evidence["stats"] = self.stats_evidence
        self.fixture = json.loads(Path(os.environ["ROOT_STATS_FIXTURE_PATH"]).read_text())
        self.oracles = json.loads(Path(os.environ["ROOT_STATS_ORACLES_PATH"]).read_text())
        self._save()

        config_path = inner.bootstrap / "opencode.json"
        self.config_snapshots = {str(config_path): config_path.read_bytes()}
        self._event("fixture_read", case_name="bootstrap_opencode_config",
                    path=str(config_path), sha256=hashlib.sha256(self.config_snapshots[str(config_path)]).hexdigest())

        self._preflight("source_status", json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"]),
                        "stopped\n", 0)
        command = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"])
        self.command = command
        self._preflight("version", command + ["--version"], "opencode vlocal\n", 0)

        anchor = self._anchor(execution_start)
        self.evidence["calendar"] = anchor
        self._save()
        project_a = self.fixture["projects"][0]
        project_b = self.fixture["projects"][1]
        dirs = {"A": inner.bootstrap, "B": inner.root / "outside"}
        for project in (project_a, project_b):
            path = dirs[project["key"]]
            path.mkdir(parents=True, exist_ok=True)
            marker = path / "STATS_FIXTURE_MARKER.txt"
            marker.write_text(project["marker"] + "\n")
            self._event("fixture_write", case_name=f"project_{project['key']}_marker", path=str(marker),
                        sha256=hashlib.sha256(marker.read_bytes()).hexdigest())
            self._git(path, ["init", "-b", "v2"])
            self._git(path, ["add", "STATS_FIXTURE_MARKER.txt"])
            self._git(path, ["-c", "user.name=StatsFixture", "-c", "user.email=stats@example.invalid",
                             "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null",
                             "commit", "-m", project["marker"]])

        self.port_socket = socket.socket()
        self.addCleanup(self._close_socket, "port_socket")
        self.port_socket.bind(("127.0.0.1", 0))
        self.port = self.port_socket.getsockname()[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self._event("socket_reserve", case_name="service_port", host="127.0.0.1", port=self.port)
        self.refused_socket = socket.socket()
        self.addCleanup(self._close_socket, "refused_socket")
        self.refused_socket.bind(("127.0.0.1", 0))
        self.refused_url = f"http://127.0.0.1:{self.refused_socket.getsockname()[1]}"
        self._event("socket_reserve", case_name="refused_endpoint", host="127.0.0.1",
                    port=self.refused_socket.getsockname()[1])
        self._service(["set", "hostname", "127.0.0.1"])
        self._service(["set", "port", str(self.port)])
        self._service(["set", "password", "mcp-list-test-password"])
        self.port_socket.close()
        self.port_socket = None
        inner.service_maybe_started = True
        self._service(["start"], expected_stdout=self.base_url + "\n")
        self._service_status()
        self._wait_health()

        project_ids = {}
        for key, path in dirs.items():
            result = self._http("GET", "/api/location?" + urllib.parse.urlencode({"location[directory]": str(path)}))
            self.assertEqual(result["status"], 200)
            project_ids[key] = result["json"]["project"]["id"]
            self.assertEqual(result["json"]["directory"], str(path))
        self.assertNotEqual(project_ids["A"], project_ids["B"])
        self.project_ids = project_ids

        empty = self._cli("EMPTY", anchor=anchor)
        self._assert_case("EMPTY", empty, anchor=anchor)

        templates = {}
        for key in ("A", "B"):
            location = dirs[key]
            response = self._http("POST", "/api/session", {
                "title": self.fixture["import"]["template_create"]["body"]["title"],
                "location": {"directory": str(location)},
            })
            self.assertEqual(response["status"], 200)
            info = response["json"]["data"]
            export = self._http("GET", f"/api/experimental/session/{info['id']}/export")
            self.assertEqual(export["status"], 200)
            self.assertEqual(export["json"]["data"]["messages"], [])
            templates[key] = export["json"]["data"]["info"]
        self.templates = templates
        self.template_exports = {}
        for key, info in templates.items():
            export = self._http("GET", f"/api/experimental/session/{info['id']}/export")
            self.assertEqual(export["status"], 200)
            self.template_exports[info["id"]] = export["json"]["data"]

        ids = ["ses_stats_" + record["name"] for record in self.fixture["records"]]
        before = self._http("GET", "/api/session?" + urllib.parse.urlencode({"parentID": "null", "order": "desc", "limit": "20"}))
        self.assertEqual(before["status"], 200)
        self.assertFalse(set(ids) & {item["id"] for item in before["json"]["data"]})
        self.evidence["before_import_ids"] = [item["id"] for item in before["json"]["data"]]
        self._save()

        for record in self.fixture["records"]:
            project = record["project"]
            info = json.loads(json.dumps(templates[project]))
            info["id"] = "ses_stats_" + record["name"]
            info["title"] = "STATS_" + record["name"]
            timestamp = self._fixture_time(record["at"], anchor)
            messages = self._messages(record, timestamp)
            response = self._http("POST", "/api/experimental/session/import", {
                "info": info,
                "messages": messages,
                "location": {"directory": str(dirs[project])},
            })
            self.assertEqual(response["status"], 200)
            exported = self._http("GET", f"/api/experimental/session/{info['id']}/export")
            self.assertEqual(exported["status"], 200)
            expected_info = json.loads(json.dumps(info))
            expected_info.get("time", {}).pop("updated", None)
            self._assert_subset(expected_info, exported["json"]["data"]["info"])
            self._assert_messages(messages, exported["json"]["data"]["messages"])
            self.evidence.setdefault("seed_exports", {})[info["id"]] = exported["json"]["data"]
            self._save()

        for name in ("CURRENT", "TODAY", "YEAR_PROJECT", "ALL_PROJECT", "MODELS", "TOOLS", "COST", "FULL_LIMIT", "REFUSED"):
            health_before = self._health()
            before_time = time.time()
            result = self._cli(name, anchor=anchor)
            after_time = time.time()
            self._assert_case(name, result, anchor=anchor, before=before_time, after=after_time)
            for sid, canonical in self.evidence["seed_exports"].items():
                current = self._http("GET", f"/api/experimental/session/{sid}/export")
                self.assertEqual(current["status"], 200)
                self.assertEqual(current["json"]["data"], canonical)
            for sid, canonical in self.template_exports.items():
                current = self._http("GET", f"/api/experimental/session/{sid}/export")
                self.assertEqual(current["status"], 200)
                self.assertEqual(current["json"]["data"], canonical)
            inventory = self._http("GET", "/api/session?" + urllib.parse.urlencode({"parentID": "null", "order": "desc", "limit": "20"}))
            self.assertEqual(inventory["status"], 200)
            self.assertEqual({item["id"] for item in inventory["json"]["data"]},
                             {item["id"] for item in before["json"]["data"]} | set(ids))
            for filename, snapshot in self.config_snapshots.items():
                self.assertEqual(Path(filename).read_bytes(), snapshot)
            active = self._http("GET", "/api/session/active")
            self.assertEqual(active["status"], 200)
            self.assertEqual(active["json"], {"data": {}})
            self.assertEqual(self._health(), health_before)
            self._save()
        self.assertEqual(self._anchor()["date"], anchor["date"])

    def _save(self):
        self.inner.evidence = self.evidence
        self.inner._save_evidence()
        self.evidence_path.write_text(json.dumps(self.evidence, indent=2, ensure_ascii=False) + "\n")

    def _event(self, operation_kind, case_name=None, **fields):
        self.stats_evidence["operations"].append({"operation_kind": operation_kind,
                                                    "case_name": case_name, **fields})
        self._save()

    def _cleanup_inner(self):
        try:
            result = self.inner.doCleanups()
            if hasattr(self, "stats_evidence"):
                self.evidence = self.inner.evidence
                self.stats_evidence = self.evidence.setdefault("stats", self.stats_evidence)
                self.stats_evidence["cleanup_result"] = {"returned": result}
                self._save()
        except BaseException as exc:
            if hasattr(self, "stats_evidence"):
                self.evidence = self.inner.evidence
                self.stats_evidence = self.evidence.setdefault("stats", self.stats_evidence)
                self.stats_evidence["cleanup_result"] = {"error_type": type(exc).__name__, "error": str(exc)}
                self._save()
            raise
        self.assertTrue(result)

    def _close_socket(self, attribute):
        sock = getattr(self, attribute, None)
        if sock is None:
            return
        error = None
        try:
            sock.close()
        except OSError as exc:
            error = str(exc)
        setattr(self, attribute, None)
        if hasattr(self, "stats_evidence"):
            self._event("cleanup", case_name=attribute, error=error)

    def _preflight(self, name, argv, expected_stdout, expected_exit):
        result = self.inner._run(argv, cwd=self.inner.bootstrap, timeout=30)
        self._event("preflight", case_name=name, argv=argv, cwd=str(self.inner.bootstrap), result=result)
        self._assert_process(result, expected_exit=expected_exit, timeout=30)
        self.assertEqual(result["stdout"], expected_stdout)
        self.assertEqual(result["stderr"], "")

    def _git(self, cwd, args):
        argv = ["git", "-C", str(cwd), *args]
        result = self.inner._run(argv, cwd=self.inner.bootstrap, timeout=30,
                                 extra_env={"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"})
        self._event("git", case_name=f"{cwd.name}_{args[0]}", argv=argv,
                    cwd=str(self.inner.bootstrap), result=result)
        self._assert_process(result, expected_exit=0, timeout=30)

    def _assert_process(self, result, expected_exit, timeout):
        self.assertTrue(result["process_started"])
        self.assertTrue(result["reaped"])
        self.assertFalse(result["timed_out"])
        self.assertIsNone(result["signal"])
        self.assertEqual(result["exit"], expected_exit)
        self.assertLessEqual(result["elapsed_seconds"], timeout)

    def _service(self, args, expected_stdout=""):
        result = self.inner._service_command(args, timeout=90)
        self._event("service", case_name=args[-1], args=args, result=result)
        self._assert_process(result, expected_exit=0, timeout=90)
        self.assertEqual(result["stdout"], expected_stdout)
        self.assertEqual(result["stderr"], "")

    def _service_status(self):
        result = self.inner._service_status()
        self._event("service_status", case_name="status", result=result)
        self._assert_process(result, expected_exit=0, timeout=90)
        self.assertEqual(result["stdout"], self.base_url + "\n")
        self.assertEqual(result["stderr"], "")

    def _http(self, method, path, body=None, timeout=10):
        started = time.monotonic()
        url = self.base_url + path
        data = None if body is None else json.dumps(body, separators=(",", ":")).encode()
        token = base64.b64encode(b"opencode:mcp-list-test-password").decode()
        request = urllib.request.Request(url, data=data, method=method, headers={"Authorization": "Basic " + token,
                                 "Content-Type": "application/json"})
        status, raw, error, partial = None, b"", None, b""
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                status = response.status
                raw = response.read()
        except urllib.error.HTTPError as exc:
            status = exc.code
            try:
                raw = exc.read()
            except http.client.IncompleteRead as read_error:
                partial = read_error.partial or b""
                raw = partial
                error = f"{type(read_error).__name__}: {read_error}"
            except http.client.HTTPException as read_error:
                error = f"{type(read_error).__name__}: {read_error}"
            except OSError as read_error:
                partial = getattr(read_error, "partial", b"") or b""
                raw = partial
                error = f"{type(read_error).__name__}: {read_error}"
        except http.client.IncompleteRead as read_error:
            partial = read_error.partial or b""
            raw = partial
            error = f"{type(read_error).__name__}: {read_error}"
        except http.client.HTTPException as read_error:
            error = f"{type(read_error).__name__}: {read_error}"
        except (OSError, TimeoutError) as exc:
            partial = getattr(exc, "partial", b"") or b""
            raw = partial
            error = f"{type(exc).__name__}: {exc}"
        elapsed = time.monotonic() - started
        record = {"method": method, "url": url, "status": status,
                  "request_body_b64": None if data is None else base64.b64encode(data).decode("ascii"),
                  "body_b64": base64.b64encode(raw).decode("ascii"),
                  "partial_b64": base64.b64encode(partial).decode("ascii") if partial else None,
                  "error": error, "elapsed_seconds": elapsed, "completed_monotonic": time.monotonic(),
                  "completed_at_utc": dt.datetime.now(dt.timezone.utc).isoformat()}
        self._event("http", case_name=f"{method} {path}", **record)
        self.assertLessEqual(elapsed, timeout)
        if error is not None:
            self.fail(f"HTTP {method} {path} failed after retained response evidence")
        decoded = None
        if raw:
            try:
                decoded = json.loads(raw)
            except (ValueError, UnicodeDecodeError):
                pass
        return {"status": status, "raw": raw, "json": decoded, "error": error}

    def _health(self):
        response = self._http("GET", "/api/info")
        self.assertEqual(response["status"], 200)
        value = response["json"]
        self._assert_health_payload(value)
        return value

    def _assert_health_payload(self, value):
        self.assertIsInstance(value, dict)
        self.assertEqual(value["version"], "local")
        self.assertIsInstance(value["pid"], int)
        self.assertGreater(value["pid"], 0)
        self.assertIsInstance(value["urls"], list)
        self.assertIn(self.base_url, value["urls"])
        self.assertIsInstance(value["paths"]["tmp"], str)

    def _wait_health(self):
        end = time.monotonic() + 90
        last = None
        while time.monotonic() < end:
            remaining = end - time.monotonic()
            last = self._http("GET", "/api/info", timeout=min(10, remaining))
            if last["status"] == 200:
                self._assert_health_payload(last["json"])
                return
            self.assertEqual(last["status"], 503)
            self._assert_health_payload(last["json"])
            time.sleep(min(0.25, max(0, end - time.monotonic())))
        self.fail(f"HTTP readiness expired; last public response status={last['status'] if last else None}")

    def _anchor(self, now=None):
        now = now or dt.datetime.now(dt.timezone.utc)
        date = now.date()
        self.assertGreater(date, dt.date(date.year, 1, 2))
        midnight = dt.datetime.combine(date, dt.time.min, tzinfo=dt.timezone.utc)
        jan = dt.datetime(date.year, 1, 1, tzinfo=dt.timezone.utc)
        old = dt.datetime(date.year - 1, 12, 31, tzinfo=dt.timezone.utc)
        return {"date": date.isoformat(), "year": date.year, "midnight_ms": int(midnight.timestamp() * 1000),
                "jan_ms": int(jan.timestamp() * 1000), "old_ms": int(jan.timestamp() * 1000) - 1,
                "jan_previous_ms": int(dt.datetime(date.year - 1, 1, 1, tzinfo=dt.timezone.utc).timestamp() * 1000),
                "yesterday": (date - dt.timedelta(days=1)).isoformat(), "old_date": old.date().isoformat()}

    def _fixture_time(self, label, anchor):
        values = {"OLD": anchor["jan_ms"] - 1, "EDGE": anchor["midnight_ms"] - 1,
                  "TODAY": anchor["midnight_ms"], "LATE": anchor["midnight_ms"] + 1,
                  "FUTURE": int(dt.datetime(anchor["year"] + 1, 1, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)}
        return values[label]

    def _messages(self, record, timestamp):
        name = record["name"]
        k = record["K"]
        template = self.fixture["message_templates"]
        user = {"id": template["user"]["id"].replace("NAME", name), "type": "user",
                "time": {"created": timestamp}, "text": template["user"]["text"].replace("NAME", name)}
        parts = []
        for index, tool in enumerate(record["tools"], start=1):
            definition = self.fixture["tool_templates"][tool["status"]]
            item = json.loads(json.dumps(definition))
            item["id"] = item["id"].replace("NAME", name).replace("N", str(index))
            item["name"] = tool["name"]
            item["time"]["created"] = timestamp
            item["time"]["ran"] = timestamp
            if tool["status"] != "running":
                item["time"]["completed"] = timestamp + tool["duration"]
            parts.append(item)
        assistant = {"id": template["assistant"]["id"].replace("NAME", name), "type": "assistant",
                     "agent": "stats-fixture", "model": {"providerID": "stats", "id": record["model"]},
                     "time": {"created": timestamp, "completed": timestamp + 1000}, "content": parts,
                     "finish": "stop", "tokens": {"input": 10 * k, "output": 2 * k, "reasoning": k,
                     "cache": {"read": 3 * k, "write": 4 * k}}, "cost": k}
        for index, part in enumerate(assistant["content"], start=1):
            part["id"] = f"tool_{name}_{index}"
        return [user, assistant]

    def _assert_messages(self, expected, actual):
        actual_by_id = {message["id"]: message for message in actual}
        self.assertEqual(set(actual_by_id), {message["id"] for message in expected})
        for message in expected:
            self._assert_subset(message, actual_by_id[message["id"]])

    def _assert_subset(self, expected, actual):
        if isinstance(expected, dict):
            self.assertIsInstance(actual, dict)
            for key, value in expected.items():
                self.assertIn(key, actual)
                self._assert_subset(value, actual[key])
            return
        if isinstance(expected, list):
            self.assertIsInstance(actual, list)
            self.assertEqual(len(actual), len(expected))
            for expected_item, actual_item in zip(expected, actual):
                self._assert_subset(expected_item, actual_item)
            return
        self.assertEqual(actual, expected)

    def _cli(self, name, anchor):
        command = next(item for item in self.fixture["commands"] if item["name"] == name)
        values = {"$U": self.base_url, "$Y_MINUS_1": str(anchor["year"] - 1),
                  "$A_ID": self.project_ids["A"], "$REFUSED_URL": self.refused_url}
        suffix = [values.get(arg, arg) for arg in command["argv_suffix"]]
        before = time.time()
        result = self.inner._run(self.command + suffix, cwd=self.inner.bootstrap, timeout=30,
                                 extra_env=command["extra_env"])
        after = time.time()
        self._event("cli", case_name=name, argv=self.command + suffix, before=before, after=after, result=result)
        return {"result": result, "before": before, "after": after}

    def _assert_case(self, name, captured, anchor, before=None, after=None):
        case = self.oracles["cases"][name]
        result = captured["result"] if "result" in captured else captured
        self._assert_process(result, expected_exit=case["exit"], timeout=30)
        expected_out = case.get("stdout_template", "")
        expected_err = case.get("stderr_template", "")
        replacements = {"{Y}": str(anchor["year"]), "{D}": anchor["date"],
                        "{D_MINUS_1}": anchor["yesterday"], "{OLD_DATE}": anchor["old_date"],
                        "$D": anchor["date"], "$D_MINUS_1": anchor["yesterday"],
                        "$OLD_DATE": anchor["old_date"],
                        "{REFUSED_URL}": self.refused_url}
        expected_out = self._replace(expected_out, replacements)
        expected_err = self._replace(expected_err, replacements)
        self.assertEqual(result["stderr"], expected_err)
        if "json_template" in case:
            actual = json.loads(result["stdout"])
            expected = json.loads(json.dumps(case["json_template"]))
            self._replace_tree(expected, replacements)
            if "$COMMAND_NOW_PLUS_1" in str(expected):
                expected_from = expected["range"]["from"]
                self.assertEqual(actual["range"]["from"], expected_from)
                self.assertIsInstance(actual["range"]["to"], int)
                self.assertGreaterEqual(actual["range"]["to"] - 1, int(before * 1000))
                self.assertLessEqual(actual["range"]["to"] - 1, int(after * 1000))
                expected["range"]["to"] = actual["range"]["to"]
            if "tools" in actual and "usage" in actual["tools"]:
                calls = [item["calls"] for item in actual["tools"]["usage"]]
                self.assertEqual(calls, sorted(calls, reverse=True))
                actual_for_compare = json.loads(json.dumps(actual))
                actual_for_compare["tools"]["usage"] = sorted(actual_for_compare["tools"]["usage"],
                                                                   key=lambda item: item["name"])
                expected["tools"]["usage"] = sorted(expected["tools"]["usage"], key=lambda item: item["name"])
            else:
                actual_for_compare = actual
            self.assertEqual(actual_for_compare, expected)
            self.assertEqual(result["stdout"], json.dumps(actual, indent=2, ensure_ascii=False) + "\n")
        else:
            self.assertEqual(result["stdout"], expected_out)

    def _replace_tree(self, value, mapping):
        if isinstance(value, dict):
            for key in list(value):
                value[key] = self._replace_tree(value[key], mapping)
            return value
        if isinstance(value, list):
            return [self._replace_tree(item, mapping) for item in value]
        if isinstance(value, str):
            if value == "$J":
                return self.evidence["calendar"]["jan_ms"]
            if value == "$M":
                return self.evidence["calendar"]["midnight_ms"]
            if value == "$OLD":
                return self.evidence["calendar"]["old_ms"]
            if value == "$JAN_PREVIOUS":
                return self.evidence["calendar"]["jan_previous_ms"]
            return self._replace(value, mapping)
        return value

    def _replace(self, value, mapping):
        for key, replacement in sorted(mapping.items(), key=lambda item: len(item[0]), reverse=True):
            value = value.replace(key, replacement)
        return value
