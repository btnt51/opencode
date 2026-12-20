from pathlib import Path
import time


def wait_for_single_marker(path, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.exists():
            lines = path.read_text().splitlines()
            if len(lines) == 1:
                return lines
        time.sleep(0.02)
    raise AssertionError(f"finalizer marker did not contain exactly one append: {path.name}")


def assert_single_marker(testcase, path):
    testcase.assertEqual(path.read_text().splitlines(), ["finalized"])


def wait_for_failed_plugin(bridge, instance, rpc_id, plugin_id, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        plugins = bridge.call("rpc.call", instance=instance, rpcID=rpc_id, method="plugins", input={}, timeoutMs=5000)
        match = next((plugin for plugin in plugins if plugin.get("id") == plugin_id), None)
        if match and match.get("status") == "failed":
            return match
        time.sleep(0.02)
    raise AssertionError(f"plugin did not reach failed state: {plugin_id}")
