import base64
import hashlib
import http.client
import json
import os
import shutil
import socket
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import test_mcp_list


def cleanup_inner(inner, case):
    result = inner.doCleanups()
    inner.evidence.setdefault("session_list", {})["cleanup"] = {
        "service_maybe_started": inner.service_maybe_started,
        "cleanup_succeeded": result,
    }
    if getattr(inner, "evidence_path", None):
        inner._save_evidence()
    case.assertTrue(result)


class TestSessionList(unittest.TestCase):
    def test_session_list(self):
        inner = test_mcp_list.TestMcpList("test_three_profiles")
        self.addCleanup(lambda: cleanup_inner(inner, self))
        inner.setUp()
        inner.profile_roots = {"empty": inner.root / "project"}
        inner.bootstrap = inner.profile_roots["empty"]
        inner._configure_environment()
        inner._install_runtime()

        root = inner.root
        artifact_dir = inner.artifact_dir
        environment = dict(inner.environment)
        runtime = inner.runtime
        declared_runtime = json.loads(os.environ["ROOT_TUI_SOURCE_RUNTIME_JSON"])
        project = inner.profile_roots["empty"]
        subdir = project / "nested"
        outside = root / "outside"
        subdir.mkdir(parents=True)
        outside.mkdir()
        for directory in (subdir, outside):
            shutil.copyfile(runtime["bunfig_path"], directory / "bunfig.toml")
            shutil.copyfile(runtime["tsconfig_path"], directory / "tsconfig.json")
            (directory / "node_modules").symlink_to(runtime["node_modules_path"])

        evidence = inner.evidence
        evidence["session_list"] = {"steps": [], "sessions": {}, "http": []}
        evidence["session_list"]["operation"] = {
            "command": inner.command,
            "environment": {key: value for key, value in environment.items() if "PASSWORD" not in key and "TOKEN" not in key},
            "runtime_hashes": {
                "bunfig_sha256": declared_runtime["bunfig_sha256"],
                "tsconfig_sha256": declared_runtime["tsconfig_sha256"],
            },
        }
        inner.evidence_path = artifact_dir / "session-list-public-evidence.json"

        def save():
            inner._save_evidence()

        def record_http(method, url, body=None):
            request = urllib.request.Request(
                url,
                data=None if body is None else json.dumps(body).encode(),
                headers={
                    "Authorization": "Basic "
                    + base64.b64encode(b"opencode:mcp-list-test-password").decode(),
                    **({} if body is None else {"Content-Type": "application/json"}),
                },
                method=method,
            )
            started = time.monotonic()
            body_bytes = bytearray()

            def read_all(response):
                while True:
                    try:
                        chunk = response.read(65536)
                    except http.client.IncompleteRead as error:
                        body_bytes.extend(error.partial)
                        raise
                    if not chunk:
                        return
                    body_bytes.extend(chunk)

            try:
                with urllib.request.urlopen(request, timeout=10) as response:
                    result = {"status": response.status}
                    try:
                        read_all(response)
                    except Exception as error:
                        result["read_error"] = str(error)
            except urllib.error.HTTPError as error:
                result = {"status": error.code}
                try:
                    read_all(error)
                except Exception as read_error:
                    result["read_error"] = str(read_error)
            except Exception as error:
                result = {"transport_error": str(error)}
            result["body_bytes_base64"] = base64.b64encode(body_bytes).decode()
            result["body"] = body_bytes.decode(errors="replace")
            result["elapsed_seconds"] = time.monotonic() - started
            evidence["session_list"]["http"].append({"method": method, "url": url, **result})
            save()
            if "transport_error" in result or "read_error" in result:
                self.fail(f"HTTP {method} transport/read failed for {url}")
            self.assertEqual(result["status"], 200, f"HTTP {method} failed for {url}")
            return json.loads(result["body"])

        def cli(args, cwd, timeout=30, extra_env=None):
            result = inner._run(
                [*inner.command, *args],
                cwd=cwd,
                timeout=timeout,
                extra_env={**environment, **(extra_env or {})},
            )
            evidence["session_list"]["steps"].append(
                {"argv": [*inner.command, *args], "cwd": str(cwd), "result": result}
            )
            save()
            self.assertFalse(result["timed_out"], f"CLI timed out: {args}")
            self.assertTrue(result["reaped"], f"CLI process not reaped: {args}")
            return result

        def expect_success(result, stdout):
            self.assertEqual(result["exit"], 0)
            self.assertEqual(result["stderr"], "")
            self.assertEqual(result["stdout"], stdout)

        def location(directory):
            query = urllib.parse.urlencode({"location[directory]": str(directory)})
            return record_http("GET", f"{base_url}/api/location?{query}")["project"]

        def session_detail(session_id):
            return record_http("GET", f"{base_url}/api/session/{session_id}")["data"]

        def sanitized_title(value):
            return "".join(" " if char in "\r\n\t" else char for char in value)

        def create_session(title, directory):
            response = record_http(
                "POST",
                f"{base_url}/api/session",
                {"title": title, "location": {"directory": str(directory)}},
            )
            return response["data"]

        # Verify the launch runtime files in each CLI working directory.
        for directory in (project, subdir, outside):
            for source, target in (
                (Path(runtime["bunfig_path"]), directory / "bunfig.toml"),
                (Path(runtime["tsconfig_path"]), directory / "tsconfig.json"),
            ):
                self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), hashlib.sha256(target.read_bytes()).hexdigest())
                expected_hash = declared_runtime["bunfig_sha256"] if source.name == "bunfig.toml" else declared_runtime["tsconfig_sha256"]
                self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), expected_hash)
            self.assertEqual((directory / "node_modules").resolve(), Path(runtime["node_modules_path"]).resolve())

        for args in (
            ["git", "init"],
            ["git", "config", "user.name", "Session List Fixture"],
            ["git", "config", "user.email", "session-list@example.invalid"],
            ["git", "commit", "--allow-empty", "-m", "session-list fixture"],
        ):
            result = inner._run(args, cwd=project, timeout=30, extra_env=environment)
            evidence["session_list"]["steps"].append({"argv": args, "cwd": str(project), "result": result})
            save()
            self.assertFalse(result["timed_out"])
            self.assertTrue(result["reaped"])
            self.assertEqual(result["exit"], 0, f"Git fixture operation failed: {args[1:]}")

        source_status_argv = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        source_status = inner._run(source_status_argv, cwd=project, timeout=30, extra_env=environment)
        evidence["session_list"]["steps"].append(
            {"argv": source_status_argv, "cwd": str(project), "result": source_status}
        )
        save()
        self.assertFalse(source_status["timed_out"])
        self.assertTrue(source_status["reaped"])
        expect_success(source_status, "stopped\n")

        preflight = cli(["--version"], project)
        expect_success(preflight, "opencode vlocal\n")
        evidence["session_list"]["preflight"] = preflight

        # Start the owned loopback service and derive its base URL from public status output.
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        inner.service_maybe_started = True
        for args in (
            ["set", "hostname", "127.0.0.1"],
            ["set", "port", str(port)],
            ["set", "password", "mcp-list-test-password"],
        ):
            result = inner._service_command(args, timeout=90)
            evidence["session_list"]["steps"].append({"service_args": args, "result": result})
            save()
            self.assertEqual(result["exit"], 0)
            self.assertEqual(result["stderr"], "")
        listener.close()
        started = inner._service_command(["start"], timeout=90)
        evidence["session_list"]["service_start"] = started
        save()
        self.assertEqual(started["exit"], 0)
        self.assertEqual(started["stderr"], "")
        status = inner._service_status()
        evidence["session_list"]["service_status"] = status
        save()
        self.assertEqual(status["exit"], 0)
        self.assertEqual(status["stderr"], "")
        base_url = status["stdout"].removesuffix("\n").removesuffix("/")
        self.assertTrue(base_url.startswith("http://127.0.0.1:"), base_url)
        info_startup = record_http("GET", f"{base_url}/api/info")
        password_env = {"OPENCODE_SERVER_PASSWORD": "mcp-list-test-password"}

        roots_project = location(project)
        nested_project = location(subdir)
        outside_project = location(outside)
        self.assertEqual(roots_project["id"], nested_project["id"])
        self.assertNotEqual(roots_project["id"], outside_project["id"])

        empty_table = cli(["session", "list"], project)
        empty_json = cli(["session", "list", "--format", "json"], project)
        expect_success(empty_table, "")
        expect_success(empty_json, "[]\n")

        # Seed deterministic fixture identities and retain each public SessionInfo.
        titles = [f"session-{index:03d}-line\rbreak\nnext\ttab" for index in range(100)]
        created = []
        for title in titles:
            created.append(create_session(title, project))
        nested_session = create_session("nested-session", subdir)
        outside_session = create_session("outside-session", outside)

        clone_source = created[0]
        exported = record_http("GET", f"{base_url}/api/experimental/session/{clone_source['id']}/export")
        self.assertEqual(exported["data"]["messages"], [])
        child_info = dict(exported["data"]["info"])
        child_id = f"ses_{hashlib.sha256(os.urandom(32)).hexdigest()[:26]}"
        child_info["id"] = child_id
        child_info["title"] = "session-list-child"
        child_info["parentID"] = clone_source["id"]
        imported = record_http(
            "POST",
            f"{base_url}/api/experimental/session/import",
            {"info": child_info, "messages": [], "location": {"directory": str(project)}},
        )
        self.assertEqual(imported["data"]["parentID"], clone_source["id"])
        child = imported["data"]
        self.assertGreater(child["time"]["updated"], max(item["time"]["updated"] for item in created + [nested_session]))
        child_readback = session_detail(child["id"])
        outside_readback = session_detail(outside_session["id"])

        reference = record_http(
            "GET",
            f"{base_url}/api/session?{urllib.parse.urlencode({'project': roots_project['id'], 'parentID': 'null', 'order': 'desc', 'limit': '101'})}",
        )["data"]
        self.assertEqual({item["id"] for item in reference}, {item["id"] for item in created + [nested_session]})
        eligible = created + [nested_session]
        expected = sorted(eligible, key=lambda item: (item["time"]["updated"], item["id"]), reverse=True)
        evidence["session_list"]["sessions"] = {
            "created": created,
            "nested": nested_session,
            "outside": outside_session,
            "child": child,
            "child_readback": child_readback,
            "outside_readback": outside_readback,
            "reference": reference,
        }

        # Preserve complete public metadata immediately before listing.
        config_path = Path(inner.bootstrap) / "opencode.json"
        before = {item["id"]: session_detail(item["id"]) for item in created + [nested_session, outside_session, child]}
        metadata_before = (project / ".git" / "config").read_bytes()
        config_before = config_path.read_bytes()
        active_before = record_http("GET", f"{base_url}/api/session/active")
        info_before = record_http("GET", f"{base_url}/api/info")
        self.assertEqual(active_before, {"data": {}})
        evidence["session_list"]["preservation_before_listing"] = {
            "sessions": before,
            "git_config_sha256": hashlib.sha256(metadata_before).hexdigest(),
            "config_sha256": hashlib.sha256(config_before).hexdigest(),
            "active": active_before,
            "info": info_before,
        }
        save()

        table = cli(["session", "list"], subdir)
        json_all = cli(["session", "list", "--format", "json"], subdir)
        json_one = cli(["session", "list", "--format", "json", "--max-count", "1"], subdir)
        table_101 = cli(["session", "list", "--max-count", "101"], subdir)
        for result in (table, json_all, json_one, table_101):
            self.assertEqual(result["exit"], 0)
            self.assertEqual(result["stderr"], "")

        rows = json.loads(json_all["stdout"])
        self.assertEqual(len(rows), 100)
        self.assertEqual(len(json.loads(json_one["stdout"])), 1)
        self.assertEqual(json.loads(json_one["stdout"])[0], rows[0])
        self.assertEqual(len(table_101["stdout"].splitlines()), 101)
        self.assertEqual(len(reference), 101)
        expected_ids = [item["id"] for item in expected]
        self.assertEqual([item["id"] for item in rows], expected_ids[:100])
        self.assertEqual([item["id"] for item in json.loads(json_one["stdout"])], expected_ids[:1])
        self.assertEqual([line.split("\t", 1)[0] for line in table_101["stdout"].splitlines()], expected_ids)
        self.assertNotIn(outside_session["id"], {item["id"] for item in rows})
        self.assertNotIn(child["id"], {item["id"] for item in rows})
        self.assertIn(nested_session["id"], {item["id"] for item in rows})
        expected_json = [
            {
                "id": item["id"],
                "title": item["title"],
                "updated": item["time"]["updated"],
                "created": item["time"]["created"],
                "projectId": item["projectID"],
                "directory": item["location"]["directory"],
            }
            for item in expected[:100]
        ]
        self.assertEqual(rows, expected_json)
        self.assertEqual(json_all["stdout"], json.dumps(expected_json, indent=2, ensure_ascii=False) + "\n")
        self.assertEqual(json_one["stdout"], json.dumps(expected_json[:1], indent=2, ensure_ascii=False) + "\n")
        self.assertEqual(environment.get("LANG"), "C.UTF-8")
        self.assertEqual(environment.get("LC_ALL"), "C.UTF-8")
        self.assertEqual(environment.get("TZ"), "UTC")
        bun_date_code = (
            "const f=new Intl.DateTimeFormat();"
            f"console.log(JSON.stringify({{locale:f.resolvedOptions().locale,timeZone:f.resolvedOptions().timeZone,"
            f"dates:{json.dumps([item['time']['updated'] for item in expected[:101]])}.map(x=>new Date(x).toLocaleString())}}))"
        )
        date_result = inner._run(
            [os.environ["OPENCODE_BUN"], "--no-env-file", "-e", bun_date_code],
            cwd=project,
            timeout=30,
            extra_env=environment,
        )
        evidence["session_list"]["date_oracle"] = date_result
        save()
        self.assertFalse(date_result["timed_out"])
        self.assertTrue(date_result["reaped"])
        self.assertEqual(date_result["exit"], 0)
        self.assertEqual(date_result["stderr"], "")
        date_oracle = json.loads(date_result["stdout"])
        self.assertEqual(date_oracle["locale"], "en-US")
        self.assertEqual(date_oracle["timeZone"], "UTC")
        dates = date_oracle["dates"]
        self.assertEqual(info_before, info_startup)
        expected_table = "".join(
            f"{item['id']}\t{sanitized_title(item['title'])}\t{date}\n"
            for item, date in zip(expected[:100], dates[:100])
        )
        self.assertEqual(table["stdout"], expected_table)
        expected_table_101 = expected_table + "".join(
            f"{item['id']}\t{sanitized_title(item['title'])}\t{dates[index]}\n"
            for index, item in enumerate(expected[100:101], 100)
        )
        self.assertEqual(table_101["stdout"], expected_table_101)

        # A bound, non-listening loopback port provides a deterministic refusal.
        with socket.socket() as refused_listener:
            refused_listener.bind(("127.0.0.1", 0))
            refused_url = f"http://127.0.0.1:{refused_listener.getsockname()[1]}"
            refused = cli(["session", "list", "--server", refused_url], subdir, extra_env=password_env)
            self.assertEqual(refused["exit"], 1)
            self.assertEqual(refused["stdout"], "")
            self.assertEqual(refused["stderr"], f"Could not reach server at {refused_url}\n")

        active = record_http("GET", f"{base_url}/api/session/active")
        info = record_http("GET", f"{base_url}/api/info")
        stopped_before = inner._service_status()
        evidence["session_list"]["preservation_before_cleanup"] = {
            "sessions": {session_id: session_detail(session_id) for session_id in before},
            "git_config_sha256": hashlib.sha256((project / ".git" / "config").read_bytes()).hexdigest(),
            "config_sha256": hashlib.sha256(config_path.read_bytes()).hexdigest(),
            "active": active,
            "info": info,
            "service_status": stopped_before,
        }
        save()
        after = {session_id: session_detail(session_id) for session_id in before}
        self.assertEqual(after, before)
        self.assertEqual(hashlib.sha256((project / ".git" / "config").read_bytes()).hexdigest(), hashlib.sha256(metadata_before).hexdigest())
        self.assertEqual(hashlib.sha256(config_path.read_bytes()).hexdigest(), hashlib.sha256(config_before).hexdigest())
        self.assertEqual(active, active_before)
        self.assertEqual(info, info_startup)
