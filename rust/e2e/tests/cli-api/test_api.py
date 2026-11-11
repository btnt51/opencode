import base64
import hashlib
import http.client
import json
import os
import re
import socket
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
class TestApiReference(unittest.TestCase):
    def test_api(self):
        import test_mcp_list

        inner = test_mcp_list.TestMcpList("test_three_profiles")
        self.addCleanup(lambda: self.assertTrue(inner.doCleanups()))
        inner.setUp()

        inner.profile_roots = {"empty": inner.root / "project"}
        inner.bootstrap = inner.profile_roots["empty"]
        root = inner.root
        artifact_dir = inner.artifact_dir
        bootstrap = inner.bootstrap
        cwd = bootstrap
        inner._configure_environment()
        inner._install_runtime()

        evidence = inner.evidence
        evidence.setdefault("api", {})
        evidence.setdefault("profiles", {}).setdefault("empty", {})["cwd"] = str(cwd)
        evidence["api"].update(
            {
                "argv_prefix": inner.command,
                "runtime": inner.runtime,
                "cwd": str(cwd),
                "environment_keys": sorted(inner.environment),
                "requests": [],
                "results": [],
                "http": [],
            }
        )

        source_preflight = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        source_result = inner._run(source_preflight, cwd=cwd, timeout=30)
        evidence["api"]["source_preflight"] = source_result
        self._persist(inner, artifact_dir, evidence)
        self._assert_process(source_result, timeout=30, exit_code=0, label="source preflight")
        self.assertEqual(source_result["stdout"], "stopped\n")
        self.assertEqual(source_result["stderr"], "")

        version_result = inner._run(inner.command + ["--version"], cwd=cwd, timeout=30)
        evidence["api"]["version_preflight"] = version_result
        self._persist(inner, artifact_dir, evidence)
        self._assert_process(version_result, timeout=30, exit_code=0, label="version preflight")
        self.assertEqual(version_result["stdout"], "opencode vlocal\n")
        self.assertEqual(version_result["stderr"], "")

        config_path = bootstrap / "opencode.json"
        config_before = config_path.read_bytes() if config_path.exists() else None
        evidence["api"]["bootstrap_config_sha256_before"] = (
            hashlib.sha256(config_before).hexdigest() if config_before is not None else None
        )

        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
            service_url = f"http://127.0.0.1:{port}"
            evidence["api"]["service_url"] = service_url
            for args in (
                ["set", "hostname", "127.0.0.1"],
                ["set", "port", str(port)],
                ["set", "password", "mcp-list-test-password"],
            ):
                result = inner._service_command(args, timeout=90)
                evidence["api"]["results"].append({"argv": args, "result": result})
                self._persist(inner, artifact_dir, evidence)
                self._assert_process(result, timeout=90, exit_code=0, label="service setter")

        inner.service_maybe_started = True
        evidence["api"]["service_maybe_started"] = True
        self._persist(inner, artifact_dir, evidence)
        start_result = inner._service_command(["start"], timeout=90)
        evidence["api"]["results"].append({"argv": ["start"], "result": start_result})
        self._persist(inner, artifact_dir, evidence)
        self._assert_process(start_result, timeout=90, exit_code=0, label="service start")
        startup_deadline = time.monotonic() + 90

        status_result = inner._service_status()
        evidence["api"]["service_status"] = status_result
        self._persist(inner, artifact_dir, evidence)
        self._assert_process(status_result, timeout=90, exit_code=0, label="service status")
        self.assertIn(status_result["stdout"], (service_url + "\n", service_url + "/\n"))

        def request(method, path, payload=None, headers=None, timeout=10):
            data = None if payload is None else json.dumps(payload).encode()
            request_headers = {"Authorization": "Basic " + base64.b64encode(b"opencode:mcp-list-test-password").decode()}
            if data is not None:
                request_headers["Content-Type"] = "application/json"
            request_headers.update(headers or {})
            req = urllib.request.Request(service_url + path, data=data, headers=request_headers, method=method)
            started = time.monotonic()
            status = None
            raw = b""
            error = None
            try:
                with urllib.request.urlopen(req, timeout=timeout) as response:
                    status = response.status
                    raw = response.read()
            except http.client.IncompleteRead as exc:
                raw = exc.partial
                error = repr(exc)
            except urllib.error.HTTPError as exc:
                status = exc.code
                try:
                    raw = exc.read()
                except http.client.IncompleteRead as read_error:
                    raw = read_error.partial
                    error = repr(read_error)
                except OSError as read_error:
                    error = repr(read_error)
            except (OSError, TimeoutError) as exc:
                error = repr(exc)
            record = {
                "method": method,
                "path": path,
                "status": status,
                "body": raw.decode("utf-8", errors="replace"),
                "partial_body_base64": base64.b64encode(raw).decode(),
                "error": error,
                "elapsed_seconds": time.monotonic() - started,
            }
            evidence["api"]["http"].append(record)
            self._persist(inner, artifact_dir, evidence)
            if error:
                self.fail("HTTP request failed; details retained in private evidence")
            try:
                parsed = json.loads(raw) if raw else None
            except json.JSONDecodeError:
                self.fail("HTTP response was not valid JSON; response is retained in private evidence")
            return status, parsed, record

        while True:
            remaining = startup_deadline - time.monotonic()
            if remaining <= 0:
                self.fail("API readiness window expired; health responses are retained in private evidence")
            status, health, _ = request("GET", "/api/info", timeout=min(10, remaining))
            valid_health = (
                isinstance(health, dict)
                and isinstance(health.get("version"), str)
                and isinstance(health.get("pid"), int)
                and not isinstance(health.get("pid"), bool)
                and health["pid"] > 0
                and isinstance(health.get("urls"), list)
                and all(isinstance(url, str) for url in health["urls"])
                and service_url in health["urls"]
                and isinstance(health.get("paths"), dict)
                and isinstance(health["paths"].get("tmp"), str)
            )
            if valid_health and status == 200:
                identity = health
                break
            if not (valid_health and status == 503):
                self.fail("API health response was invalid; details are retained in private evidence")
            time.sleep(min(0.2, max(0, startup_deadline - time.monotonic())))

        evidence["api"]["info"] = {key: identity[key] for key in ("version", "pid", "urls")}
        self._persist(inner, artifact_dir, evidence)
        status, openapi, _ = request("GET", "/openapi.json")
        self.assertEqual(status, 200)
        self.assertEqual(openapi["paths"]["/api/session"]["post"]["operationId"], "session.create")
        self.assertEqual(openapi["paths"]["/api/session"]["get"]["operationId"], "session.list")
        self.assertEqual(openapi["paths"]["/api/session/{sessionID}"]["get"]["operationId"], "session.get")

        status, old_response, _ = request(
            "POST",
            "/api/session",
            {"title": "API_OLD", "location": {"directory": str(bootstrap)}},
        )
        self.assertEqual(status, 200)
        old = old_response["data"]

        cli_env = {"OPENCODE_PASSWORD": "mcp-list-test-password"}

        def cli(label, args, extra_env=None):
            result = inner._run(
                inner.command + ["api"] + args,
                cwd=cwd,
                timeout=30,
                extra_env=extra_env,
            )
            evidence["api"]["results"].append(
                {"label": label, "argv": inner.command + ["api"] + args, "cwd": str(cwd), "result": result}
            )
            self._persist(inner, artifact_dir, evidence)
            self._assert_process(result, timeout=30, exit_code=None, label=label)
            return result

        create_payload = {
            "title": "API_OWNED",
            "location": {"directory": str(bootstrap)},
            "metadata": {"fixture": "API_DATA"},
        }
        create_result = cli(
            "API01_CREATE",
            [
                "session.create",
                "--data",
                json.dumps(create_payload),
                "--header",
                "Content-Type: application/json",
                "--header",
                "X-API-Fixture: owned",
            ],
        )
        self._assert_cli_success(create_result)
        created = json.loads(create_result["stdout"])
        self.assertTrue(created["data"]["id"])
        self.assertEqual(created["data"]["title"], "API_OWNED")
        self.assertEqual(created["data"]["location"]["directory"], str(bootstrap))
        self.assertEqual(created["data"]["metadata"], {"fixture": "API_DATA"})
        session_id = created["data"]["id"]

        status, owned_http, _ = request("GET", f"/api/session/{session_id}")
        self.assertEqual(status, 200)
        self.assertEqual(owned_http, created)

        owned_dir = root / "api-outside"
        owned_dir.mkdir()
        status, outside_response, _ = request(
            "POST",
            "/api/session",
            {"title": "API_OUTSIDE", "location": {"directory": str(owned_dir)}},
        )
        self.assertEqual(status, 200)
        outside = outside_response["data"]

        def export(session_id):
            status, body, _ = request("GET", f"/api/experimental/session/{session_id}/export")
            self.assertEqual(status, 200)
            self.assertIn("info", body["data"])
            self.assertIn("messages", body["data"])
            return body["data"]

        old_export = export(old["id"])
        outside_export = export(outside["id"])
        self.assertEqual(old_export["messages"], [])
        self.assertEqual(outside_export["messages"], [])
        self.assertEqual(old_export["info"]["title"], "API_OLD")
        self.assertEqual(outside_export["info"]["title"], "API_OUTSIDE")
        self.assertEqual(old_export["info"]["location"]["directory"], str(bootstrap))
        self.assertEqual(outside_export["info"]["location"]["directory"], str(owned_dir))

        def list_sessions(directory=None):
            parameters = {"parentID": "null", "order": "desc", "limit": "20"}
            if directory is not None:
                parameters["directory"] = str(directory)
            query = urllib.parse.urlencode(parameters)
            status, body, _ = request("GET", "/api/session?" + query)
            self.assertEqual(status, 200)
            return [item["id"] for item in body["data"]]

        self.assertEqual(list_sessions(bootstrap), [session_id, old["id"]])
        self.assertEqual(list_sessions(), [outside["id"], session_id, old["id"]])

        owned_export = export(session_id)
        self.assertEqual(owned_export["messages"], [])
        self.assertEqual(owned_export["info"]["id"], created["data"]["id"])
        self.assertEqual(owned_export["info"]["title"], created["data"]["title"])
        self.assertEqual(
            owned_export["info"]["location"]["directory"], created["data"]["location"]["directory"]
        )
        self.assertEqual(owned_export["info"]["metadata"], created["data"]["metadata"])

        get_result = cli(
            "API02_GET",
            ["--server", service_url, "session.get", "--param", f"sessionID={session_id}"],
            extra_env=cli_env,
        )
        self._assert_cli_success(get_result)
        get_value = json.loads(get_result["stdout"])
        self.assertEqual(get_value, created)

        list_result = cli(
            "API03_LIST",
            [
                "session.list",
                "--param",
                f"directory={bootstrap}",
                "--param",
                "parentID=null",
                "--param",
                "order=desc",
                "--param",
                "limit=1",
            ],
        )
        self._assert_cli_success(list_result)
        listed = json.loads(list_result["stdout"])
        self.assertEqual(listed["data"], [created["data"]])
        self.assertIsInstance(listed["cursor"]["previous"], str)
        self.assertIsInstance(listed["cursor"]["next"], str)

        delete_result = cli("API04_DELETE", ["DELETE", f"/api/session/{session_id}"])
        self._assert_process(delete_result, timeout=30, exit_code=0, label="DELETE")
        self.assertEqual(delete_result["stdout"], "")
        self.assertEqual(delete_result["stderr"], "")

        deleted_snapshots = [export(old["id"]), export(outside["id"])]
        self.assertEqual(deleted_snapshots, [old_export, outside_export])

        not_found_result = cli("API05_NOT_FOUND", ["GET", f"/api/session/{session_id}"])
        self._assert_process(not_found_result, timeout=30, exit_code=1, label="NOTFOUND")
        self.assertEqual(not_found_result["stderr"], "HTTP 404 Not Found\n")
        self._assert_single_trailing_lf(not_found_result["stdout"])
        self.assertEqual(
            json.loads(not_found_result["stdout"]),
            {
                "_tag": "SessionNotFoundError",
                "sessionID": session_id,
                "message": f"Session not found: {session_id}",
            },
        )

        wrong_token = base64.b64encode(b"opencode:wrong-owned-password").decode()
        unauthorized = cli(
            "API06_UNAUTHORIZED",
            ["GET", "/api/info", "--header", f"Authorization: Basic {wrong_token}"],
        )
        self._assert_process(unauthorized, timeout=30, exit_code=1, label="UNAUTHORIZED")
        self.assertEqual(unauthorized["stdout"], "")
        self.assertEqual(unauthorized["stderr"], "HTTP 401 Unauthorized\n")

        expected_diagnostics = [
            ("API07_UNKNOWN_OPERATION", ["fixture.operation.missing"], "Operation not found: fixture.operation.missing"),
            ("MISSING_PARAM", ["session.get"], "Missing path parameter: sessionID"),
            ("BROKEN_HEADER", ["GET", "/api/info", "--header", "BrokenHeader"], "Error: Invalid header, expected name:value: BrokenHeader"),
        ]
        for label, args, diagnostic in expected_diagnostics:
            result = cli(label, args)
            self._assert_process(result, timeout=30, exit_code=1, label=label)
            self.assertEqual(result["stdout"], "")
            sanitized = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", result["stderr"])
            if diagnostic not in sanitized:
                raise AssertionError(f"{label} omitted its expected public diagnostic")

        status, old_after, _ = request("GET", f"/api/experimental/session/{old['id']}/export")
        self.assertEqual(status, 200)
        self.assertEqual(old_after["data"], old_export)
        status, outside_after, _ = request("GET", f"/api/experimental/session/{outside['id']}/export")
        self.assertEqual(status, 200)
        self.assertEqual(outside_after["data"], outside_export)
        self.assertEqual([old_after["data"], outside_after["data"]], deleted_snapshots)
        status, _, _ = request("GET", f"/api/session/{session_id}")
        self.assertEqual(status, 404)
        status, _, _ = request("GET", f"/api/experimental/session/{session_id}/export")
        self.assertEqual(status, 404)

        status, inventory, _ = request(
            "GET",
            "/api/session?parentID=null&order=desc&limit=20",
        )
        self.assertEqual(status, 200)
        self.assertEqual({item["id"] for item in inventory["data"]}, {old["id"], outside["id"]})
        self.assertEqual([item["id"] for item in inventory["data"]], [outside["id"], old["id"]])
        self.assertEqual(list_sessions(), [outside["id"], old["id"]])
        status, active, _ = request("GET", "/api/session/active")
        self.assertEqual(status, 200)
        self.assertEqual(active, {"data": {}})
        status, info_after, _ = request("GET", "/api/info")
        self.assertEqual(status, 200)
        for key in ("version", "pid", "urls"):
            self.assertEqual(info_after[key], identity[key])

        config_after = config_path.read_bytes() if config_path.exists() else None
        self.assertEqual(config_after, config_before)
        evidence["api"]["bootstrap_config_sha256_after"] = (
            hashlib.sha256(config_after).hexdigest() if config_after is not None else None
        )
        evidence["api"]["session_ids"] = {
            "old": old["id"],
            "owned": session_id,
            "outside": outside["id"],
        }
        self._persist(inner, artifact_dir, evidence)

    @staticmethod
    def _assert_process(result, timeout, exit_code, label):
        if not result["process_started"] or not result["reaped"] or result["timed_out"]:
            raise AssertionError(f"{label} did not complete within its process bound")
        if result["signal"] is not None or result["elapsed_seconds"] > timeout:
            raise AssertionError(f"{label} did not complete within its process bound")
        if not isinstance(result["exit"], int):
            raise AssertionError(f"{label} did not report a completed process status")
        if exit_code is not None and result["exit"] != exit_code:
            raise AssertionError(f"{label} returned an unexpected exit status")

    @staticmethod
    def _assert_single_trailing_lf(text):
        if not text.endswith("\n") or text.endswith("\n\n"):
            raise AssertionError("JSON response must end with exactly one LF")

    @staticmethod
    def _assert_cli_success(result):
        if result["exit"] != 0:
            raise AssertionError("CLI call failed; streams are retained in private evidence")
        if result["stderr"]:
            raise AssertionError("CLI call wrote stderr; streams are retained in private evidence")
        TestApiReference._assert_single_trailing_lf(result["stdout"])

    @staticmethod
    def _persist(inner, artifact_dir, evidence):
        evidence_path = artifact_dir / "api-public-evidence.json"
        evidence_path.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n")
        inner.evidence_path = evidence_path
        inner._save_evidence()

