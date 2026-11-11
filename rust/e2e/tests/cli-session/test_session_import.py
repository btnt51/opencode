"""Public CLI and HTTP contract for session import."""

from __future__ import annotations

import base64
import hashlib
import http.server
import json
import os
import socket
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import test_mcp_list


class TestSessionImport(unittest.TestCase):
    def test_session_import(self):
        inner = test_mcp_list.TestMcpList("test_three_profiles")
        self.addCleanup(lambda: self.assertTrue(inner.doCleanups()))
        inner.setUp()
        inner.profile_roots = {"empty": inner.root / "project"}
        inner.bootstrap = inner.profile_roots["empty"]
        inner._configure_environment()
        inner._install_runtime()
        evidence = {
            "commands": [],
            "http": [],
            "fixture": {},
            "assertions": [],
        }
        inner.evidence["session_import"] = evidence
        inner.evidence_path = inner.artifact_dir / "session-import-public-evidence.json"
        private_stderr_path = inner.artifact_dir / "session-import-private-stderr.json"
        private_http_path = inner.artifact_dir / "session-import-private-http.json"
        private_cli_path = inner.artifact_dir / "session-import-private-cli-results.json"
        private_stderr = []
        private_http = []
        private_cli_results = []
        config_path = inner.bootstrap / "opencode.json"
        config_bytes = config_path.read_bytes() if config_path.exists() else None

        def save():
            inner._save_evidence()

        def public_lifecycle(value, stderr_context=False):
            if isinstance(value, str) and stderr_context:
                return {
                    "private_stderr_bytes": len(value.encode()),
                    "private_stderr_sha256": hashlib.sha256(value.encode()).hexdigest(),
                }
            if isinstance(value, dict):
                return {
                    key: public_lifecycle(item, stderr_context or key == "stderr")
                    for key, item in value.items()
                }
            if isinstance(value, list):
                return [public_lifecycle(item, stderr_context) for item in value]
            return value

        def public_http(method, url, payload=None):
            body = None if payload is None else json.dumps(payload).encode()
            request = urllib.request.Request(
                url,
                data=body,
                method=method,
                headers={
                    "Authorization": "Basic " + base64.b64encode(b"opencode:mcp-list-test-password").decode(),
                    **({"Content-Type": "application/json"} if body is not None else {}),
                },
            )
            started = time.monotonic()
            status = None
            response_body = b""
            failure = None
            read_error = None
            try:
                with urllib.request.urlopen(request, timeout=10) as response:
                    status = response.status
                    try:
                        response_body = response.read()
                    except Exception as error:
                        response_body = getattr(error, "partial", b"") or b""
                        read_error = type(error).__name__
            except urllib.error.HTTPError as error:
                status = error.code
                try:
                    response_body = error.read()
                except Exception as error_read:
                    response_body = getattr(error_read, "partial", b"") or b""
                    read_error = type(error_read).__name__
            except Exception as error:
                failure = f"HTTP request failed: {type(error).__name__}"
            row = {
                "method": method,
                "url": url,
                "status": status,
                "body_sha256": hashlib.sha256(response_body).hexdigest(),
                "body_bytes": len(response_body),
                "elapsed_seconds": time.monotonic() - started,
                "failure": failure,
                "read_error": read_error,
                "private_body_index": len(private_http),
            }
            private_http.append(
                {
                    "method": method,
                    "url": url,
                    "status": status,
                    "body_base64": base64.b64encode(response_body).decode(),
                    "read_error": read_error,
                    "failure": failure,
                }
            )
            private_http_path.write_text(json.dumps(private_http, indent=2), encoding="utf-8")
            evidence["http"].append(row)
            save()
            if failure or read_error:
                raise AssertionError("public HTTP request/read completed with an error")
            return status, json.loads(response_body)

        def cli(args):
            argv = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"]) + args
            result = inner._run(argv, inner.bootstrap)
            raw_stderr = str(result.get("stderr", ""))
            private_stderr.append({"argv": argv, "stderr": raw_stderr})
            private_stderr_path.write_text(json.dumps(private_stderr, indent=2), encoding="utf-8")
            private_cli_results.append({"argv": argv, "result": result})
            private_cli_path.write_text(json.dumps(private_cli_results, indent=2), encoding="utf-8")
            evidence["commands"].append(
                {
                    "argv": argv,
                    "cwd": str(inner.bootstrap),
                    "lifecycle": public_lifecycle(result),
                    "stderr_sha256": hashlib.sha256(raw_stderr.encode()).hexdigest(),
                    "stderr_bytes": len(raw_stderr.encode()),
                    "stderr_private_index": len(private_stderr) - 1,
                    "private_result_sha256": hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest(),
                }
            )
            if args[:2] == ["session", "import"]:
                line_count = 1 if args[-1] in {str(syntax_file), str(repeat_file)} else 2 if args[-1] == str(schema_file) else 0
                evidence["commands"][-1]["stderr_logical_lines"] = raw_stderr.splitlines()[:line_count]
            save()
            return result

        def inventory(expected):
            status_code, result = public_http("GET", service_url + "/api/session?parentID=null&order=desc&limit=20")
            self.assertEqual(status_code, 200, "session inventory HTTP status")
            actual = {item["id"] for item in result["data"]}
            evidence.setdefault("inventory_snapshots", []).append(sorted(actual))
            save()
            self.assertEqual(actual, expected, "session inventory after import case")
            return result

        def export(session_id):
            status_code, result = public_http(
                "GET", service_url + "/api/experimental/session/" + urllib.parse.quote(session_id, safe="") + "/export"
            )
            self.assertEqual(status_code, 200, "session export HTTP status")
            return result["data"]

        service_started = False
        transfer_server = None
        transfer_thread = None
        try:
            preflight = inner._run(json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"]), inner.bootstrap)
            evidence["source_preflight"] = preflight
            self.assertEqual((preflight["exit"], preflight["stdout"], preflight["stderr"]), (0, "stopped\n", ""))
            version = cli(["--version"])
            self.assertEqual((version["exit"], version["stdout"], version["stderr"]), (0, "opencode vlocal\n", ""))

            with socket.socket() as port_socket:
                port_socket.bind(("127.0.0.1", 0))
                owned_port = port_socket.getsockname()[1]
                for args in (
                    ["set", "hostname", "127.0.0.1"],
                    ["set", "port", str(owned_port)],
                    ["set", "password", "mcp-list-test-password"],
                ):
                    result = inner._service_command(args)
                    evidence.setdefault("service_commands", []).append({"args": args, "result": result})
                    self.assertEqual(result.get("exit"), 0, "service setter exit")
            inner.service_maybe_started = True
            service_started = True
            start_result = inner._service_command(["start"])
            evidence.setdefault("service_commands", []).append({"args": ["start"], "result": start_result})
            self.assertEqual(start_result.get("exit"), 0, "service start exit")
            status = inner._service_status()
            evidence["service_status"] = status
            self.assertEqual(status.get("exit"), 0, "service status exit")
            status_line = status.get("stdout", "")
            self.assertTrue(status_line.endswith("\n") and status_line.count("\n") == 1, "service status URL line")
            self.assertEqual(status.get("stderr"), "", "service status stderr")
            service_url = status_line[:-1].removesuffix("/")
            parsed_service_url = urllib.parse.urlparse(service_url)
            self.assertEqual((parsed_service_url.scheme, parsed_service_url.hostname, parsed_service_url.port), ("http", "127.0.0.1", owned_port))
            save()
            self.assertIsNotNone(config_bytes, "owned configuration snapshot exists")

            template_status, template_response = public_http(
                "POST", service_url + "/api/session", {"title": "IMPORT_TEMPLATE", "location": {"directory": str(inner.bootstrap)}}
            )
            self.assertEqual(template_status, 200)
            template = template_response["data"]
            template_id = template["id"]
            template_status, template_export = public_http(
                "GET", service_url + "/api/experimental/session/" + urllib.parse.quote(template_id, safe="") + "/export"
            )
            self.assertEqual(template_status, 200)
            template_export = template_export["data"]
            self.assertEqual(template_export["messages"], [])
            info = template_export["info"]
            template_export_before = template_export
            server_info_before = public_http("GET", service_url + "/api/info")[1]
            evidence["server_info"] = server_info_before
            save()
            t = info["time"]["created"]
            self.assertIsInstance(t, (int, float))
            file_record = {
                "data": "RklMRV9NQVJLRVI=",
                "mime": "text/plain",
                "source": {"type": "uri", "uri": "file:///sessexport-owned"},
                "name": "owned.txt",
                "description": "FILE_DESCRIPTION",
            }

            def payload(session_id, title, first_text, message_prefix):
                imported_info = dict(info)
                imported_info["id"] = session_id
                imported_info["title"] = title
                imported_info["metadata"] = {"marker": "SESSION_METADATA"}
                messages = [
                    {
                        "id": message_prefix + "_first",
                        "type": "user",
                        "time": {"created": t},
                        "text": first_text,
                        "metadata": {"marker": "MESSAGE_METADATA"},
                        "files": [file_record],
                        "agents": [],
                        "skills": [],
                    },
                    {
                        "id": message_prefix + "_second",
                        "type": "user",
                        "time": {"created": t + 1},
                        "text": "TEXT_SECOND",
                        "files": [],
                        "agents": [],
                        "skills": [],
                    },
                ]
                return {"info": imported_info, "messages": messages}

            local_payload = payload("ses_sessimport_local", "IMPORT_LOCAL", "TEXT_FIRST", "msg_sessimport_local")
            url_payload = payload("ses_sessimport_url", "IMPORT_URL", "TEXT_FIRST", "msg_sessimport_url")
            repeat_payload = payload("ses_sessimport_local", "REPEAT_MUST_NOT_REPLACE", "REPEAT_MUST_NOT_REPLACE", "msg_sessimport_local")
            local_file = inner.root / "session-import-local.json"
            repeat_file = inner.root / "session-import-repeat.json"
            syntax_file = inner.root / "session-import-syntax.json"
            schema_file = inner.root / "session-import-schema.json"
            url_file = inner.root / "transfer.json"
            destination = inner.root / "destination"
            destination.mkdir()
            for path, data in ((local_file, local_payload), (repeat_file, repeat_payload), (url_file, url_payload)):
                path.write_text(json.dumps(data), encoding="utf-8")
            syntax_file.write_text("{", encoding="utf-8")
            schema_file.write_text("{}", encoding="utf-8")

            class TransferHandler(http.server.BaseHTTPRequestHandler):
                def do_GET(self):
                    self.server.request_paths.append(self.path)
                    raw = url_file.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)

                def log_message(self, _format, *_args):
                    return

            transfer_server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), TransferHandler)
            transfer_server.request_paths = []
            transfer_thread = threading.Thread(target=transfer_server.serve_forever, daemon=True)
            transfer_thread.start()
            self.addCleanup(transfer_server.server_close)
            self.addCleanup(transfer_thread.join, 5)
            self.addCleanup(transfer_server.shutdown)

            local = cli(["session", "import", str(local_file)])
            self.assertEqual((local["exit"], local["stdout"], local["stderr"]), (0, "Imported session: ses_sessimport_local\n", ""))
            inventory({template_id, "ses_sessimport_local"})
            local_after_first = export("ses_sessimport_local")
            repeat = cli(["session", "import", str(repeat_file)])
            self.assertEqual((repeat["exit"], repeat["stdout"], repeat["stderr"]), (0, "", "Session already exists\n"))
            inventory({template_id, "ses_sessimport_local"})
            local_after_repeat = export("ses_sessimport_local")
            self.assertEqual(local_after_repeat, local_after_first, "repeat import preserves canonical export")
            url_result = cli(["session", "import", f"http://127.0.0.1:{transfer_server.server_address[1]}/transfer.json", "--directory", str(destination)])
            self.assertEqual((url_result["exit"], url_result["stdout"], url_result["stderr"]), (0, "Imported session: ses_sessimport_url\n", ""))
            self.assertEqual(transfer_server.request_paths, ["/transfer.json"])
            inventory({template_id, "ses_sessimport_local", "ses_sessimport_url"})
            url_after_import = export("ses_sessimport_url")
            syntax = cli(["session", "import", str(syntax_file)])
            self.assertEqual((syntax["exit"], syntax["stdout"]), (1, ""))
            self.assertEqual(syntax["stderr"].splitlines()[0], "SchemaError: Expected a valid JSON string")
            inventory({template_id, "ses_sessimport_local", "ses_sessimport_url"})
            self.assertEqual(export("ses_sessimport_local"), local_after_repeat, "syntax failure preserves imported export")
            self.assertEqual(export("ses_sessimport_url"), url_after_import, "syntax failure preserves imported export")
            schema = cli(["session", "import", str(schema_file)])
            self.assertEqual((schema["exit"], schema["stdout"]), (1, ""))
            self.assertEqual(schema["stderr"].splitlines()[:2], ["SchemaError: Missing key", '  at ["info"]'])
            inventory({template_id, "ses_sessimport_local", "ses_sessimport_url"})
            self.assertEqual(export("ses_sessimport_local"), local_after_repeat, "schema failure preserves imported export")
            self.assertEqual(export("ses_sessimport_url"), url_after_import, "schema failure preserves imported export")
            save()

            local_export = export("ses_sessimport_local")
            url_export = export("ses_sessimport_url")
            self.assertEqual(local_export, local_after_repeat)
            self.assertEqual(local_export["messages"], local_payload["messages"])
            self.assertEqual(url_export["messages"], url_payload["messages"])
            self.assertEqual(local_export["info"]["metadata"], {"marker": "SESSION_METADATA"})
            self.assertEqual(url_export["info"]["metadata"], {"marker": "SESSION_METADATA"})
            for actual, expected_info in (
                (local_export["info"], {**info, "id": "ses_sessimport_local", "title": "IMPORT_LOCAL", "metadata": {"marker": "SESSION_METADATA"}}),
                (url_export["info"], {**info, "id": "ses_sessimport_url", "title": "IMPORT_URL", "metadata": {"marker": "SESSION_METADATA"}}),
            ):
                actual_compare = dict(actual)
                expected_compare = dict(expected_info)
                for item in (actual_compare, expected_compare):
                    item.pop("projectID", None)
                    item.pop("location", None)
                    item["time"] = {key: value for key, value in item["time"].items() if key != "updated"}
                self.assertEqual(actual_compare, expected_compare, "import preserves source info fields")
                self.assertIsInstance(actual["time"]["updated"], (int, float))
            local_location_status, local_location = public_http(
                "GET", service_url + "/api/location?location%5Bdirectory%5D=" + urllib.parse.quote(str(inner.bootstrap), safe="")
            )
            url_location_status, url_location = public_http(
                "GET", service_url + "/api/location?location%5Bdirectory%5D=" + urllib.parse.quote(str(destination), safe="")
            )
            self.assertEqual((local_location_status, url_location_status), (200, 200))
            self.assertEqual(local_export["info"]["projectID"], local_location["project"]["id"])
            self.assertEqual(local_export["info"]["location"]["directory"], local_location["directory"])
            self.assertEqual(url_export["info"]["projectID"], url_location["project"]["id"])
            self.assertEqual(url_export["info"]["location"]["directory"], url_location["directory"])
            self.assertGreaterEqual(local_export["info"]["time"]["updated"], info["time"]["updated"])
            self.assertGreaterEqual(url_export["info"]["time"]["updated"], info["time"]["updated"])
            self.assertEqual(local_export["info"]["time"]["created"], info["time"]["created"])
            self.assertEqual(url_export["info"]["time"]["created"], info["time"]["created"])

            list_status, sessions = public_http("GET", service_url + "/api/session?parentID=null&order=desc&limit=20")
            self.assertEqual(list_status, 200)
            self.assertEqual({item["id"] for item in sessions["data"]}, {template_id, "ses_sessimport_local", "ses_sessimport_url"})
            self.assertEqual(len(sessions["data"]), 3)
            active_status, active = public_http("GET", service_url + "/api/session/active")
            self.assertEqual((active_status, active), (200, {"data": {}}))
            info_status, server_info = public_http("GET", service_url + "/api/info")
            self.assertEqual(info_status, 200)
            self.assertEqual(server_info, server_info_before)
            template_info_status, template_info_after = public_http(
                "GET", service_url + "/api/session/" + urllib.parse.quote(template_id, safe="")
            )
            self.assertEqual(template_info_status, 200)
            self.assertEqual(template_info_after["data"], info)
            self.assertEqual(export(template_id), template_export_before, "template export unchanged")
            evidence["server_info"] = server_info
            evidence["fixture"] = {"template_id": template_id, "inventory": sorted(item["id"] for item in sessions["data"]), "transfer_paths": transfer_server.request_paths}
            save()
        finally:
            if transfer_server is not None:
                transfer_server.shutdown()
                transfer_server.server_close()
                self.assertEqual(transfer_server.socket.fileno(), -1, "transfer fixture listener closed")
            if transfer_thread is not None:
                transfer_thread.join(timeout=5)
                self.assertFalse(transfer_thread.is_alive(), "transfer fixture thread stopped")
            if service_started:
                stopped = inner._service_command(["stop"], timeout=10)
                evidence.setdefault("service_commands", []).append({"args": ["stop"], "result": stopped})
                self.assertEqual(stopped.get("exit"), 0, "service stop exit")
            if config_bytes is not None:
                self.assertEqual(config_path.read_bytes(), config_bytes, "configuration unchanged")
            evidence["private_stderr_sha256"] = hashlib.sha256(private_stderr_path.read_bytes()).hexdigest() if private_stderr_path.exists() else None
            evidence["private_cli_results_sha256"] = hashlib.sha256(private_cli_path.read_bytes()).hexdigest() if private_cli_path.exists() else None
            evidence["private_http_sha256"] = hashlib.sha256(private_http_path.read_bytes()).hexdigest() if private_http_path.exists() else None
            save()


if __name__ == "__main__":
    unittest.main()
