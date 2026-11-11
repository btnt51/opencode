import base64
import json
import os
import socket
import time
import unittest
import urllib.error
import urllib.request
import test_mcp_list


class TestSessionDelete(unittest.TestCase):
    def test_delete_target_and_preserve_other_sessions(self):
        inner = test_mcp_list.TestMcpList("test_three_profiles")
        self.addCleanup(lambda: self.assertIs(inner.doCleanups(), True))
        inner.setUp()
        inner.profile_roots = {"empty": inner.root / "project"}
        inner.bootstrap = inner.profile_roots["empty"]
        inner._configure_environment()
        inner._install_runtime()
        inner.evidence["session_delete"] = {"operations": [], "http": []}
        inner.evidence_path = inner.artifact_dir / "session-delete-public-evidence.json"

        records = inner.evidence["session_delete"]["operations"]
        http_records = inner.evidence["session_delete"]["http"]
        root_env = os.environ
        preflight_argv = json.loads(root_env["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        command = json.loads(root_env["ROOT_TUI_COMMAND_JSON"])

        inner.command = command
        preflight = inner._run(preflight_argv, cwd=inner.bootstrap, timeout=30)
        records.append({"name": "source_status_preflight", "result": preflight})
        inner._save_evidence()
        self.assertEqual(preflight["exit"], 0)
        self.assertEqual(preflight["stdout"], "stopped\n")
        self.assertEqual(preflight["stderr"], "")

        version = inner._run(command + ["--version"], cwd=inner.bootstrap, timeout=30)
        records.append({"name": "version_preflight", "result": version})
        inner._save_evidence()
        self.assertEqual(version["exit"], 0)
        self.assertEqual(version["stdout"], "opencode vlocal\n")
        self.assertEqual(version["stderr"], "")
        inner._save_evidence()

        port_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        port_socket.bind(("127.0.0.1", 0))
        port = port_socket.getsockname()[1]
        for args in (
            ["set", "hostname", "127.0.0.1"],
            ["set", "port", str(port)],
            ["set", "password", "mcp-list-test-password"],
        ):
            result = inner._service_command(args, timeout=90)
            records.append({"name": "service_set", "args": args, "result": result})
            inner._save_evidence()
            self.assertEqual(result["exit"], 0)
        inner.service_maybe_started = True
        port_socket.close()
        started = inner._service_command(["start"], timeout=90)
        records.append({"name": "service_start", "result": started})
        inner._save_evidence()
        self.assertEqual(started["exit"], 0)
        status = inner._service_status()
        records.append({"name": "service_status", "result": status})
        inner._save_evidence()
        self.assertEqual(status["exit"], 0)
        service_url = status["stdout"].removesuffix("\n")
        self.assertEqual(status["stderr"], "")
        self.assertIn(status["stdout"], (f"http://127.0.0.1:{port}\n", f"http://127.0.0.1:{port}/\n"))
        inner._save_evidence()

        def request(method, path, payload=None):
            body = None if payload is None else json.dumps(payload).encode()
            request_obj = urllib.request.Request(
                service_url.rstrip("/") + path,
                data=body,
                method=method,
                headers={
                    "Authorization": "Basic " + base64.b64encode(b"opencode:mcp-list-test-password").decode(),
                    "Content-Type": "application/json",
                },
            )
            record = {"method": method, "path": path}
            started_at = time.monotonic()
            try:
                with urllib.request.urlopen(request_obj, timeout=10) as response:
                    record["status"] = response.status
                    try:
                        response_bytes = response.read()
                        record["body_base64"] = base64.b64encode(response_bytes).decode()
                        record["body"] = response_bytes.decode()
                    except Exception as error:
                        record["read_error"] = repr(error)
                        record["partial_base64"] = base64.b64encode(getattr(error, "partial", b"")).decode()
            except urllib.error.HTTPError as error:
                record["status"] = error.code
                try:
                    response_bytes = error.read()
                    record["body_base64"] = base64.b64encode(response_bytes).decode()
                    record["body"] = response_bytes.decode(errors="replace")
                except Exception as read_error:
                    record["read_error"] = repr(read_error)
                    record["partial_base64"] = base64.b64encode(getattr(read_error, "partial", b"")).decode()
            except urllib.error.URLError as error:
                record["transport_error"] = str(error.reason)
            except TimeoutError as error:
                record["timeout_error"] = repr(error)
            finally:
                record["elapsed_seconds"] = time.monotonic() - started_at
            http_records.append(record)
            inner._save_evidence()
            return record

        def json_body(record):
            self.assertEqual(record.get("status"), 200)
            return json.loads(record["body"])

        def create_session(title):
            response = request("POST", "/api/session", {"title": title, "location": {"directory": str(inner.bootstrap)}})
            self.assertEqual(response["status"], 200)
            return json_body(response)["data"]

        template = create_session("KEEP_TEMPLATE")
        template_export = json_body(request("GET", f"/api/experimental/session/{template['id']}/export"))["data"]
        self.assertEqual(template_export["messages"], [])
        first_time = template["time"]["created"]
        project_info = dict(template_export["info"])
        project_info.update({"id": "ses_sessdelete_target", "title": "DELETE_TARGET", "metadata": {"marker": "SESSION_METADATA"}})
        file_value = {
            "data": "RklMRV9NQVJLRVI=",
            "mime": "text/plain",
            "source": {"type": "uri", "uri": "file:///sessexport-owned"},
            "name": "owned.txt",
            "description": "FILE_DESCRIPTION",
        }

        def messages(prefix):
            return [
                {
                    "id": f"msg_sessdelete_{prefix}_first",
                    "type": "user",
                    "time": {"created": first_time},
                    "text": "TEXT_FIRST",
                    "metadata": {"marker": "MESSAGE_METADATA"},
                    "files": [file_value],
                    "agents": [],
                    "skills": [],
                },
                {
                    "id": f"msg_sessdelete_{prefix}_second",
                    "type": "user",
                    "time": {"created": first_time + 1},
                    "text": "TEXT_SECOND",
                    "files": [],
                    "agents": [],
                    "skills": [],
                },
            ]

        target_messages = messages("target")
        target_import = request("POST", "/api/experimental/session/import", {
            "info": project_info,
            "messages": target_messages,
            "location": {"directory": str(inner.bootstrap)},
        })
        self.assertEqual(target_import["status"], 200)
        target_export = json_body(request("GET", "/api/experimental/session/ses_sessdelete_target/export"))["data"]
        self.assertEqual(target_export["messages"], target_messages)

        child_info = dict(template_export["info"])
        child_info.update({"id": "ses_sessdelete_child", "title": "DELETE_CHILD", "parentID": "ses_sessdelete_target"})
        child_import = request("POST", "/api/experimental/session/import", {
            "info": child_info,
            "messages": [],
            "location": {"directory": str(inner.bootstrap)},
        })
        self.assertEqual(child_import["status"], 200)
        child_export = json_body(request("GET", "/api/experimental/session/ses_sessdelete_child/export"))["data"]
        self.assertEqual(child_export["info"]["parentID"], "ses_sessdelete_target")
        self.assertEqual(child_export["messages"], [])
        child_list = json_body(request("GET", "/api/session?parentID=ses_sessdelete_target&order=desc&limit=20"))["data"]
        self.assertEqual([item["id"] for item in child_list], ["ses_sessdelete_child"])

        sentinel_info = dict(template_export["info"])
        sentinel_info.update({"id": "ses_sessdelete_keep", "title": "KEEP_TYPED", "metadata": {"marker": "SESSION_METADATA"}})
        sentinel_messages = messages("keep")
        sentinel_import = request("POST", "/api/experimental/session/import", {
            "info": sentinel_info,
            "messages": sentinel_messages,
            "location": {"directory": str(inner.bootstrap)},
        })
        self.assertEqual(sentinel_import["status"], 200)
        sentinel_export = json_body(request("GET", "/api/experimental/session/ses_sessdelete_keep/export"))["data"]
        self.assertEqual(sentinel_export["messages"], sentinel_messages)
        top_before = json_body(request("GET", "/api/session?parentID=null&order=desc&limit=20"))["data"]
        self.assertEqual({item["id"] for item in top_before}, {template["id"], "ses_sessdelete_target", "ses_sessdelete_keep"})
        inner._save_evidence()

        identities_before = json_body(request("GET", "/api/info"))
        config_path = inner.bootstrap / "opencode.json"
        config_before = config_path.read_bytes()
        self.assertEqual(json_body(request("GET", "/api/session/active")), {"data": {}})

        expected_top = {template["id"], "ses_sessdelete_keep"}
        for index, expected in enumerate((
            (0, "Session ses_sessdelete_target deleted\n", ""),
            (1, "", "Session not found: ses_sessdelete_target\n"),
        ), start=1):
            result = inner._run(command + ["session", "delete", "ses_sessdelete_target"], cwd=inner.bootstrap, timeout=30)
            records.append({"name": f"delete_{index}", "result": result})
            inner._save_evidence()
            self.assertTrue(result["process_started"])
            self.assertFalse(result["timed_out"])
            self.assertTrue(result["reaped"])
            self.assertEqual((result["exit"], result["stdout"], result["stderr"]), expected)
            for session_id in ("ses_sessdelete_target", "ses_sessdelete_child"):
                self.assertEqual(request("GET", f"/api/session/{session_id}")["status"], 404)
                self.assertEqual(request("GET", f"/api/experimental/session/{session_id}/export")["status"], 404)
            self.assertEqual(json_body(request("GET", f"/api/experimental/session/{template['id']}/export"))["data"], template_export)
            self.assertEqual(json_body(request("GET", "/api/experimental/session/ses_sessdelete_keep/export"))["data"], sentinel_export)
            top_after = json_body(request("GET", "/api/session?parentID=null&order=desc&limit=20"))["data"]
            self.assertEqual({item["id"] for item in top_after}, expected_top)
            self.assertEqual(json_body(request("GET", "/api/session/active")), {"data": {}})
            self.assertEqual(json_body(request("GET", "/api/info")), identities_before)
            self.assertEqual(config_path.read_bytes(), config_before)

        inner._save_evidence()


if __name__ == "__main__":
    unittest.main()
