"""Public HTTP coverage for normal plugin instance cleanup."""

import collections
import http.client
import json
import unittest

from test_instance_selection import Provider, Server, TOKEN


class InstanceCleanupTests(unittest.TestCase):
    def test_normal_server_close_releases_all_selected_activations(self):
        for profile in ("promise", "effect"):
            with self.subTest(profile=profile):
                provider = Provider(profile)
                server = None
                try:
                    server = Server(profile, provider)
                    cases = [
                        ("A1", server.a, server.alpha, "A1 first"),
                        ("B1", server.b, server.alpha, "B1 first"),
                        ("A2", server.a, server.alpha, "A2 first"),
                        ("A3", server.a, server.beta, "A3 first"),
                    ]
                    receipts = []
                    for session_id, directory, plugin_path, prompt_text in cases:
                        server.create(session_id, directory, plugin_path, profile)
                        requests_before = len(provider.seen)
                        retry_path = directory / "instance-retry.jsonl"
                        baseline = len(retry_path.read_text().splitlines()) if retry_path.exists() else 0
                        provider.expect(session_id, directory, baseline)
                        _, history = server.prompt(session_id, f"cleanup-{session_id}", prompt_text)
                        self.assertEqual(history["lastExecution"]["status"], "completed")
                        self.assertEqual(history["lastExecution"]["itemID"], f"cleanup-{session_id}")
                        self.assertEqual(history["lastExecution"]["steps"], 1)
                        self.assertEqual(
                            history["lastExecution"]["physicalAttempts"],
                            2 if profile == "promise" else 1,
                        )
                        self.assertEqual(
                            [entry[2] for entry in provider.seen[requests_before:]],
                            [1, 2] if profile == "promise" else [1],
                        )
                        self.assertTrue(provider.responses)
                        receipt = provider.responses[-1][1]
                        key = "beta" if plugin_path.name.startswith("beta") else "alpha"
                        if profile == "promise":
                            self.assertEqual(receipt["key"], key)
                            self.assertEqual(receipt["location"], str(directory))
                            self.assertEqual(provider.seen[-1][2], 2)
                            self.assertTrue(receipt["activation"])
                            activation = receipt["activation"]
                        else:
                            self.assertEqual(receipt["x-fixture-key"], key)
                            self.assertEqual(receipt["x-fixture-location"], str(directory))
                            self.assertEqual(provider.seen[-1][2], 1)
                            self.assertTrue(receipt["x-fixture-instance"])
                            activation = receipt["x-fixture-instance"]
                        receipts.append((activation, key, str(directory)))

                    self.assertEqual(len(receipts), 4)
                    self.assertEqual(receipts[0][0], receipts[2][0])
                    self.assertNotEqual(receipts[0][0], receipts[1][0])
                    self.assertNotEqual(receipts[0][0], receipts[3][0])
                    self.assertEqual(len(provider.responses), 4)
                    self.assertEqual(len(provider.seen), 8 if profile == "promise" else 4)

                    lifecycle_paths = (server.a / "instance-lifecycle.jsonl",
                                       server.b / "instance-lifecycle.jsonl")
                    lifecycle = [
                        json.loads(line)
                        for path in lifecycle_paths
                        if path.exists()
                        for line in path.read_text().splitlines()
                    ]
                    setups = [row for row in lifecycle if row["kind"] == "setup"]
                    releases = [row for row in lifecycle if row["kind"] == "release"]
                    self.assertEqual(len(setups), 3)
                    self.assertEqual(len(releases), 0)
                    setup_keys = collections.Counter(
                        (row["activation"], row["profile"], row["key"], row["location"])
                        for row in setups
                    )
                    self.assertEqual(
                        setup_keys,
                        collections.Counter(
                            (activation, profile, key, location)
                            for activation, key, location in {
                                (activation, key, location)
                                for activation, key, location in receipts
                            }
                        ),
                    )

                    connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=70)
                    connection.request(
                        "POST",
                        "/experimental/m2/command",
                        body=json.dumps({"id": "cleanup-close", "op": "close"}).encode(),
                        headers={
                            "Authorization": f"Bearer {TOKEN}",
                            "Content-Type": "application/json",
                        },
                    )
                    response = connection.getresponse()
                    body = json.loads(response.read())
                    connection.close()
                    self.assertEqual(response.status, 200)
                    self.assertEqual(body, {"id": "cleanup-close", "ok": True, "result": None})
                    self.assertEqual(server.process.wait(timeout=70), 0)

                    lifecycle = [
                        json.loads(line)
                        for path in lifecycle_paths
                        if path.exists()
                        for line in path.read_text().splitlines()
                    ]
                    setups = [row for row in lifecycle if row["kind"] == "setup"]
                    releases = [row for row in lifecycle if row["kind"] == "release"]
                    setup_keys = collections.Counter(
                        (row["activation"], row["profile"], row["key"], row["location"])
                        for row in setups
                    )
                    release_keys = collections.Counter(
                        (row["activation"], row["profile"], row["key"], row["location"])
                        for row in releases
                    )
                    self.assertEqual(len(setups), 3)
                    self.assertEqual(len(releases), 3)
                    self.assertEqual(len(lifecycle), 6)
                    self.assertEqual(setup_keys, release_keys)
                    self.assertEqual(
                        setup_keys,
                        collections.Counter(
                            (activation, profile, key, location)
                            for activation, key, location in {
                                (activation, key, location)
                                for activation, key, location in receipts
                            }
                        ),
                    )
                finally:
                    if server:
                        server.stop()
                    provider.close()


if __name__ == "__main__":
    unittest.main()
