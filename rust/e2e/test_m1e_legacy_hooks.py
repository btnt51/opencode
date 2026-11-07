import json
import os
import select
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).parent
FIXTURES = ROOT / "fixtures" / "m1e"
MISSING = object()


class Bridge:
    def __init__(self, directory):
        self.process = subprocess.Popen(
            [
                os.environ["OPENCODE_RUST_BIN"],
                "bridge",
                "--bun",
                os.environ["OPENCODE_BUN"],
                "--host",
                os.environ["OPENCODE_BRIDGE_HOST"],
            ],
            cwd=directory,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.sequence = 0
        self.pending = {}

    def request(self, op, **fields):
        request_id = self.send(op, **fields)
        return self.receive(request_id)

    def send(self, op, **fields):
        self.sequence += 1
        request_id = self.sequence
        self.process.stdin.write(json.dumps({"id": request_id, "op": op, **fields}) + "\n")
        self.process.stdin.flush()
        return request_id

    def receive(self, request_id):
        if request_id in self.pending:
            return self.pending.pop(request_id)
        deadline = __import__("time").monotonic() + 65
        while True:
            remaining = deadline - __import__("time").monotonic()
            if remaining <= 0 or not select.select([self.process.stdout], [], [], remaining)[0]:
                raise AssertionError(f"timed out waiting for public reply {request_id}")
            line = self.process.stdout.readline()
            if not line:
                raise AssertionError("bridge exited before replying")
            reply = json.loads(line)
            if reply.get("id") == request_id:
                return reply
            self.pending[reply.get("id")] = reply

    def close(self):
        if self.process.poll() is None:
            try:
                reply_id = self.send("close")
                reply = self.receive(reply_id)
                if not reply.get("ok"):
                    raise AssertionError(f"bridge close failed: {reply.get('error', {}).get('code')}")
            finally:
                self.process.stdin.close()
                self.process.wait(timeout=10)
        self.process.stdout.close()
        self.process.stderr.close()


class LegacyHooks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m1e-")
        self.directory = Path(self.temp.name)
        self.fixture_temp = tempfile.TemporaryDirectory(prefix="m1e-fixtures-", dir=FIXTURES)
        self.fixture_directory = Path(self.fixture_temp.name)
        self.bridge = Bridge(self.directory)
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(self.fixture_temp.cleanup)
        self.addCleanup(self.bridge.close)

    def fixture(self, source, name="plugin.ts"):
        path = self.fixture_directory / name
        path.write_text(source)
        return str(path)

    def open(self, plugin, mode="legacy", op="instance.open"):
        request = {"directory": str(self.directory), "plugins": plugin if isinstance(plugin, list) else [plugin]}
        if mode is not None:
            request["mode"] = mode
        reply = self.bridge.request(op, **request)
        self.assertTrue(reply.get("ok"), reply)
        return reply["result"]["instance"]

    def execute(self, instance, args=MISSING, context=None, name="echo"):
        input_value = {
            "name": name,
            "args": {"text": "x"} if args is MISSING else args,
            "context": {"sessionID": "s", "messageID": "m", "agent": "a", "callID": "c"}
            if context is None
            else context,
        }
        request = {"rpcID": "opencode.bridge.legacyTools", "method": "execute", "input": input_value}
        if instance is not None:
            request["instance"] = instance
        return self.bridge.request("rpc.call", **request)

    def wait_for_path(self, path):
        import time

        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if path.exists():
                return
            time.sleep(0.01)
        self.fail(f"expected public fixture marker was not created: {path.name}")

    def execute_request(self, instance, args=None, timeout_ms=None, context=None):
        fields = {
            "rpcID": "opencode.bridge.legacyTools",
            "method": "execute",
            "input": {
                "name": "echo",
                "args": args,
                "context": {"sessionID": "s", "messageID": "m", "agent": "a", "callID": "c"}
                if context is None
                else context,
            },
        }
        if instance is not None:
            fields["instance"] = instance
        if timeout_ms is not None:
            fields["timeoutMs"] = timeout_ms
        return self.bridge.send("rpc.call", **fields)

    def test_typed_fixture_and_default_host_open(self):
        opened = self.bridge.request("open", mode="legacy", directory=str(self.directory), plugins=[str(FIXTURES / "legacy.ts")])
        self.assertTrue(opened.get("ok"), opened)
        result = self.execute(None)["result"]
        payload = json.loads(result["content"])
        self.assertEqual(payload["text"], "x")
        self.assertEqual(payload["sessionID"], "s")
        self.assertEqual(payload["messageID"], "m")
        self.assertEqual(payload["agent"], "a")
        self.assertFalse(payload["aborted"])
        self.assertEqual(result["metadata"], {})

    def test_typed_hook_fixture_preserves_tool_result(self):
        instance = self.open(str(FIXTURES / "hooks-typed.ts"))
        result = self.execute(instance)["result"]
        self.assertEqual(result, {"content": "x", "metadata": {"title": ""}})

    def test_hook_order_original_args_and_detached_replacement(self):
        plugin_a = self.fixture('''
import type { Plugin } from "@opencode-ai/plugin"
import { tool } from "@opencode-ai/plugin/tool"
const fixture: Plugin = async () => ({
  tool: { echo: tool({ description: "Echo", args: { text: tool.schema.string() }, async execute(args) { return args.text } }) },
  async "tool.execute.before"(_input, output) { output.args.text += "A"; output.args = { text: "replacement" } },
  async "tool.execute.after"(_input, output) { output.output += "1" },
})
export default fixture
''', "a.ts")
        replacement_seen = self.directory / "replacement-seen"
        plugin_b = self.fixture('''
import type { Plugin } from "@opencode-ai/plugin"
import { tool } from "@opencode-ai/plugin/tool"
import { writeFile } from "node:fs/promises"
const fixture: Plugin = async () => ({
  tool: { other: tool({ description: "Other", args: {}, async execute() { return "other" } }) },
  async "tool.execute.before"(_input, output) { await writeFile(__MARKER__, output.args.text); output.args.text += "B" },
  async "tool.execute.after"(_input, output) { output.output += "2"; output.title = "done" },
})
export default fixture
'''.replace("__MARKER__", json.dumps(str(replacement_seen))), "b.ts")
        instance = self.open([plugin_a, plugin_b])
        result = self.execute(instance, {"text": "x"})
        self.assertTrue(result.get("ok"), result)
        self.assertEqual(result["result"], {"content": "xA12", "metadata": {"title": "done"}})
        self.assertEqual(replacement_seen.read_text(), "replacement")

    def test_after_hook_success_mutation_and_metadata(self):
        plugin = self.fixture('''
import type { Plugin } from "@opencode-ai/plugin"
import { tool } from "@opencode-ai/plugin/tool"
const fixture: Plugin = async () => ({
  tool: { echo: tool({ description: "Echo", args: { text: tool.schema.string() }, async execute(args) { return args.text } }) },
  async "tool.execute.after"(_input, output) { output.output += "1"; output.title = "done"; output.metadata.extra = true },
})
export default fixture
''')
        instance = self.open(plugin)
        reply = self.execute(instance, {"text": "x", "unknown": 1})
        self.assertTrue(reply.get("ok"), reply)
        self.assertEqual(reply["result"], {"content": "x1", "metadata": {"title": "done", "extra": True}})

    def test_after_metadata_replacement_and_title_precedence(self):
        plugin = self.fixture('''
import type { Plugin } from "@opencode-ai/plugin"
import { tool } from "@opencode-ai/plugin/tool"
const fixture: Plugin = async () => ({
  tool: { echo: tool({ description: "Echo", args: {}, async execute() { return { output: "x", metadata: { before: true, title: "metadata-title" }, title: "structured-title" } } }) },
  async "tool.execute.after"(_input, output) { output.metadata = { replaced: true, title: "replacement-title" }; output.title = "final-title" },
})
export default fixture
''')
        instance = self.open(plugin)
        reply = self.execute(instance, {})
        self.assertTrue(reply.get("ok"), reply)
        self.assertEqual(reply["result"], {"content": "x", "metadata": {"replaced": True, "title": "final-title"}})

    def test_invalid_envelopes_and_unknown_tool_do_not_execute_hooks(self):
        marker = self.directory / "hook-ran"
        plugin = self.fixture(f'''
import type {{ Plugin }} from "@opencode-ai/plugin"
import {{ tool }} from "@opencode-ai/plugin/tool"
import {{ writeFile }} from "node:fs/promises"
const fixture: Plugin = async () => ({{
  tool: {{ echo: tool({{ description: "Echo", args: {{ text: tool.schema.string() }}, async execute(args) {{ return args.text }} }}) }},
  async "tool.execute.before"() {{ await writeFile({json.dumps(str(marker))}, "ran") }},
}})
export default fixture
''')
        instance = self.open(plugin)
        self.assertFalse(marker.exists())
        self.assertFalse(self.execute(instance, name="missing").get("ok"))
        self.assertFalse(marker.exists())
        bad_context = self.execute(instance, context={"sessionID": "", "messageID": "m", "agent": "a", "callID": "c"})
        self.assertFalse(bad_context.get("ok"))
        self.assertFalse(marker.exists())
        missing_context = self.bridge.request(
            "rpc.call",
            instance=instance,
            rpcID="opencode.bridge.legacyTools",
            method="execute",
            input={"name": "echo", "args": {"text": "x"}},
        )
        self.assertFalse(missing_context.get("ok"))
        self.assertFalse(marker.exists())
        for raw_args in (None, [], "scalar", 7):
            bad_args = self.execute(instance, args=raw_args)
            self.assertFalse(bad_args.get("ok"))
            self.assertFalse(marker.exists())

    def test_before_failure_and_schema_failure_are_sanitized(self):
        plugin = self.fixture('''
import type { Plugin } from "@opencode-ai/plugin"
import { tool } from "@opencode-ai/plugin/tool"
const fixture: Plugin = async () => ({
  tool: { echo: tool({ description: "Echo", args: { text: tool.schema.string().min(2) }, async execute(args) { return args.text } }) },
  async "tool.execute.before"(_input, output) { output.args.text = "repaired" },
})
export default fixture
''')
        instance = self.open(plugin)
        repaired = self.execute(instance, {"text": "x"})
        self.assertTrue(repaired.get("ok"), repaired)
        self.assertEqual(repaired["result"]["content"], "repaired")

    def test_invalid_original_after_before_prevents_executor_and_after(self):
        executor = self.directory / "invalid-original-executor"
        after = self.directory / "invalid-original-after"
        plugin = self.fixture(f'''
import type {{ Plugin }} from "@opencode-ai/plugin"
import {{ tool }} from "@opencode-ai/plugin/tool"
import {{ writeFile }} from "node:fs/promises"
const fixture: Plugin = async () => ({{
  tool: {{ echo: tool({{ description: "Echo", args: {{ text: tool.schema.string().min(3) }}, async execute() {{ await writeFile({json.dumps(str(executor))}, "ran"); return "x" }} }}) }},
  async "tool.execute.before"() {{}},
  async "tool.execute.after"() {{ await writeFile({json.dumps(str(after))}, "ran") }},
}})
export default fixture
''')
        instance = self.open(plugin)
        reply = self.execute(instance, {"text": "x"})
        self.assertFalse(reply.get("ok"))
        self.assertEqual(reply["error"]["code"], "CALL_FAILED")
        self.assertFalse(executor.exists())
        self.assertFalse(after.exists())

    def test_malformed_after_fields_and_hook_attachments_fail_before_repair(self):
        cases = [
            ("title", "output.title = 7", 'output.title = "repaired"'),
            ("output", "output.output = 7", 'output.output = "repaired"'),
            ("metadata", "output.metadata = []", "output.metadata = {}"),
            ("attachments", "output.attachments = []", "output.attachments = undefined"),
        ]
        for field, malformed, repair in cases:
            with self.subTest(field=field):
                marker = self.directory / f"later-{field}"
                first = self.fixture(f'''
import type {{ Plugin }} from "@opencode-ai/plugin"
import {{ tool }} from "@opencode-ai/plugin/tool"
const fixture: Plugin = async () => ({{
  tool: {{ echo: tool({{ description: "Echo", args: {{ text: tool.schema.string() }}, async execute(args) {{ return args.text }} }}) }},
  async "tool.execute.after"(_input, output) {{ {malformed} }},
}})
export default fixture
''', f"{field}-first.ts")
                second = self.fixture(f'''
import type {{ Plugin }} from "@opencode-ai/plugin"
import {{ writeFile }} from "node:fs/promises"
const fixture: Plugin = async () => ({{
  async "tool.execute.after"(_input, output) {{ {repair}; await writeFile({json.dumps(str(marker))}, "ran") }},
}})
export default fixture
''', f"{field}-second.ts")
                instance = self.open([first, second])
                reply = self.execute(instance, {"text": "x"})
                self.assertFalse(reply.get("ok"))
                self.assertEqual(reply["error"]["code"], "CALL_FAILED")
                self.assertFalse(marker.exists())

    def test_raw_after_args_vs_zod_defaults_and_stripping(self):
        plugin = self.fixture('''
import type { Plugin } from "@opencode-ai/plugin"
import { tool } from "@opencode-ai/plugin/tool"
const fixture: Plugin = async () => ({
  tool: { echo: tool({ description: "Echo", args: { text: tool.schema.string(), mode: tool.schema.string().default("default") }, async execute(args) { return JSON.stringify(args) } }) },
  async "tool.execute.after"(input, output) { output.metadata.rawArgs = input.args; output.metadata.rawHasMode = Object.hasOwn(input.args, "mode") },
})
export default fixture
''')
        instance = self.open(plugin)
        reply = self.execute(instance, {"text": "x", "unknown": 7})
        self.assertTrue(reply.get("ok"), reply)
        result = reply["result"]
        self.assertEqual(json.loads(result["content"]), {"text": "x", "mode": "default"})
        self.assertEqual(result["metadata"]["rawArgs"], {"text": "x", "unknown": 7})
        self.assertFalse(result["metadata"]["rawHasMode"])

    def test_detached_scalar_is_not_adopted(self):
        plugin = self.fixture('''
import type { Plugin } from "@opencode-ai/plugin"
import { tool } from "@opencode-ai/plugin/tool"
const fixture: Plugin = async () => ({
  tool: { echo: tool({ description: "Echo", args: { text: tool.schema.string() }, async execute(args) { return args.text } }) },
  async "tool.execute.before"(_input, output) { output.args = "detached scalar" },
})
export default fixture
''')
        instance = self.open(plugin)
        reply = self.execute(instance, {"text": "original"})
        self.assertTrue(reply.get("ok"), reply)
        self.assertEqual(reply["result"]["content"], "original")

    def test_malformed_intermediate_after_output_fails_even_if_later_repaired(self):
        first = self.fixture('''
import type { Plugin } from "@opencode-ai/plugin"
import { tool } from "@opencode-ai/plugin/tool"
const fixture: Plugin = async () => ({
  tool: { echo: tool({ description: "Echo", args: { text: tool.schema.string() }, async execute(args) { return args.text } }) },
  async "tool.execute.after"(_input, output) { output.output = 7 },
})
export default fixture
''', "first.ts")
        second = self.fixture('''
import type { Plugin } from "@opencode-ai/plugin"
const fixture: Plugin = async () => ({
  async "tool.execute.after"(_input, output) { output.output = String(output.output) },
})
export default fixture
''', "second.ts")
        instance = self.open([first, second])
        reply = self.execute(instance)
        self.assertFalse(reply.get("ok"))
        self.assertEqual(reply["error"]["code"], "CALL_FAILED")
        self.assertNotIn("stack", reply["error"]["message"].lower())

    def test_attachments_are_rejected_in_structured_output(self):
        plugin = self.fixture('''
import type { Plugin } from "@opencode-ai/plugin"
import { tool } from "@opencode-ai/plugin/tool"
const fixture: Plugin = async () => ({
  tool: { echo: tool({ description: "Echo", args: {}, async execute() { return { output: "x", attachments: [] } } }) },
})
export default fixture
''')
        instance = self.open(plugin)
        reply = self.execute(instance, {})
        self.assertFalse(reply.get("ok"))
        self.assertEqual(reply["error"]["code"], "CALL_FAILED")

    def test_before_hook_failure_short_circuits_executor_and_after(self):
        executor = self.directory / "executor-ran"
        after = self.directory / "after-ran"
        later_before = self.directory / "later-before-ran"
        plugin = self.fixture(f'''
import type {{ Plugin }} from "@opencode-ai/plugin"
import {{ tool }} from "@opencode-ai/plugin/tool"
import {{ writeFile }} from "node:fs/promises"
const fixture: Plugin = async () => ({{
  tool: {{ echo: tool({{ description: "Echo", args: {{ text: tool.schema.string() }}, async execute() {{ await writeFile({json.dumps(str(executor))}, "ran"); return "x" }} }}) }},
  async "tool.execute.before"() {{ throw new Error("SENTINEL_PRIVATE") }},
  async "tool.execute.after"() {{ await writeFile({json.dumps(str(after))}, "ran") }},
}})
export default fixture
''')
        later = self.fixture(f'''
import type {{ Plugin }} from "@opencode-ai/plugin"
import {{ writeFile }} from "node:fs/promises"
const fixture: Plugin = async () => ({{
  async "tool.execute.before"() {{ await writeFile({json.dumps(str(later_before))}, "ran") }},
}})
export default fixture
''', "later-before.ts")
        instance = self.open([plugin, later])
        reply = self.execute(instance)
        self.assertFalse(reply.get("ok"))
        self.assertEqual(reply["error"]["code"], "CALL_FAILED")
        self.assertNotIn("SENTINEL_PRIVATE", reply["error"]["message"])
        self.assertFalse(later_before.exists())
        self.assertFalse(executor.exists())
        self.assertFalse(after.exists())

    def test_executor_failure_skips_after_hooks(self):
        after = self.directory / "after-ran"
        plugin = self.fixture(f'''
import type {{ Plugin }} from "@opencode-ai/plugin"
import {{ tool }} from "@opencode-ai/plugin/tool"
import {{ writeFile }} from "node:fs/promises"
const fixture: Plugin = async () => ({{
  tool: {{ echo: tool({{ description: "Echo", args: {{}}, async execute() {{ throw new Error("EXECUTOR_PRIVATE") }} }}) }},
  async "tool.execute.after"() {{ await writeFile({json.dumps(str(after))}, "ran") }},
}})
export default fixture
''')
        instance = self.open(plugin)
        reply = self.execute(instance, {})
        self.assertFalse(reply.get("ok"))
        self.assertEqual(reply["error"]["code"], "CALL_FAILED")
        self.assertNotIn("EXECUTOR_PRIVATE", reply["error"]["message"])
        self.assertFalse(after.exists())

    def test_pending_before_timeout_returns_once(self):
        marker = self.directory / "before-started"
        executor = self.directory / "executor-after-timeout"
        plugin = self.fixture(f'''
import type {{ Plugin }} from "@opencode-ai/plugin"
import {{ tool }} from "@opencode-ai/plugin/tool"
import {{ writeFile }} from "node:fs/promises"
const fixture: Plugin = async () => ({{
  tool: {{ echo: tool({{ description: "Echo", args: {{ text: tool.schema.string() }}, async execute(args) {{ await writeFile({json.dumps(str(executor))}, "ran"); return args.text }} }}) }},
  async "tool.execute.before"() {{ await writeFile({json.dumps(str(marker))}, "started"); await new Promise((resolve) => setTimeout(resolve, 1000)) }},
}})
export default fixture
''')
        instance = self.open(plugin)
        request_id = self.execute_request(instance, {"text": "x"}, timeout_ms=100)
        reply = self.bridge.receive(request_id)
        self.assertFalse(reply.get("ok"))
        self.assertEqual(reply["error"]["code"], "TIMEOUT")
        self.wait_for_path(marker)
        import time

        time.sleep(1.1)
        self.assertFalse(executor.exists())
        self.assertFalse(select.select([self.bridge.process.stdout], [], [], 0.1)[0])

    def test_pending_after_reload_cancels_before_reload_ack_and_reload_is_fresh(self):
        marker = self.directory / "after-started"
        dispose = self.directory / "disposed"
        calls = self.directory / "after-calls"
        later = self.directory / "later-after"
        plugin = self.fixture(f'''
import type {{ Plugin }} from "@opencode-ai/plugin"
import {{ tool }} from "@opencode-ai/plugin/tool"
import {{ appendFile, writeFile }} from "node:fs/promises"
const fixture: Plugin = async ({{ directory }}) => ({{
  tool: {{ echo: tool({{ description: "Echo", args: {{ text: tool.schema.string() }}, async execute(args) {{ return args.text }} }}) }},
  async "tool.execute.after"() {{ await writeFile({json.dumps(str(marker))}, "started"); await new Promise((resolve) => setTimeout(resolve, 500)); await appendFile({json.dumps(str(calls))}, "called\\n") }},
  async dispose() {{ await writeFile({json.dumps(str(dispose))}, "done") }},
}})
export default fixture
''')
        later_plugin = self.fixture(f'''
import type {{ Plugin }} from "@opencode-ai/plugin"
import {{ writeFile }} from "node:fs/promises"
const fixture: Plugin = async () => ({{ async "tool.execute.after"() {{ await writeFile({json.dumps(str(later))}, "ran") }} }})
export default fixture
''', "later.ts")
        instance = self.open([plugin, later_plugin])
        request_id = self.execute_request(instance, {"text": "x"})
        self.wait_for_path(marker)
        dispose.unlink(missing_ok=True)
        reload_id = self.bridge.send("instance.reload", instance=instance)
        replies = [self.bridge.receive(request_id), self.bridge.receive(reload_id)]
        call_reply = next(reply for reply in replies if reply["id"] == request_id)
        reload_reply = next(reply for reply in replies if reply["id"] == reload_id)
        self.assertFalse(call_reply.get("ok"))
        self.assertEqual(call_reply["error"]["code"], "CALL_CANCELLED")
        self.assertTrue(reload_reply.get("ok"), reload_reply)
        self.wait_for_path(dispose)
        import time

        time.sleep(0.6)
        self.assertFalse(later.exists())
        replacement = reload_reply["result"]["instance"]
        marker.unlink()
        dispose.unlink()
        clean = self.execute(replacement, {"text": "fresh"})
        self.assertTrue(clean.get("ok"), clean)
        self.assertEqual(clean["result"]["content"], "fresh")
        self.wait_for_path(marker)
        self.wait_for_path(later)
        time.sleep(0.6)
        self.assertEqual(calls.read_text().splitlines(), ["called", "called"])
        self.assertFalse(select.select([self.bridge.process.stdout], [], [], 0.1)[0])

    def test_pending_before_dispose_cancels_and_disposes_before_ack(self):
        marker = self.directory / "before-started"
        executor = self.directory / "executor-ran"
        disposed = self.directory / "disposed"
        plugin = self.fixture(f'''
import type {{ Plugin }} from "@opencode-ai/plugin"
import {{ tool }} from "@opencode-ai/plugin/tool"
import {{ writeFile }} from "node:fs/promises"
const fixture: Plugin = async () => ({{
  tool: {{ echo: tool({{ description: "Echo", args: {{ text: tool.schema.string() }}, async execute(args) {{ await writeFile({json.dumps(str(executor))}, "ran"); return args.text }} }}) }},
  async "tool.execute.before"() {{ await writeFile({json.dumps(str(marker))}, "started"); await new Promise((resolve) => setTimeout(resolve, 500)) }},
  async dispose() {{ await writeFile({json.dumps(str(disposed))}, "done") }},
}})
export default fixture
''')
        instance = self.open(plugin)
        request_id = self.execute_request(instance, {"text": "x"})
        self.wait_for_path(marker)
        dispose_id = self.bridge.send("instance.dispose", instance=instance)
        replies = [self.bridge.receive(request_id), self.bridge.receive(dispose_id)]
        call_reply = next(reply for reply in replies if reply["id"] == request_id)
        dispose_reply = next(reply for reply in replies if reply["id"] == dispose_id)
        self.assertFalse(call_reply.get("ok"))
        self.assertEqual(call_reply["error"]["code"], "CALL_CANCELLED")
        self.assertTrue(dispose_reply.get("ok"), dispose_reply)
        self.assertTrue(disposed.exists())
        self.assertFalse(executor.exists())

    def test_timeout_does_not_block_unrelated_instance(self):
        marker = self.directory / "slow-started"
        plugin = self.fixture(f'''
import type {{ Plugin }} from "@opencode-ai/plugin"
import {{ tool }} from "@opencode-ai/plugin/tool"
import {{ writeFile }} from "node:fs/promises"
const fixture: Plugin = async () => ({{
  tool: {{ echo: tool({{ description: "Echo", args: {{ text: tool.schema.string() }}, async execute(args) {{ return args.text }} }}) }},
  async "tool.execute.before"(input) {{ if (input.sessionID === "slow") {{ await writeFile({json.dumps(str(marker))}, "started"); await new Promise((resolve) => setTimeout(resolve, 600)) }} }},
}})
export default fixture
''')
        first = self.open(plugin)
        second = self.open(plugin)
        slow_id = self.execute_request(
            first,
            {"text": "slow"},
            timeout_ms=100,
            context={"sessionID": "slow", "messageID": "m", "agent": "a", "callID": "c"},
        )
        self.wait_for_path(marker)
        slow = self.bridge.receive(slow_id)
        self.assertFalse(slow.get("ok"))
        self.assertEqual(slow["error"]["code"], "TIMEOUT")
        import time

        time.sleep(0.6)
        fast = self.execute(second, {"text": "fast"}, context={"sessionID": "fast", "messageID": "m", "agent": "a", "callID": "c"})
        self.assertTrue(fast.get("ok"), fast)
        self.assertEqual(fast["result"]["content"], "fast")
        reused = self.execute(first, {"text": "reused"}, context={"sessionID": "again", "messageID": "m", "agent": "a", "callID": "c"})
        self.assertTrue(reused.get("ok"), reused)
        self.assertEqual(reused["result"]["content"], "reused")

    def test_dispose_waits_for_async_cleanup(self):
        marker = self.directory / "dispose-finished"
        plugin = self.fixture(f'''
import type {{ Plugin }} from "@opencode-ai/plugin"
import {{ tool }} from "@opencode-ai/plugin/tool"
import {{ writeFile }} from "node:fs/promises"
const fixture: Plugin = async () => ({{
  tool: {{ echo: tool({{ description: "Echo", args: {{}}, async execute() {{ return "x" }} }}) }},
  async dispose() {{ await new Promise((resolve) => setTimeout(resolve, 30)); await writeFile({json.dumps(str(marker))}, "done") }},
}})
export default fixture
''')
        instance = self.open(plugin)
        reply = self.bridge.request("instance.dispose", instance=instance)
        self.assertTrue(reply.get("ok"), reply)
        self.assertTrue(marker.exists())

    def test_after_hook_throw_skips_later_hooks_and_is_sanitized(self):
        later = self.directory / "later-after"
        first = self.fixture('''
import type { Plugin } from "@opencode-ai/plugin"
import { tool } from "@opencode-ai/plugin/tool"
const fixture: Plugin = async () => ({
  tool: { echo: tool({ description: "Echo", args: { text: tool.schema.string() }, async execute(args) { return args.text } }) },
  async "tool.execute.after"() { throw new Error("AFTER_PRIVATE") },
})
export default fixture
''', "first.ts")
        second = self.fixture(f'''
import type {{ Plugin }} from "@opencode-ai/plugin"
import {{ writeFile }} from "node:fs/promises"
const fixture: Plugin = async () => ({{
  async "tool.execute.after"() {{ await writeFile({json.dumps(str(later))}, "ran") }},
}})
export default fixture
''', "second.ts")
        instance = self.open([first, second])
        reply = self.execute(instance)
        self.assertFalse(reply.get("ok"))
        self.assertEqual(reply["error"]["code"], "CALL_FAILED")
        self.assertNotIn("AFTER_PRIVATE", reply["error"]["message"])
        self.assertFalse(later.exists())

    def test_nonfunction_hook_fails_activation_and_attempts_dispose(self):
        disposed = self.directory / "invalid-hook-disposed"
        plugin = self.fixture(f'''
import {{ writeFile }} from "node:fs/promises"
export default async () => ({{
  "tool.execute.before": 3,
  async dispose() {{ await writeFile({json.dumps(str(disposed))}, "done") }},
}})
''')
        reply = self.bridge.request("instance.open", mode="legacy", directory=str(self.directory), plugins=[plugin])
        self.assertFalse(reply.get("ok"))
        self.assertIn(reply["error"]["code"], ("OPEN_FAILED", "INSTANCE_FAILED"))
        self.assertTrue(disposed.exists())

    def test_bare_before_hook_remains_unsupported(self):
        plugin = self.fixture('''
export default async () => ({ before() {} })
''')
        reply = self.bridge.request("instance.open", mode="legacy", directory=str(self.directory), plugins=[plugin])
        self.assertFalse(reply.get("ok"))
        self.assertIn(reply["error"]["code"], ("OPEN_FAILED", "INSTANCE_FAILED"))

    def test_missing_mode_and_hook_only_activation(self):
        default_plugin = self.fixture('''
import type { Plugin } from "@opencode-ai/plugin"
const fixture: Plugin = async () => ({ async "tool.execute.before"() {} })
export default fixture
''')
        missing = self.bridge.request("instance.open", directory=str(self.directory), plugins=[default_plugin])
        self.assertFalse(missing.get("ok"))
        self.assertEqual(missing["error"]["code"], "INVALID_REQUEST")
        instance = self.open(default_plugin)
        self.assertTrue(instance)


if __name__ == "__main__":
    unittest.main()
