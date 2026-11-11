import hashlib
import time
import unittest

import test_mcp_auth


class MCPLogoutPublicTests(unittest.TestCase):
    def test_logout_removes_oauth_credentials_idempotently(self):
        inner = test_mcp_auth.MCPAuthPublicTests("test_accept_persist")
        self.addCleanup(lambda: self.assertTrue(inner.doCleanups()))
        inner.setUp()
        inner.test_accept_persist()

        baseline_config = inner.config_path.read_bytes()
        baseline_transcript = inner._fixture_transcript()
        seed = inner._activate_and_read()
        first_started = time.perf_counter()
        first = inner._command("logout-first", ["mcp", "logout", "owned"])
        first_elapsed = time.perf_counter() - first_started
        first_readback = inner._activate_and_read()
        second_started = time.perf_counter()
        second = inner._command("logout-second", ["mcp", "logout", "owned"])
        second_elapsed = time.perf_counter() - second_started
        second_readback = inner._activate_and_read()
        restart_started = time.perf_counter()
        restarted = inner._restart_service()
        restart_elapsed = time.perf_counter() - restart_started
        final_config = inner.config_path.read_bytes()
        final_transcript = inner._fixture_transcript()

        credentials = seed["connections"]
        credential = credentials[0] if len(credentials) == 1 else {}
        summarize_connections = lambda connections: {
            "count": len(connections),
            "types": [connection.get("type") for connection in connections],
            "id_sha256": [
                hashlib.sha256(connection["id"].encode()).hexdigest()
                for connection in connections
                if isinstance(connection.get("id"), str)
            ],
        }
        inner.public["mcp_logout"] = {
            "seed_credential_count": len(credentials),
            "seed_credential_id_sha256": hashlib.sha256(credential["id"].encode()).hexdigest()
            if isinstance(credential.get("id"), str)
            else None,
            "seed_credential_type": credential.get("type"),
            "seed_credential_method": credential.get("method"),
            "seed_credential_label_type": type(credential.get("label")).__name__,
            "first": {
                "exit": first.returncode,
                "stdout": first.stdout.decode("utf-8", errors="replace"),
                "stderr_byte_count": len(first.stderr),
                "stderr_sha256": hashlib.sha256(first.stderr).hexdigest(),
                "elapsed_seconds": first_elapsed,
                "connections": summarize_connections(first_readback["connections"]),
            },
            "second": {
                "exit": second.returncode,
                "stdout": second.stdout.decode("utf-8", errors="replace"),
                "stderr_byte_count": len(second.stderr),
                "stderr_sha256": hashlib.sha256(second.stderr).hexdigest(),
                "elapsed_seconds": second_elapsed,
                "connections": summarize_connections(second_readback["connections"]),
            },
            "restart_elapsed_seconds": restart_elapsed,
            "after_restart_connections": summarize_connections(restarted["connections"]),
            "config_sha256_before": hashlib.sha256(baseline_config).hexdigest(),
            "config_sha256_after": hashlib.sha256(final_config).hexdigest(),
            "transcript_before": baseline_transcript,
            "transcript_after": final_transcript,
        }
        inner._write_public()

        self.assertEqual(len(credentials), 1)
        self.assertEqual(credential.get("type"), "credential")
        self.assertEqual(credential.get("method"), "oauth")
        self.assertIsInstance(credential.get("id"), str)
        self.assertIsInstance(credential.get("label"), str)
        self.assertEqual(first.returncode, 0)
        self.assertEqual(first.stdout, b"Removed OAuth credentials for owned\n")
        self.assertEqual(first.stderr, b"")
        self.assertEqual(first_readback["connections"], [])
        self.assertEqual(second.returncode, 0)
        self.assertEqual(second.stdout, b"No stored credentials for owned\n")
        self.assertEqual(second.stderr, b"")
        self.assertEqual(second_readback["connections"], [])
        self.assertEqual(restarted["connections"], [])
        self.assertEqual(final_config, baseline_config)
        self.assertEqual(final_transcript, baseline_transcript)
