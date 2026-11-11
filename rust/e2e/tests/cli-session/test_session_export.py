import base64
import hashlib
import http.client
import json
import os
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import unittest
from pathlib import Path

import test_mcp_list


class TestSessionExport(unittest.TestCase):
    def setUp(self):
        self.inner = test_mcp_list.TestMcpList("test_three_profiles")
        self.addCleanup(self._cleanup_inner)
        self.inner.setUp()
        self.inner.profile_roots = {"empty": self.inner.root / "project"}
        self.inner.bootstrap = self.inner.profile_roots["empty"]
        self.inner._configure_environment()
        self.inner._install_runtime()
        self.inner.evidence["session_export"] = {}
        self.inner.evidence_path = self.inner.artifact_dir / "session-export-public-evidence.json"
        self.records = self.inner.evidence["session_export"]
        self._save()

    def _cleanup_inner(self):
        self.assertTrue(self.inner.doCleanups())

    def _save(self):
        self.inner._save_evidence()

    def _record(self, name, value):
        self.records[name] = value
        self._save()

    def _run_record(self, name, argv, cwd, timeout=30, extra_env=None):
        result = self.inner._run(argv, cwd, timeout=timeout, extra_env=extra_env)
        self._record(name, {"argv": argv, "cwd": str(cwd), **result})
        return result

    def _http(self, method, path, payload=None):
        body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode()
        request = urllib.request.Request(
            self.base_url + path,
            data=body,
            method=method,
            headers={
                "Authorization": "Basic " + base64.b64encode(b"opencode:mcp-list-test-password").decode(),
                **({"Content-Type": "application/json"} if body is not None else {}),
            },
        )
        result = {"method": method, "url": self.base_url + path, "body": ""}
        started = time.monotonic()
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                result["status"] = response.status
                try:
                    result["body"] = response.read().decode()
                except http.client.IncompleteRead as partial:
                    result.update(partial_body=partial.partial.decode(errors="replace"), read_error="incomplete response body")
        except urllib.error.HTTPError as error:
            result.update(status=error.code, error=str(error))
            error_body = b""
            try:
                error_body = error.read()
                result["body"] = error_body.decode()
            except http.client.IncompleteRead as body_error:
                available = error_body or body_error.partial
                if available:
                    result["available_body_base64"] = base64.b64encode(available).decode()
                    result["partial_body"] = available.decode(errors="replace")
                result["read_error"] = str(body_error)
            except Exception as body_error:
                if error_body:
                    result["available_body_base64"] = base64.b64encode(error_body).decode()
                    result["partial_body"] = error_body.decode(errors="replace")
                result["read_error"] = str(body_error)
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            result["read_error" if "status" in result else "transport_error"] = str(error)
        result["elapsed_seconds"] = time.monotonic() - started
        record_name = "http_" + str(len([key for key in self.records if key.startswith("http_")]))
        self._record(record_name, result)
        if "read_error" in result or "transport_error" in result:
            raise AssertionError("HTTP request did not complete")
        return result["status"], json.loads(result["body"]) if result["body"] else None

    def test_session_export(self):
        runtime = json.loads(os.environ["ROOT_TUI_SOURCE_RUNTIME_JSON"])
        for field, expected_hash in (("bunfig_path", "bunfig_sha256"), ("tsconfig_path", "tsconfig_sha256")):
            raw = Path(runtime[field]).read_bytes()
            actual_hash = hashlib.sha256(raw).hexdigest()
            self._record("runtime_" + field, {"path": runtime[field], "sha256": actual_hash})
            self.assertEqual(actual_hash, runtime[expected_hash])

        work = self.inner.root / "project"
        for name, runtime_field, hash_field in (
            ("bunfig.toml", "bunfig_path", "bunfig_sha256"),
            ("tsconfig.json", "tsconfig_path", "tsconfig_sha256"),
        ):
            projected = work / name
            self.assertTrue(projected.is_file())
            self.assertEqual(hashlib.sha256(projected.read_bytes()).hexdigest(), runtime[hash_field])
            self.assertEqual(projected.read_bytes(), Path(runtime[runtime_field]).read_bytes())
        self.assertTrue((work / "node_modules").is_symlink())
        self.assertEqual((work / "node_modules").resolve(), Path(runtime["node_modules_path"]).resolve())
        source_status_argv = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        result = self._run_record("source_status_preflight", source_status_argv, work)
        self.assertEqual((result["exit"], result["stdout"], result["stderr"]), (0, "stopped\n", ""))
        version_argv = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"]) + ["--version"]
        result = self._run_record("version_preflight", version_argv, work)
        self.assertEqual((result["exit"], result["stdout"], result["stderr"]), (0, "opencode vlocal\n", ""))

        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        self.inner.service_maybe_started = True
        for args in (
            ["set", "hostname", "127.0.0.1"],
            ["set", "port", str(port)],
            ["set", "password", "mcp-list-test-password"],
        ):
            service_result = self.inner._service_command(args)
            self._record("service_" + "_".join(args[:2]), service_result)
            self.assertEqual(service_result["exit"], 0)
        service_result = self.inner._service_command(["start"])
        self._record("service_start", service_result)
        self.assertEqual(service_result["exit"], 0)
        status_result = self.inner._service_status()
        self._record("service_status", status_result)
        self.assertEqual(status_result["exit"], 0)
        self.base_url = status_result["stdout"].strip().rstrip("/")

        info_before = self._http("GET", "/api/info")
        config_path = work / "opencode.json"
        config_before = config_path.read_bytes() if config_path.exists() else b""
        empty_status, empty_created = self._http(
            "POST", "/api/session", {"title": "EMPTY_EXPORT", "location": {"directory": str(work)}}
        )
        self.assertEqual(empty_status, 200)
        empty_info = empty_created["data"]
        empty_id = empty_info["id"]
        empty_export_status, empty_transfer = self._http(
            "GET", "/api/experimental/session/" + urllib.parse.quote(empty_id, safe="") + "/export"
        )
        self.assertEqual(empty_export_status, 200)
        self.assertEqual(empty_transfer["data"]["messages"], [])

        template_status, template_response = self._http(
            "GET", "/api/experimental/session/" + urllib.parse.quote(empty_id, safe="") + "/export"
        )
        self.assertEqual(template_status, 200)
        template = template_response["data"]["info"]
        session_info = dict(template)
        session_info.update(id="ses_sessexport_nonempty", title="NONEMPTY_EXPORT", metadata={"marker": "SESSION_METADATA"})
        timestamp = template["time"]["created"]
        fixture_file = {
            "data": "RklMRV9NQVJLRVI=",
            "mime": "text/plain",
            "source": {"type": "uri", "uri": "file:///sessexport-owned"},
            "name": "owned.txt",
            "description": "FILE_DESCRIPTION",
        }
        messages = [
            {
                "id": "msg_sessexport_first", "type": "user", "time": {"created": timestamp},
                "text": "TEXT_FIRST", "metadata": {"marker": "MESSAGE_METADATA"}, "files": [fixture_file],
                "agents": [], "skills": [],
            },
            {
                "id": "msg_sessexport_second", "type": "user", "time": {"created": timestamp + 1},
                "text": "TEXT_SECOND", "files": [], "agents": [], "skills": [],
            },
        ]
        import_status, imported = self._http(
            "POST", "/api/experimental/session/import",
            {"info": session_info, "messages": messages, "location": {"directory": str(work)}},
        )
        self._record("seed_import", {"status": import_status, "response": imported, "fixture": {"info": session_info, "messages": messages}})
        self.assertEqual(import_status, 200)
        session_id = imported["data"]["id"]
        canonical_status, canonical_response = self._http(
            "GET", "/api/experimental/session/" + urllib.parse.quote(session_id, safe="") + "/export"
        )
        self.assertEqual(canonical_status, 200)
        canonical = canonical_response["data"]
        canonical_messages = canonical["messages"]
        self._record("canonical_seed", canonical)
        self.assertEqual([message["id"] for message in canonical_messages], ["msg_sessexport_first", "msg_sessexport_second"])
        self.assertEqual([message["type"] for message in canonical_messages], ["user", "user"])
        self.assertEqual([message["time"]["created"] for message in canonical_messages], [timestamp, timestamp + 1])
        self.assertEqual([message["text"] for message in canonical_messages], ["TEXT_FIRST", "TEXT_SECOND"])
        self.assertEqual(canonical_messages[0]["metadata"], {"marker": "MESSAGE_METADATA"})
        self.assertEqual(canonical["info"]["id"], "ses_sessexport_nonempty")
        self.assertEqual(canonical["info"]["title"], "NONEMPTY_EXPORT")
        self.assertEqual(canonical["info"]["metadata"], {"marker": "SESSION_METADATA"})
        self.assertEqual(canonical_messages[0]["files"], [fixture_file])
        self.assertEqual(canonical_messages[0]["agents"], [])
        self.assertEqual(canonical_messages[0]["skills"], [])
        self.assertEqual(canonical_messages[1]["files"], [])
        self.assertEqual(canonical_messages[1]["agents"], [])
        self.assertEqual(canonical_messages[1]["skills"], [])

        project_id = canonical["info"]["projectID"]
        project_query = urllib.parse.urlencode({"project": project_id, "parentID": "null", "order": "desc", "limit": 20})
        list_before_status, list_before = self._http("GET", "/api/session?" + project_query)
        self.assertEqual(list_before_status, 200)
        self._record("sessions_before", list_before)
        before_ids = [item["id"] for item in list_before["data"]]
        self.assertEqual(sorted(before_ids), sorted([empty_id, session_id]))
        preservation_before = {}
        for target in (empty_id, session_id):
            detail_status, detail = self._http("GET", "/api/session/" + urllib.parse.quote(target, safe=""))
            self.assertEqual(detail_status, 200)
            preservation_before[target] = detail
        self._record("preservation_before", preservation_before)
        command = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"])
        calls = (
            ("raw_empty", empty_id, False),
            ("raw_seed", session_id, False),
            ("sanitized_seed", session_id, True),
            ("missing", "ses_sessexport_missing", False),
        )
        outputs = {}
        for name, target, sanitize in calls:
            argv = command + ["session", "export", target] + (["--sanitize"] if sanitize else [])
            outputs[name] = self._run_record(name, argv, work)

        raw_empty = outputs["raw_empty"]
        self.assertEqual((raw_empty["exit"], raw_empty["stderr"]), (0, ""))
        self.assertEqual(raw_empty["stdout"], json.dumps(empty_transfer["data"], indent=2, ensure_ascii=False) + "\n")
        raw_seed = outputs["raw_seed"]
        self.assertEqual((raw_seed["exit"], raw_seed["stderr"]), (0, ""))
        self.assertEqual(raw_seed["stdout"], json.dumps(canonical, indent=2, ensure_ascii=False) + "\n")
        sanitized = outputs["sanitized_seed"]
        self.assertEqual((sanitized["exit"], sanitized["stderr"]), (0, ""))
        expected_sanitized = json.loads(json.dumps(canonical))
        expected_sanitized["info"]["title"] = f"[redacted:session-title:{session_id}]"
        expected_sanitized["info"]["location"]["directory"] = f"/[redacted:session-directory:{session_id}]"
        expected_sanitized["info"]["metadata"] = {"redacted": f"session-metadata:{session_id}"}
        expected_sanitized["messages"][0]["text"] = "[redacted:text:msg_sessexport_first]"
        expected_sanitized["messages"][0]["metadata"] = {"redacted": "message-metadata:msg_sessexport_first"}
        expected_sanitized["messages"][1]["text"] = "[redacted:text:msg_sessexport_second]"
        expected_sanitized["messages"][0]["files"][0].update(
            data="", source={"type": "inline"}, name="[redacted:file-name:0]", description="[redacted:file-description:0]"
        )
        self.assertEqual(sanitized["stdout"], json.dumps(expected_sanitized, indent=2, ensure_ascii=False) + "\n")
        missing = outputs["missing"]
        self.assertEqual((missing["exit"], missing["stdout"], missing["stderr"]), (1, "", "Session not found: ses_sessexport_missing\n"))

        missing_status, missing_response = self._http("GET", "/api/session/ses_sessexport_missing")
        self.assertEqual(missing_status, 404)
        for target, expected in ((empty_id, empty_transfer["data"]), (session_id, canonical)):
            export_status, export_after = self._http(
                "GET", "/api/experimental/session/" + urllib.parse.quote(target, safe="") + "/export"
            )
            self.assertEqual(export_status, 200)
            self.assertEqual(export_after["data"], expected)
        list_after_status, list_after = self._http("GET", "/api/session?" + project_query)
        self.assertEqual(list_after_status, 200)
        self._record("sessions_after", list_after)
        ids = [item["id"] for item in list_after["data"]]
        self.assertEqual(sorted(ids), sorted([empty_id, session_id]))
        for target in (empty_id, session_id):
            detail_status, detail = self._http("GET", "/api/session/" + urllib.parse.quote(target, safe=""))
            self.assertEqual(detail_status, 200)
            self.assertEqual(detail, preservation_before[target])
            self._record("preserved_" + target, detail)
        info_after = self._http("GET", "/api/info")
        self.assertEqual(info_after, info_before)
        active_status, active = self._http("GET", "/api/session/active")
        self.assertEqual((active_status, active), (200, {"data": {}}))
        self.assertEqual(config_path.read_bytes() if config_path.exists() else b"", config_before)
        self._save()
