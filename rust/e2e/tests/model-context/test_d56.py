from pathlib import Path
import tempfile
import time
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
BROKEN = "fixture.model-context.d56.broken"
HEALTHY = "fixture.model-context.d56.healthy"
CALL_FAILED = r"\Apublic bridge operation rpc\.call failed with code CALL_FAILED\Z"
PLUGIN = Path(__file__).with_name("d56.ts").resolve()


class ModelContextD56(unittest.TestCase):
    def test_reload_scope_failure(self):
        self.check_scope("failScope")

    def test_reload_scope_interruption(self):
        self.check_scope("interruptScope")

    def check_scope(self, method):
        with tempfile.TemporaryDirectory(prefix="model-context-d56-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "d56-marker"
            scope = workspace / "d56-scope-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]
                self.assertFalse(owner.exists())
                self.assertFalse(scope.exists())
                records = bridge.call(
                    "rpc.call", instance=instance, rpcID="fixture.model-context.d56",
                    method=method, input={}, timeoutMs=5000,
                )
                assert_single_marker(self, scope)
                self.assertFalse(owner.exists())
                expected = [
                    ("baseline", "", "A1-B"),
                    ("select A2", "", "A1-B"),
                    ("reload", "ABC", "A2-B"),
                    ("repeat reload", "ABC", "A2-B"),
                    ("exit B scope", "AC", "A2"),
                    ("dispose B again", "", "A2"),
                    ("reload AC", "AC", "A2"),
                    ("dispose C", "A", "A2"),
                    ("reload A", "A", "A2"),
                    ("dispose A", "", "z"),
                    ("reload original", "", "z"),
                ]
                self.assertEqual(len(records), len(expected))
                for record, (step, journal, name) in zip(records, expected):
                    self.assertEqual(record, {"journal": journal, "name": name}, step)

                bridge.dispose(instance)
                wait_for_single_marker(owner)
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)
                bridge.close()
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)

    def test_effect_reload_preserves_healthy_model_after_transform_failure(self):
        plugins = [str(Path(__file__).with_name(f"d56-{name}.ts").resolve()) for name in ("broken", "healthy")]
        with tempfile.TemporaryDirectory(prefix="model-context-d56-") as temp:
            workspace = Path(temp).resolve()
            broken = workspace / "d56-broken-marker"
            healthy = workspace / "d56-healthy-marker"
            trace = workspace / "d56-broken-trace"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=plugins,
                )["instance"]

                def invoke(method, rpc=HEALTHY, deadline=None):
                    timeout = 5000 if deadline is None else int((deadline - time.monotonic()) * 1000)
                    self.assertGreater(timeout, 0, f"deadline expired waiting for {method}")
                    try:
                        result = bridge.call(
                            "rpc.call", instance=instance, rpcID=rpc, method=method, input={},
                            timeoutMs=timeout, timeout=timeout / 1000,
                        )
                    except AssertionError as error:
                        raise AssertionError(f"{rpc}.{method}: {error}") from None
                    self.assertFalse(healthy.exists())
                    return result

                def check_disabled_rpc(deadline=None):
                    while True:
                        timeout = 5000 if deadline is None else int((deadline - time.monotonic()) * 1000)
                        self.assertGreater(timeout, 0, "deadline expired waiting for RPC removal")
                        try:
                            bridge.call(
                                "rpc.call", instance=instance, rpcID=BROKEN, method="ping", input={},
                                timeoutMs=timeout, timeout=timeout / 1000,
                            )
                        except AssertionError as error:
                            self.assertRegex(str(error), CALL_FAILED)
                            return
                        if deadline is None:
                            self.fail("disabled plugin RPC succeeded after second reload")
                        time.sleep(min(0.02, max(0, deadline - time.monotonic())))

                def check_catalog(result, name):
                    self.assertEqual(result["chat"], [name], result)
                    self.assertEqual(result["image"], ["i"], result)
                    self.assertIs(result["chatMatches"], True, result)
                    self.assertIs(result["imageMatches"], True, result)

                def check_reads(count, name):
                    for _ in range(2):
                        result = invoke("read")
                        check_catalog(result, name)
                        for key in ("beforeList", "afterList", "afterImage"):
                            self.assertEqual(result[key], count, result)
                    self.assertEqual(invoke("ping"), count)

                def check_failure():
                    self.assertEqual(trace.read_text().splitlines(), ["z-partial"])
                    assert_single_marker(self, broken)

                original = invoke("ping", BROKEN)
                calls = invoke("ping")
                self.assertGreater(original, 0)
                self.assertGreater(calls, 0)
                check_reads(calls, "z-prior-healthy")
                self.assertEqual(invoke("ping", BROKEN), original)
                self.assertIs(invoke("arm", BROKEN), True)
                self.assertFalse(trace.exists())
                self.assertFalse(broken.exists())
                self.assertFalse(healthy.exists())

                first = invoke("reload")
                deadline = time.monotonic() + 5
                self.assertIs(first["isUndefined"], True, first)
                self.assertEqual(first["before"], calls, first)
                self.assertLessEqual(calls + 1, first["after"], first)
                self.assertLessEqual(first["after"], first["afterList"], first)
                self.assertLessEqual(first["afterList"], calls + 2, first)
                check_catalog(first, "z-healthy")
                while True:
                    state = invoke("status", deadline=deadline)
                    if state["status"] == "failed":
                        break
                    self.assertLess(time.monotonic(), deadline, state)
                    time.sleep(min(0.02, max(0, deadline - time.monotonic())))
                self.assertIs(state["modelTransform"], True, state)
                check_disabled_rpc(deadline)
                wait_for_single_marker(broken, timeout=deadline - time.monotonic())
                self.assertLessEqual(time.monotonic(), deadline)
                check_failure()
                self.assertEqual(invoke("ping"), calls + 2)
                check_reads(calls + 2, "z-healthy")

                second = invoke("reload")
                self.assertIs(second["isUndefined"], True, second)
                self.assertEqual(second["before"], calls + 2, second)
                for key in ("after", "beforeList", "afterList", "afterImage"):
                    self.assertEqual(second[key], calls + 3, second)
                check_catalog(second, "z-healthy")
                check_disabled_rpc()
                self.assertEqual(invoke("status"), {"status": "failed", "modelTransform": True})
                check_reads(calls + 3, "z-healthy")
                check_failure()
                self.assertFalse(healthy.exists())

                bridge.dispose(instance)
                wait_for_single_marker(healthy)
                check_failure()
                assert_single_marker(self, healthy)
                bridge.close()
                check_failure()
                assert_single_marker(self, healthy)
