import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[4]
FIXTURE = ROOT / "rust/e2e/tests/m3-location-host/test_location_host.py"
spec = importlib.util.spec_from_file_location("location_fixture", FIXTURE)
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class ControlAdmission(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-control-admission-")
        self.root = Path(self.temp.name).resolve()
        self.location = self.root / "A"
        self.location.mkdir()
        self.worktree_cleanup = None
        self.provider = fixture.ScriptedProvider()
        self.server = fixture.LocationServer(self.root, self.provider, extra=("--tui-compat", "on", "--restart-recovery", "off"), directory=self.location)
        self.sid = "s-" + uuid.uuid4().hex
        self.create_session(self.sid)

    def tearDown(self):
        if self.provider.hold is not None:
            self.provider.release.set()
        self.server.close()
        self.provider.close()
        if self.worktree_cleanup is not None:
            repo, worktree = self.worktree_cleanup
            subprocess.run(
                ["git", "-C", str(repo), "worktree", "remove", "--force", str(worktree)],
                check=False, capture_output=True, text=True, timeout=15
            )
            subprocess.run(
                ["git", "-C", str(repo), "worktree", "prune"],
                check=False, capture_output=True, text=True, timeout=15
            )
        self.temp.cleanup()

    def create_session(self, sid):
        status, response = self.request(
            "POST", "/api/session", {"id": sid, "location": {"directory": str(self.location)}}
        )
        self.assertEqual(status, 200)
        self.assertEqual(response["data"]["id"], sid)
        status, current = self.request("GET", f"/api/session/{sid}")
        self.assertEqual(status, 200)
        self.assertEqual(current["data"]["id"], sid)

    def request(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        auth = base64.b64encode(("opencode:" + self.server.token).encode()).decode()
        req = urllib.request.Request(
            self.server.base + path,
            data=data,
            method=method,
            headers={"Authorization": "Basic " + auth, "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as response:
                raw = response.read()
                return response.status, json.loads(raw) if raw else None
        except urllib.error.HTTPError as error:
            raw = error.read()
            return error.code, json.loads(raw) if raw else None

    def inbox(self, sid=None):
        status, body = self.request("GET", f"/api/session/{sid or self.sid}/inbox")
        self.assertEqual(status, 200)
        return body["data"]

    def compact(self, sid, item_id=None, delivery=None):
        body = {}
        if item_id is not None:
            body["id"] = item_id
        if delivery is not None:
            body["delivery"] = delivery
        return self.request("POST", f"/api/session/{sid}/compact", body)

    def prompt(self, sid, item_id, delivery="steer"):
        return self.request(
            "POST",
            f"/api/session/{sid}/prompt",
            {"id": item_id, "text": "public fixture input", "delivery": delivery, "resume": False},
        )

    def configure(self, directories, directory=None):
        db = self.server.db
        self.server.close()
        manifest = fixture.manifest(
            self.root / "locations.json",
            [
                {
                    "directory": str(path),
                    "model": "fixture-A" if path == self.location or self.location in path.parents else "fixture-B",
                    "toolPolicy": "none",
                }
                for path in directories
            ],
        )
        self.server = fixture.LocationServer(
            self.root,
            self.provider,
            manifest=manifest,
            extra=("--restart-recovery", "off"),
            directory=directory or directories[0],
            db=db,
        )

    def native_raw(self, op, **args):
        request_id = "native-" + uuid.uuid4().hex
        status, response = self.server.command(op, request_id, **args)
        self.assertEqual(response["id"], request_id)
        return status, response

    def native(self, op, **args):
        status, response = self.native_raw(op, **args)
        self.assertEqual(status, 200)
        self.assertTrue(response["ok"])
        return response["result"]

    def native_create_session(self, sid, directory):
        result = self.native("session.create", sessionID=sid, location={"directory": str(directory)})
        self.assertEqual(result["sessionID"], sid)

    def native_inbox(self, sid):
        result = self.native("session.inbox.list", sessionID=sid)
        self.assertIsInstance(result, list)
        return result

    def history(self, sid=None):
        status, body = self.request(
            "GET", f"/api/session/{sid or self.sid}/message?limit=100&order=asc"
        )
        self.assertEqual(status, 200)
        return body["data"]

    def test_compaction_retry_is_singleton_and_preserves_original_item(self):
        status, first = self.compact(self.sid, "compact-1")
        self.assertEqual(status, 200)
        item = first["data"]
        self.assertEqual(item["id"], "compact-1")
        self.assertEqual(item["sessionID"], self.sid)
        self.assertEqual(item["type"], "compaction")
        self.assertEqual(item["payload"], {})
        self.assertEqual(item["delivery"], "steer")
        status, retry = self.compact(self.sid, "compact-1")
        self.assertEqual(status, 200)
        self.assertEqual(retry["data"], item)
        status, fresh_retry = self.compact(self.sid, "compact-2")
        self.assertEqual(status, 200)
        self.assertEqual(fresh_retry["data"], item)
        self.assertEqual(self.inbox(), [item])

    def test_id_conflicts_unknown_session_and_ordered_typed_inbox(self):
        status, first = self.compact(self.sid, "shared-id")
        self.assertEqual(status, 200)
        status, idle = self.server.command("session.awaitIdle", "idle-shared", sessionID=self.sid)
        self.assertEqual(status, 200)
        self.assertTrue(idle["ok"])
        other = "s-" + uuid.uuid4().hex
        self.create_session(other)
        status, _ = self.compact(other, "shared-id")
        self.assertEqual(status, 409)
        status, _ = self.compact("missing-session", "fresh-item")
        self.assertEqual(status, 404)
        status, _ = self.request("POST", f"/api/session/missing-session/move", {"directory": str(self.location)})
        self.assertEqual(status, 404)
        status, move = self.request("POST", f"/api/session/{self.sid}/move", {"directory": str(self.location)})
        self.assertEqual(status, 204)
        self.assertIsNone(move)
        status, idle = self.server.command("session.awaitIdle", "idle-move-shared", sessionID=self.sid)
        self.assertEqual(status, 200)
        self.assertTrue(idle["ok"])
        move_id = next(item["id"] for item in self.inbox() if item["type"] == "move")
        self.assertEqual(self.compact(self.sid, move_id)[0], 409)
        self.assertEqual(self.compact(other, move_id)[0], 409)
        items = self.inbox()
        self.assertEqual([item["type"] for item in items], ["compaction", "move"])
        self.assertEqual([item["id"] for item in items[:1]], [first["data"]["id"]])

    def test_pending_update_delete_and_unavailable_ids(self):
        status, response = self.compact(self.sid, "compact-patch")
        self.assertEqual(status, 200)
        item_id = response["data"]["id"]
        status, body = self.request("PATCH", f"/api/session/{self.sid}/inbox/{item_id}", {"delivery": "queue"})
        self.assertEqual(status, 204)
        self.assertIsNone(body)
        self.assertEqual(self.inbox()[0]["delivery"], "queue")
        status, body = self.request("PATCH", f"/api/session/{self.sid}/inbox/{item_id}", {"delivery": "steer"})
        self.assertEqual(status, 204)
        status, body = self.request("DELETE", f"/api/session/{self.sid}/inbox/{item_id}")
        self.assertEqual(status, 204)
        self.assertIsNone(body)
        self.assertEqual(self.inbox(), [])
        status, _ = self.request("PATCH", f"/api/session/{self.sid}/inbox/{item_id}", {"delivery": "queue"})
        self.assertEqual(status, 409)
        status, _ = self.request("PATCH", f"/api/session/{self.sid}/inbox/unknown", {"delivery": "queue"})
        self.assertEqual(status, 409)
        status, body = self.request("DELETE", f"/api/session/{self.sid}/inbox/{item_id}")
        self.assertEqual(status, 204)
        self.assertIsNone(body)

    def test_durable_item_survives_owner_close_and_reopen(self):
        status, _ = self.compact(self.sid, "durable-compact")
        self.assertEqual(status, 200)
        status, idle = self.server.command("session.awaitIdle", "idle-durable", sessionID=self.sid)
        self.assertEqual(status, 200)
        self.assertTrue(idle["ok"])
        status, _ = self.request("POST", f"/api/session/{self.sid}/move", {"directory": str(self.location)})
        self.assertEqual(status, 204)
        status, idle = self.server.command("session.awaitIdle", "idle-move-durable", sessionID=self.sid)
        self.assertEqual(status, 200)
        self.assertTrue(idle["ok"])
        original = self.inbox()
        self.assertEqual([item["type"] for item in original], ["compaction", "move"])
        db = self.server.db
        self.server.close()
        self.server = fixture.LocationServer(
            self.root, self.provider, extra=("--tui-compat", "on", "--restart-recovery", "off"), db=db, directory=self.location
        )
        status, current = self.request("GET", f"/api/session/{self.sid}")
        self.assertEqual(status, 200)
        self.assertEqual(current["data"]["id"], self.sid)
        self.assertEqual(self.inbox(), original)

    def test_non_git_identity_trim_and_rejected_destinations(self):
        status, before_session = self.request("GET", f"/api/session/{self.sid}")
        self.assertEqual(status, 200)
        before_history = self.history()
        status, barrier = self.compact(self.sid, "identity-barrier")
        self.assertEqual(status, 200)
        status, idle = self.server.command("session.awaitIdle", "idle-identity", sessionID=self.sid)
        self.assertEqual(status, 200)
        self.assertTrue(idle["ok"])
        status, _ = self.request(
            "POST", f"/api/session/{self.sid}/move", {"directory": "  " + str(self.location) + "  "}
        )
        self.assertEqual(status, 204)
        status, idle = self.server.command("session.awaitIdle", "idle-move-identity", sessionID=self.sid)
        self.assertEqual(status, 200)
        self.assertTrue(idle["ok"])
        item = next(item for item in self.inbox() if item["type"] == "move")
        self.assertEqual(self.inbox()[0]["id"], barrier["data"]["id"])
        self.assertEqual(item["payload"]["location"]["directory"], str(self.location))
        self.assertEqual(
            item["payload"]["projectID"],
            hashlib.sha1(("directory:" + str(self.location)).encode()).hexdigest(),
        )
        self.assertEqual(item["payload"]["subpath"], "")
        status, after_session = self.request("GET", f"/api/session/{self.sid}")
        self.assertEqual(status, 200)
        self.assertEqual(after_session["data"]["location"], before_session["data"]["location"])
        self.assertEqual(self.history(), before_history)
        before = self.inbox()
        missing = self.root / "absent"
        status, _ = self.request("POST", f"/api/session/{self.sid}/move", {"directory": str(missing)})
        self.assertEqual(status, 400)
        target_file = self.root / "file"
        target_file.write_text("x")
        status, _ = self.request("POST", f"/api/session/{self.sid}/move", {"directory": str(target_file)})
        self.assertEqual(status, 400)
        outside = self.root / "outside"
        outside.mkdir()
        status, _ = self.request("POST", f"/api/session/{self.sid}/move", {"directory": str(outside)})
        self.assertEqual(status, 400)
        self.assertEqual(self.inbox(), before)

    def test_manifest_git_remote_worktree_subpath_and_nested_marker_identity(self):
        a = self.root / "A"
        b = self.root / "B"
        file_origin = self.root / "file-origin"
        no_remote = self.root / "no-remote"
        cached_no_remote = self.root / "cached-no-remote"
        empty_git = self.root / "empty-git"
        remote_v6a = self.root / "remote-v6a"
        remote_v6b = self.root / "remote-v6b"
        remote_https = self.root / "remote-https"
        remote_encoded = self.root / "remote-encoded"
        nested = a / "inner"
        sub = a / "sub"
        worktree = self.root / "linked"
        for path in (
            a, b, file_origin, no_remote, cached_no_remote, empty_git, remote_v6a,
            remote_v6b, remote_https, remote_encoded, nested, sub,
        ):
            path.mkdir(parents=True, exist_ok=True)

        def git(path, *args):
            subprocess.run(["git", "-C", str(path), *args], check=True, capture_output=True, text=True, timeout=15)

        def init_commit(path, remote=None):
            git(path, "init", "-q")
            git(path, "config", "user.email", "tester@example.invalid")
            git(path, "config", "user.name", "Public Fixture")
            (path / "file").write_text("fixture")
            git(path, "add", "file")
            commit_env = os.environ.copy()
            commit_env["GIT_AUTHOR_DATE"] = "2000-01-01T00:00:00Z"
            commit_env["GIT_COMMITTER_DATE"] = "2000-01-01T00:00:00Z"
            subprocess.run(
                ["git", "-C", str(path), "commit", "-q", "-m", "root"],
                check=True,
                capture_output=True,
                text=True,
                env=commit_env,
                timeout=15,
            )
            if remote:
                git(path, "remote", "add", "origin", remote)

        init_commit(a, "https://Example.COM/team/repo.git")
        common_dir = Path(subprocess.run(
            ["git", "-C", str(a), "rev-parse", "--git-common-dir"],
            check=True, capture_output=True, text=True, timeout=15
        ).stdout.strip())
        if not common_dir.is_absolute():
            common_dir = a / common_dir
        (common_dir / "opencode").write_text("owned-cache-id\n")
        git(a, "worktree", "add", "--detach", str(worktree), "HEAD")
        self.worktree_cleanup = (a, worktree)
        init_commit(b, "ssh://git@EXAMPLE.com/team/repo.git")
        init_commit(nested, "https://different.example/nested/project.git")
        init_commit(file_origin, "file:///tmp/local-origin.git")
        init_commit(no_remote)
        init_commit(cached_no_remote)
        git(empty_git, "init", "-q")
        for path, origin in (
            (remote_v6a, "ssh://git@[2001:db8::1]:2222/Owner/Repo.git?x=1#fragment"),
            (remote_v6b, "ssh://git@[2001:db8::2]:2222/Owner/Repo.git?x=1#fragment"),
            (remote_https, "https://HOST/a/../Owner/Repo.git?x=1#fragment"),
            (remote_encoded, "https://EXAMPLE.test/a/../Ow%6Eer/Repo%20Name.git?x#f"),
        ):
            git(path, "init", "-q")
            git(path, "remote", "add", "origin", origin)
        (cached_no_remote / ".git" / "opencode").write_text("cached-git-id\n")
        self.configure(
            [a, b, file_origin, no_remote, cached_no_remote, empty_git, remote_v6a, remote_v6b, remote_https, remote_encoded, nested, sub, worktree],
            directory=a,
        )
        sid = "git-" + uuid.uuid4().hex
        self.native_create_session(sid, a)
        barrier = self.native(
            "session.compact", sessionID=sid, itemID="git-move-barrier-" + uuid.uuid4().hex, delivery="steer"
        )
        self.native("session.awaitIdle", sessionID=sid)
        results = []
        for path in (
            a, b, nested, sub, worktree, file_origin, no_remote, cached_no_remote,
            empty_git, remote_v6a, remote_v6b, remote_https, remote_encoded,
        ):
            receipt = self.native("session.move", sessionID=sid, directory=str(path), delivery="queue")
            self.assertEqual(receipt["sessionID"], sid)
            self.assertEqual(receipt["type"], "move")
            self.assertTrue(receipt["id"])
            self.assertIn("created", receipt["time"])
            items = self.native_inbox(sid)
            self.assertEqual(items[0]["itemID"], barrier["id"])
            self.assertEqual(items[-1]["itemID"], receipt["id"])
            self.assertEqual(items[-1]["type"], receipt["type"])
            self.assertEqual(items[-1]["payload"], receipt["payload"])
            results.append(receipt["payload"])
        expected_remote = hashlib.sha1(b"git-remote:example.com/team/repo").hexdigest()
        self.assertEqual(results[0]["projectID"], expected_remote)
        self.assertEqual(results[1]["projectID"], expected_remote)
        self.assertNotEqual(results[2]["projectID"], results[0]["projectID"])
        self.assertEqual(results[3]["projectID"], results[0]["projectID"])
        self.assertEqual(results[3]["subpath"], "sub")
        self.assertEqual(results[4]["projectID"], results[0]["projectID"])
        self.assertEqual(results[5]["projectID"], results[6]["projectID"])
        self.assertEqual(results[7]["projectID"], "cached-git-id")
        self.assertEqual(results[8]["projectID"], "global")
        self.assertEqual(
            results[9]["projectID"],
            hashlib.sha1(b"git-remote:[2001:db8::1]/Owner/Repo").hexdigest(),
        )
        self.assertNotEqual(results[9]["projectID"], results[10]["projectID"])
        self.assertEqual(
            results[11]["projectID"],
            hashlib.sha1(b"git-remote:host/Owner/Repo").hexdigest(),
        )
        self.assertEqual(
            results[12]["projectID"],
            hashlib.sha1(b"git-remote:example.test/Ow%6Eer/Repo%20Name").hexdigest(),
        )
        self.native("session.awaitIdle", sessionID=sid)
        self.assertEqual(self.native_inbox(sid)[0]["itemID"], barrier["id"])

    def test_manifest_hg_fallback_and_symlink_alias_rules(self):
        a = self.location
        nested = a / "nested"
        no_hg_commit = a / "hg-empty"
        relative = a / "relative"
        nested.mkdir()
        no_hg_commit.mkdir()
        relative.mkdir()
        (a / ".hg").mkdir()
        (a / ".hg" / "opencode").write_text("cached-project-id\n")
        (no_hg_commit / ".hg").mkdir()
        alias = self.root / "shortcut"
        alias.symlink_to(a, target_is_directory=True)
        outside = self.root / "external-target"
        outside.mkdir()
        outside_alias = self.root / "outside-link"
        outside_alias.symlink_to(outside, target_is_directory=True)
        self.configure([a, nested, no_hg_commit, relative], directory=a)
        sid = "hg-" + uuid.uuid4().hex
        self.native_create_session(sid, a)
        self.native(
            "session.compact", sessionID=sid, itemID="hg-move-barrier-" + uuid.uuid4().hex, delivery="steer"
        )
        self.native("session.awaitIdle", sessionID=sid)
        receipt = self.native("session.move", sessionID=sid, directory=str(a), delivery="queue")
        hg_id = receipt["payload"]["projectID"]
        self.assertNotEqual(hg_id, "global")
        receipt = self.native("session.move", sessionID=sid, directory=str(nested), delivery="queue")
        self.assertEqual(receipt["payload"]["projectID"], hg_id)
        receipt = self.native("session.move", sessionID=sid, directory=str(no_hg_commit), delivery="queue")
        self.assertEqual(receipt["payload"]["projectID"], "global")
        receipt = self.native("session.move", sessionID=sid, directory=".", delivery="queue")
        relative_payload = receipt["payload"]
        self.assertEqual(relative_payload["location"]["directory"], str(a))
        receipt = self.native("session.move", sessionID=sid, directory="relative", delivery="queue")
        self.assertEqual(receipt["payload"]["location"]["directory"], str(relative))
        lexical = str(alias / ".." / "shortcut")
        receipt = self.native("session.move", sessionID=sid, directory=lexical, delivery="queue")
        alias_payload = receipt["payload"]
        self.assertEqual(alias_payload["location"]["directory"], os.path.normpath(lexical))
        self.assertEqual(alias_payload["projectID"], hg_id)
        self.assertIn("..", alias_payload["subpath"])
        self.native("session.awaitIdle", sessionID=sid)
        before = self.native_inbox(sid)
        status, error = self.native_raw("session.move", sessionID=sid, directory=str(outside_alias))
        self.assertEqual(status, 400)
        self.assertFalse(error["ok"])
        self.assertEqual(self.native_inbox(sid), before)

    @unittest.skipUnless(shutil.which("hg"), "Mercurial binary is unavailable")
    def test_hg_first_sorted_root_changeset(self):
        committed = self.root / "hg-committed"
        cached_committed = self.root / "hg-cached-committed"
        committed.mkdir()
        cached_committed.mkdir()
        subprocess.run(["hg", "init", str(committed)], check=True, capture_output=True, text=True, timeout=15)
        (committed / "file").write_text("fixture")
        subprocess.run(
            ["hg", "add", "file"], cwd=committed, check=True, capture_output=True, text=True, timeout=15
        )
        hg_env = os.environ.copy()
        hg_env["HGUSER"] = "Public Fixture <tester@example.invalid>"
        subprocess.run(
            ["hg", "-R", str(committed), "commit", "-m", "root"],
            check=True, capture_output=True, text=True, env=hg_env, timeout=15
        )
        first_root = sorted(subprocess.run(
            ["hg", "-R", str(committed), "log", "-r", "roots(all())", "-T", "{node}\\n"],
            check=True, capture_output=True, text=True, timeout=15
        ).stdout.splitlines())[0]
        subprocess.run(["hg", "init", str(cached_committed)], check=True, capture_output=True, text=True, timeout=15)
        (cached_committed / "file").write_text("fixture")
        subprocess.run(
            ["hg", "add", "file"], cwd=cached_committed, check=True, capture_output=True, text=True, timeout=15
        )
        subprocess.run(
            ["hg", "-R", str(cached_committed), "commit", "-m", "root"],
            check=True, capture_output=True, text=True, env=hg_env, timeout=15
        )
        (cached_committed / ".hg" / "opencode").write_text("cached-over-roots\n")
        self.configure([self.location, committed, cached_committed], directory=self.location)
        sid = "hg-root-" + uuid.uuid4().hex
        self.native_create_session(sid, self.location)
        receipt = self.native("session.move", sessionID=sid, directory=str(committed), delivery="queue")
        self.assertEqual(receipt["payload"]["projectID"], first_root)
        receipt = self.native("session.move", sessionID=sid, directory=str(cached_committed), delivery="queue")
        self.assertEqual(receipt["payload"]["projectID"], "cached-over-roots")

    def test_move_expands_home_and_resolves_relative_directory(self):
        profile = self.root / "profile"
        home = profile / "home"
        home_target = home / "target"
        home_target.mkdir(parents=True)
        manifest = fixture.manifest(
            self.root / "locations.json",
            [
                {"directory": str(self.location), "model": "fixture-A", "toolPolicy": "none"},
                {"directory": str(home), "model": "fixture-A", "toolPolicy": "none"},
                {"directory": str(home_target), "model": "fixture-A", "toolPolicy": "none"},
            ],
        )
        self.server.close()
        self.server = fixture.LocationServer(
            self.root,
            self.provider,
            manifest=manifest,
            extra=("--restart-recovery", "off"),
            directory=self.location,
            profile=profile,
        )
        sid = "home-" + uuid.uuid4().hex
        self.native_create_session(sid, self.location)
        barrier = self.native(
            "session.compact", sessionID=sid, itemID="home-move-barrier", delivery="steer"
        )
        self.native("session.awaitIdle", sessionID=sid)
        move_ids = []
        receipt = self.native("session.move", sessionID=sid, directory="~/target", delivery="queue")
        move_ids.append(receipt["id"])
        self.assertEqual(receipt["payload"]["location"]["directory"], str(home_target))
        receipt = self.native("session.move", sessionID=sid, directory="~", delivery="queue")
        move_ids.append(receipt["id"])
        self.assertEqual(receipt["payload"]["location"]["directory"], str(home))
        receipt = self.native("session.move", sessionID=sid, directory=".", delivery="queue")
        move_ids.append(receipt["id"])
        self.assertEqual(receipt["payload"]["location"]["directory"], str(self.location))
        self.native("session.awaitIdle", sessionID=sid)
        inbox = self.native_inbox(sid)
        self.assertEqual([item["itemID"] for item in inbox], [barrier["id"], *move_ids])
        for item_id in move_ids:
            self.native("session.inbox.cancel", sessionID=sid, itemID=item_id)
        self.native("session.inbox.cancel", sessionID=sid, itemID=barrier["id"])

    def test_native_manifest_sessions_keep_receipts_order_and_local_models(self):
        a = self.location
        a_sub = a / "sub"
        b = self.root / "B"
        b_sub = b / "sub"
        b_second_sub = b / "second"
        for path in (a_sub, b_sub, b_second_sub):
            path.mkdir(parents=True)
        self.configure([a, a_sub, b, b_sub, b_second_sub], directory=a)
        session_a = "manifest-a-" + uuid.uuid4().hex
        session_b = "manifest-b-" + uuid.uuid4().hex
        self.native_create_session(session_a, a)
        self.native_create_session(session_b, b)

        compact_a = self.native(
            "session.compact", sessionID=session_a, itemID="manifest-a-compact", delivery="steer"
        )
        compact_b = self.native(
            "session.compact", sessionID=session_b, itemID="manifest-b-compact", delivery="steer"
        )
        self.native("session.awaitIdle", sessionID=session_a)
        self.native("session.awaitIdle", sessionID=session_b)
        move_a = self.native("session.move", sessionID=session_a, directory="sub", delivery="queue")
        move_b_first = self.native("session.move", sessionID=session_b, directory="sub", delivery="queue")
        move_b_second = self.native("session.move", sessionID=session_b, directory="second", delivery="queue")
        self.native("session.awaitIdle", sessionID=session_a)
        self.native("session.awaitIdle", sessionID=session_b)
        self.assertEqual(compact_a["type"], "compaction")
        self.assertEqual(move_a["payload"]["location"]["directory"], str(a_sub))
        self.assertEqual(move_b_first["payload"]["location"]["directory"], str(b_sub))
        self.assertEqual(move_b_second["payload"]["location"]["directory"], str(b_second_sub))

        inbox_a = self.native_inbox(session_a)
        inbox_b = self.native_inbox(session_b)
        self.assertEqual([item["itemID"] for item in inbox_a], [compact_a["id"], move_a["id"]])
        self.assertEqual([item["type"] for item in inbox_a], ["compaction", "move"])
        self.assertEqual([item["itemID"] for item in inbox_b], [compact_b["id"], move_b_first["id"], move_b_second["id"]])
        self.assertEqual([item["type"] for item in inbox_b], ["compaction", "move", "move"])

        status, conflict = self.native_raw(
            "session.compact", sessionID=session_b, itemID=compact_a["id"], delivery="queue"
        )
        self.assertEqual(status, 409)
        self.assertFalse(conflict["ok"])
        status, cross_type = self.native_raw(
            "session.compact", sessionID=session_b, itemID=move_b_first["id"], delivery="queue"
        )
        self.assertEqual(status, 409)
        self.assertFalse(cross_type["ok"])

        db = self.server.db
        manifest_path = self.root / "locations.json"
        self.server.close()
        self.server = fixture.LocationServer(
            self.root,
            self.provider,
            manifest=manifest_path,
            extra=("--restart-recovery", "off"),
            directory=a,
            db=db,
        )
        self.assertEqual(self.native_inbox(session_a), inbox_a)
        self.assertEqual(self.native_inbox(session_b), inbox_b)

        for sid, items in ((session_a, inbox_a), (session_b, inbox_b)):
            for item in items:
                if item["type"] == "move":
                    self.native("session.inbox.cancel", sessionID=sid, itemID=item["itemID"])
            for item in items:
                if item["type"] == "compaction":
                    self.native("session.inbox.cancel", sessionID=sid, itemID=item["itemID"])

        marker_a = "location-model-A-" + uuid.uuid4().hex
        marker_b = "location-model-B-" + uuid.uuid4().hex
        self.native("session.prompt", sessionID=session_a, itemID="prompt-" + uuid.uuid4().hex, text=marker_a)
        self.native("session.awaitIdle", sessionID=session_a)
        self.native("session.prompt", sessionID=session_b, itemID="prompt-" + uuid.uuid4().hex, text=marker_b)
        self.native("session.awaitIdle", sessionID=session_b)
        request_a = [item for item in self.provider.requests if marker_a in json.dumps(item["messages"])]
        request_b = [item for item in self.provider.requests if marker_b in json.dumps(item["messages"])]
        self.assertEqual(len(request_a), 1)
        self.assertEqual(len(request_b), 1)
        self.assertEqual(request_a[0]["model"], "fixture-A")
        self.assertEqual(request_b[0]["model"], "fixture-B")

    def test_selector_through_http_created_profile_and_user_move_barrier(self):
        scenarios = {
            "selector-c-first": [("compact", "c-first"), ("prompt", "selector-c-first-s1"), ("prompt", "selector-c-first-s2")],
            "selector-c-middle": [("prompt", "selector-c-middle-s1"), ("compact", "c-middle"), ("prompt", "selector-c-middle-s2")],
            "selector-c-last": [("prompt", "selector-c-last-s1"), ("prompt", "selector-c-last-s2"), ("compact", "c-last")],
            "selector-move-barrier": [("prompt", "user-before-move"), ("move", "move-barrier"), ("compact", "after-move"), ("prompt", "user-after-move")],
            "selector-queue": [("prompt-queue", "queue-1"), ("prompt-queue", "queue-2")],
        }
        move_id = None
        expected_selectors = {}
        db = self.server.db
        for sid, events in scenarios.items():
            self.provider.hold = threading.Event()
            self.create_session(sid)
            self.assertEqual(self.prompt(sid, "held-root-" + sid)[0], 200)
            def resume_held_session():
                try:
                    self.server.command("session.resume", "resume-" + sid, sessionID=sid)
                except OSError:
                    return

            worker = threading.Thread(target=resume_held_session, daemon=True)
            worker.start()
            deadline = time.monotonic() + 10
            while not self.provider.requests and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertTrue(self.provider.requests, "provider request is held before seed admission")
            expected_ids = []
            steers = []
            for kind, item_id in events:
                if kind == "compact":
                    status, _ = self.compact(sid, item_id, "queue")
                    self.assertEqual(status, 200)
                    steers.append(item_id)
                elif kind == "move":
                    status, _ = self.request("POST", f"/api/session/{sid}/move", {"directory": str(self.location), "delivery": "queue"})
                    self.assertEqual(status, 204)
                    move_id = next(item["id"] for item in self.inbox(sid) if item["type"] == "move")
                    steers.append(move_id)
                else:
                    status, _ = self.prompt(sid, item_id, "queue" if kind == "prompt-queue" else "steer")
                    self.assertEqual(status, 200)
                expected_ids.append(move_id if kind == "move" else item_id)
            for item_id in steers:
                status, _ = self.request("PATCH", f"/api/session/{sid}/inbox/{item_id}", {"delivery": "steer"})
                self.assertEqual(status, 204)
            pending = self.inbox(sid)
            self.assertEqual([item["id"] for item in pending], expected_ids)
            self.assertTrue(all(item["delivery"] == ("queue" if kind == "prompt-queue" else "steer") for item, (kind, _) in zip(pending, events)))
            if sid in ("selector-c-first", "selector-c-middle", "selector-c-last"):
                expected_selectors[sid] = next(item for item in pending if item["type"] == "compaction")
            if sid == "selector-move-barrier":
                expected_selectors["selector-move-before"] = next(item for item in pending if item["id"] == "user-before-move")
                expected_selectors["selector-move-after"] = next(item for item in pending if item["type"] == "move")
            if sid == "selector-queue":
                expected_selectors[sid] = next(item for item in pending if item["id"] == "queue-1")
            self.assertEqual(len(self.provider.requests), 1)

            owned_process = self.server.process
            os.killpg(owned_process.pid, signal.SIGKILL)
            owned_process.wait(timeout=8)
            self.server.close()
            self.provider.close()
            worker.join(timeout=8)
            self.assertFalse(worker.is_alive(), "resume caller stopped with its owned server")
            self.provider = fixture.ScriptedProvider()
            self.server = fixture.LocationServer(
                self.root,
                self.provider,
                extra=("--tui-compat", "on", "--restart-recovery", "off"),
                db=db,
                directory=self.location,
            )

        env = os.environ.copy()
        env["M3_CONTROL_DB"] = str(db)
        env["M3_SELECTOR_EXPECTED"] = json.dumps(expected_selectors)
        selector = env["OPENCODE_M3_CONTROL_SELECTOR"]
        test = "selector_obeys_steer_barriers_queue_scope_and_is_non_consuming"
        command = [selector, "--exact", test, "--ignored", "--nocapture"]
        env["M3_SELECTOR_PHASE"] = "before-user-cancel"
        self.server.close()
        self.provider.close()
        subprocess.run(command, cwd=ROOT, env=env, check=True, timeout=60, capture_output=True, text=True)
        self.provider = fixture.ScriptedProvider()
        self.server = fixture.LocationServer(self.root, self.provider, extra=("--tui-compat", "on", "--restart-recovery", "off"), db=db, directory=self.location)
        status, _ = self.request("DELETE", "/api/session/selector-move-barrier/inbox/user-before-move")
        self.assertEqual(status, 204)
        self.server.close()
        self.provider.close()
        env["M3_SELECTOR_PHASE"] = "after-user-cancel"
        subprocess.run(command, cwd=ROOT, env=env, check=True, timeout=60, capture_output=True, text=True)
        self.provider = fixture.ScriptedProvider()
        self.server = fixture.LocationServer(self.root, self.provider, extra=("--tui-compat", "on", "--restart-recovery", "off"), db=db, directory=self.location)

    def test_held_model_request_keeps_unhandled_controls_pending_without_extra_call(self):
        self.provider.hold = threading.Event()
        self.assertEqual(self.prompt(self.sid, "held-input")[0], 200)
        response = {}

        def resume():
            response["value"] = self.server.command("session.resume", "resume-held", sessionID=self.sid)

        worker = threading.Thread(target=resume, daemon=True)
        worker.start()
        deadline = time.monotonic() + 10
        while not self.provider.requests and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(self.provider.requests, "provider request began")
        before_history = self.history()
        status, before_session = self.request("GET", f"/api/session/{self.sid}")
        self.assertEqual(status, 200)
        status, first = self.compact(self.sid, "held-control")
        self.assertEqual(status, 200)
        status, _ = self.request(
            "POST", f"/api/session/{self.sid}/move", {"directory": str(self.location)}
        )
        self.assertEqual(status, 204)
        pending_before_change = self.inbox()
        self.assertEqual([item["type"] for item in pending_before_change], ["compaction", "move"])
        move_item = pending_before_change[1]
        status, _ = self.request("PATCH", f"/api/session/{self.sid}/inbox/{first['data']['id']}", {"delivery": "queue"})
        self.assertEqual(status, 204)
        status, _ = self.request("DELETE", f"/api/session/{self.sid}/inbox/{move_item['id']}")
        self.assertEqual(status, 204)
        user_marker = "queued-user-after-control-" + uuid.uuid4().hex
        user_id = "held-user-behind-control"
        status, _ = self.request(
            "POST",
            f"/api/session/{self.sid}/prompt",
            {"id": user_id, "text": user_marker, "delivery": "queue", "resume": False},
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(self.provider.requests), 1)
        self.assertEqual(self.history(), before_history)
        status, after_session = self.request("GET", f"/api/session/{self.sid}")
        self.assertEqual(status, 200)
        self.assertEqual(after_session["data"]["location"], before_session["data"]["location"])
        items = self.inbox()
        self.assertEqual([item["id"] for item in items], [first["data"]["id"], user_id])
        self.assertEqual([item["type"] for item in items], ["compaction", "user"])
        self.assertEqual([item["delivery"] for item in items], ["queue", "queue"])
        self.provider.release.set()
        worker.join(timeout=20)
        self.assertFalse(worker.is_alive(), "resume completed after provider release")
        self.assertEqual(response["value"][0], 200)
        status, result = self.server.command("session.awaitIdle", "idle-held", sessionID=self.sid)
        self.assertEqual(status, 200)
        self.assertTrue(result["ok"])
        self.assertEqual(len(self.provider.requests), 1)
        settled_history = self.history()
        status, response = self.server.command("session.resume", "resume-still-blocked", sessionID=self.sid)
        self.assertEqual(status, 200)
        self.assertTrue(response["ok"])
        self.assertEqual(len(self.provider.requests), 1)
        self.assertEqual(self.inbox(), items)
        self.assertEqual(self.history(), settled_history)
        self.provider.hold = threading.Event()
        status, _ = self.request("DELETE", f"/api/session/{self.sid}/inbox/{first['data']['id']}")
        self.assertEqual(status, 204)
        next_resume = {}

        def resume_queued_user():
            next_resume["value"] = self.server.command("session.resume", "resume-queued-user", sessionID=self.sid)

        next_worker = threading.Thread(target=resume_queued_user, daemon=True)
        next_worker.start()
        deadline = time.monotonic() + 10
        while len(self.provider.requests) < 2 and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertEqual(len(self.provider.requests), 2)
        self.assertIn(user_marker, json.dumps(self.provider.requests[1]["messages"]))
        self.assertNotIn("held-control", json.dumps(self.provider.requests[1]["messages"]))
        self.provider.release.set()
        next_worker.join(timeout=20)
        self.assertFalse(next_worker.is_alive(), "queued user resume completed after provider release")
        self.assertEqual(next_resume["value"][0], 200)
        status, result = self.server.command("session.awaitIdle", "idle-queued-user", sessionID=self.sid)
        self.assertEqual(status, 200)
        self.assertTrue(result["ok"])
        self.assertEqual(len(self.provider.requests), 2)
        items = self.inbox()
        self.assertEqual(self.inbox(), [])
        history_after_user = json.dumps(self.history())
        self.assertEqual(history_after_user.count(user_marker), 1)
        self.assertNotIn("held-control", history_after_user)

    def test_steered_compaction_stays_pending_across_held_boundaries(self):
        for control_type in ("compaction",):
            sid = "held-steer-" + control_type + "-" + uuid.uuid4().hex
            self.create_session(sid)
            self.provider.release.clear()
            self.provider.hold = threading.Event()
            request_count = len(self.provider.requests)
            root_text = "held root " + uuid.uuid4().hex
            status, _ = self.request(
                "POST",
                f"/api/session/{sid}/prompt",
                {"id": "root-" + uuid.uuid4().hex, "text": root_text, "delivery": "steer", "resume": False},
            )
            self.assertEqual(status, 200)
            resumed = {}

            def resume_root():
                resumed["result"] = self.server.command("session.resume", "resume-" + uuid.uuid4().hex, sessionID=sid)

            worker = threading.Thread(target=resume_root, daemon=True)
            worker.start()
            self.assertTrue(self.provider.hold.wait(timeout=10), "provider confirmed the held root request")
            self.assertEqual(len(self.provider.requests), request_count + 1)

            before_history = self.history(sid)
            status, before_session = self.request("GET", f"/api/session/{sid}")
            self.assertEqual(status, 200)
            control_id = "held-" + control_type + "-" + uuid.uuid4().hex
            status, response = self.compact(sid, control_id)
            self.assertEqual(status, 200)
            item = response["data"]
            self.assertEqual(item["type"], "compaction")
            self.assertEqual(item["delivery"], "steer")
            self.assertEqual(self.inbox(sid), [item])
            self.assertEqual(len(self.provider.requests), request_count + 1)
            self.assertEqual(self.history(sid), before_history)
            status, during_session = self.request("GET", f"/api/session/{sid}")
            self.assertEqual(status, 200)
            self.assertEqual(during_session["data"]["location"], before_session["data"]["location"])
            self.assertEqual(
                during_session["data"].get("summary"), before_session["data"].get("summary")
            )

            self.provider.release.set()
            worker.join(timeout=20)
            self.assertFalse(worker.is_alive(), "held root request completed after provider release")
            self.assertEqual(resumed["result"][0], 200)
            status, idle = self.server.command("session.awaitIdle", "idle-" + uuid.uuid4().hex, sessionID=sid)
            self.assertEqual(status, 200)
            self.assertTrue(idle["ok"])
            self.assertEqual(len(self.provider.requests), request_count + 1)
            self.assertEqual(self.inbox(sid), [item])
            completed_history = self.history(sid)
            self.assertNotIn(item["id"], json.dumps(completed_history))
            root_user = [
                message
                for message in completed_history
                if message["type"] == "user"
                and message["text"] == root_text
            ]
            self.assertEqual(len(root_user), 1)
            assistant = [
                message
                for message in completed_history
                if message["type"] == "assistant"
                and any(part.get("text") == "plain provider response" for part in message["content"])
            ]
            self.assertEqual(len(assistant), 1)
            self.assertIn("completed", assistant[0]["time"])
            status, after_session = self.request("GET", f"/api/session/{sid}")
            self.assertEqual(status, 200)
            self.assertEqual(after_session["data"]["location"], before_session["data"]["location"])
            self.assertEqual(after_session["data"].get("summary"), before_session["data"].get("summary"))

    def test_explicit_resume_and_idle_leave_unhandled_control_without_success_or_model_call(self):
        status, _ = self.compact(self.sid, "unhandled-control")
        self.assertEqual(status, 200)
        before_history = self.history()
        before_inbox = self.inbox()
        status, resumed = self.server.command("session.resume", "resume-unhandled", sessionID=self.sid)
        self.assertEqual(status, 200)
        self.assertTrue(resumed["ok"])
        status, idle = self.server.command("session.awaitIdle", "idle-unhandled", sessionID=self.sid)
        self.assertEqual(status, 200)
        self.assertTrue(idle["ok"])
        self.assertEqual(len(self.provider.requests), 0)
        self.assertEqual(self.history(), before_history)
        self.assertEqual(self.inbox(), before_inbox)

    def test_unknown_session_control_returns_not_found(self):
        status, _ = self.compact("unknown-session", "unknown-compact")
        self.assertEqual(status, 404)
        status, _ = self.request("POST", "/api/session/unknown-session/move", {"directory": str(self.location)})
        self.assertEqual(status, 404)

    def test_legacy_native_user_upgrades_to_stable_v2_receipt_and_selector_input(self):
        from test_tui_mvp import App, Provider, TOKEN
        from unittest.mock import patch

        legacy_bin = os.environ["OPENCODE_M3_LEGACY_BIN"]
        legacy_host = os.environ["OPENCODE_M3_LEGACY_HOST"]
        selector = os.environ["OPENCODE_M3_CONTROL_SELECTOR"]
        with tempfile.TemporaryDirectory(prefix="m3-legacy-inbox-") as temp_dir:
            root = Path(temp_dir) / "profile"
            root.mkdir()
            provider = Provider()
            old = None
            current = None
            try:
                with patch.dict(
                    os.environ,
                    {"OPENCODE_RUST_BIN": legacy_bin, "OPENCODE_BRIDGE_HOST": legacy_host},
                ):
                    old = App(self, provider=provider, root=root)
                sid = "legacy-" + uuid.uuid4().hex
                old.create(id=sid)
                db = old.db
                item_id = "legacy-user-" + uuid.uuid4().hex
                original_text = "legacy pending user " + uuid.uuid4().hex
                command_id = "legacy-enqueue-" + uuid.uuid4().hex
                request = urllib.request.Request(
                    old.base + "/experimental/m2/command",
                    data=json.dumps(
                        {
                            "id": command_id,
                            "op": "session.enqueue",
                            "sessionID": sid,
                            "itemID": item_id,
                            "text": original_text,
                        }
                    ).encode(),
                    method="POST",
                    headers={
                        "Authorization": "Bearer " + TOKEN,
                        "Content-Type": "application/json",
                    },
                )
                with urllib.request.urlopen(request, timeout=10) as response:
                    self.assertEqual(response.status, 200)
                    enqueued = json.loads(response.read())
                self.assertEqual(enqueued["id"], command_id)
                self.assertTrue(enqueued["ok"])
                self.assertEqual(enqueued["result"]["sessionID"], sid)
                self.assertEqual(enqueued["result"]["itemID"], item_id)
                prompt_sid = "legacy-v2-prompt-" + uuid.uuid4().hex
                old.create(id=prompt_sid)
                prompt_item_id = "legacy-v2-item-" + uuid.uuid4().hex
                prompt_text = "retained V2 prompt " + uuid.uuid4().hex
                metadata = {"tag": "legacy-receipt"}
                status, old_receipt_response = old.call(
                    "POST",
                    f"/api/session/{prompt_sid}/prompt",
                    {
                        "id": prompt_item_id,
                        "text": prompt_text,
                        "metadata": metadata,
                        "delivery": "queue",
                        "resume": False,
                    },
                )
                self.assertEqual(status, 200)
                old_receipt = old_receipt_response["data"]
                old.stop()
                old = None

                current = App(self, provider=provider, root=root)
                self.assertEqual(Path(current.db), Path(db))
                status, response = current.call("GET", f"/api/session/{sid}/inbox")
                self.assertEqual(status, 200)
                items = response["data"]
                self.assertEqual(len(items), 1)
                item = items[0]
                self.assertEqual(item["id"], item_id)
                self.assertEqual(item["sessionID"], sid)
                self.assertEqual(item["type"], "user")
                self.assertEqual(item["payload"]["text"], original_text)
                self.assertEqual(item["delivery"], "queue")
                self.assertIn("time", item)
                status, prompt_items_response = current.call("GET", f"/api/session/{prompt_sid}/inbox")
                self.assertEqual(status, 200)
                prompt_item = prompt_items_response["data"][0]
                self.assertEqual(prompt_item, old_receipt)
                self.assertEqual(prompt_item["id"], prompt_item_id)
                self.assertEqual(prompt_item["payload"]["text"], prompt_text)
                self.assertEqual(
                    "metadata" in prompt_item["payload"], "metadata" in old_receipt["payload"]
                )
                self.assertEqual(
                    prompt_item["payload"].get("metadata"), old_receipt["payload"].get("metadata")
                )
                self.assertEqual(prompt_item["delivery"], "queue")
                self.assertEqual(prompt_item["time"], old_receipt["time"])

                status, _ = current.call(
                    "POST",
                    f"/api/session/{sid}/prompt",
                    {"id": item_id, "text": "changed retry text", "delivery": "queue", "resume": False},
                )
                self.assertEqual(status, 200)
                status, retry = current.call("GET", f"/api/session/{sid}/inbox")
                self.assertEqual(status, 200)
                self.assertEqual(retry["data"], [item])
                current.stop()
                current = None

                current = App(self, provider=provider, root=root)
                status, reopened = current.call("GET", f"/api/session/{sid}/inbox")
                self.assertEqual(status, 200)
                self.assertEqual(reopened["data"], [item])
                status, reopened_prompt = current.call("GET", f"/api/session/{prompt_sid}/inbox")
                self.assertEqual(status, 200)
                self.assertEqual(reopened_prompt["data"], [prompt_item])
                current.stop()
                current = None

                env = os.environ.copy()
                env["M3_CONTROL_DB"] = str(db)
                env["M3_LEGACY_SESSION"] = sid
                env["M3_LEGACY_EXPECTED"] = json.dumps(item)
                env["M3_LEGACY_PROMPT_SESSION"] = prompt_sid
                env["M3_LEGACY_PROMPT_EXPECTED"] = json.dumps(prompt_item)
                subprocess.run(
                    [selector, "--exact", "upgraded_legacy_input_is_selected_as_the_full_pending_item", "--ignored", "--nocapture"],
                    cwd=ROOT,
                    env=env,
                    check=True,
                    timeout=60,
                    capture_output=True,
                    text=True,
                )

                current = App(self, provider=provider, root=root)
                status, after_selector = current.call("GET", f"/api/session/{sid}/inbox")
                self.assertEqual(status, 200)
                self.assertEqual(after_selector["data"], [item])
                status, after_prompt_selector = current.call("GET", f"/api/session/{prompt_sid}/inbox")
                self.assertEqual(status, 200)
                self.assertEqual(after_prompt_selector["data"], [prompt_item])
            finally:
                if old is not None:
                    old.stop()
                if current is not None:
                    current.stop()
                provider.close()
