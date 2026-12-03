import json
import tempfile
import unittest
from pathlib import Path

from test_m3b_retry import Client, sse_echo


class BatchAllowanceTests(unittest.TestCase):
    def test_two_steers_batch_and_reset_logical_step_allowance(self):
        with tempfile.TemporaryDirectory(prefix="m3-batch-allowance-") as temporary:
            profile = Path(temporary) / "profile"
            profile.mkdir()
            client = Client(profile, max_steps=2, tool_policy="auto", accounting="logical")
            self.addCleanup(client.stop)

            client.create("batch")
            gate = client.provider.gate()
            client.provider.add(200, sse_echo("echo-root", "root"))
            client.provider.add(200, sse_echo("echo-followup", "followup"))
            client.provider.add()
            client.prompt("batch", "root", "root input")

            first_request, response = client.provider.received.get(timeout=10)
            self.assertIs(response, gate)
            self.assertEqual(first_request["tool_choice"], "auto")
            self.assertTrue(any(tool.get("function", {}).get("name") == "echo" for tool in first_request["tools"]))

            period = client.event("execution.period.started", lambda event: event.get("sessionID") == "batch")
            for item_id, value in (("followup-a", "first steer"), ("followup-b", "second steer")):
                status, result = client.call("session.steer", "batch", ident=f"steer-{item_id}", itemID=item_id, text=value)
                client.assert_ok(status, result)
            self.assertEqual(len(client.provider.requests), 1)

            gate.release()
            self.assertTrue(gate.done.wait(timeout=5))
            client.event(
                "tool.completed",
                lambda event: event.get("sessionID") == "batch" and event.get("callID") == "echo-root",
            )
            promotion = client.event(
                "inbox.promoted",
                lambda event: event.get("sessionID") == "batch"
                and event.get("periodID") == period["periodID"]
                and event.get("afterStep") == 1,
            )
            self.assertEqual(promotion["itemID"], "root")
            self.assertEqual(promotion["itemIDs"], ["followup-a", "followup-b"])
            self.assertEqual(promotion["afterStep"], 1)

            second_request = client.provider.received.get(timeout=10)[0]
            self.assertEqual(second_request["tool_choice"], "auto")
            self.assertTrue(any(tool.get("function", {}).get("name") == "echo" for tool in second_request["tools"]))
            second_users = [message["content"] for message in second_request["messages"] if message.get("role") == "user"]
            self.assertEqual(second_users, ["root input", "first steer", "second steer"])

            client.event("tool.completed", lambda event: event.get("sessionID") == "batch" and event.get("callID") == "echo-followup")
            third_request = client.provider.received.get(timeout=10)[0]
            self.assertEqual(third_request["tool_choice"], "none")
            self.assertEqual(json.dumps(third_request["messages"]).count("CRITICAL - MAXIMUM STEPS REACHED"), 1)

            terminal = client.terminal("batch", "root")
            self.assertEqual(terminal["status"], "completed")
            self.assertEqual((terminal["steps"], terminal["physicalAttempts"]), (3, 3))
            settled = client.event(
                "execution.period.settled",
                lambda event: event.get("sessionID") == "batch" and event.get("periodID") == period["periodID"],
            )
            self.assertEqual(settled["outcome"], "succeeded")
            self.assertEqual(len(client.provider.requests), 3)
            observed = list(client.seen_events.queue)
            period_promotions = [
                (event.get("itemID"), event.get("itemIDs"), event.get("afterStep"))
                for name, event in observed
                if name == "inbox.promoted"
                and event.get("sessionID") == "batch"
                and event.get("periodID") == period["periodID"]
            ]
            self.assertEqual(
                period_promotions,
                [("root", ["root"], 0), ("root", ["followup-a", "followup-b"], 1)],
            )
            starts = [
                event
                for name, event in observed
                if name == "execution.started"
                and event.get("sessionID") == "batch"
                and event.get("periodID") == period["periodID"]
            ]
            self.assertEqual(len(starts), 1)
            self.assertEqual(starts[0]["itemID"], "root")
            completions = [
                event
                for name, event in observed
                if name == "execution.completed"
                and event.get("sessionID") == "batch"
                and event.get("periodID") == period["periodID"]
            ]
            self.assertEqual(len(completions), 1)
            self.assertEqual(completions[0]["itemID"], "root")
            self.assertEqual(
                sum(name == "execution.period.started" and event.get("periodID") == period["periodID"] for name, event in observed),
                1,
            )
            self.assertEqual(
                sum(name == "tool.completed" and event.get("periodID") == period["periodID"] for name, event in observed),
                2,
            )
            self.assertEqual(
                [
                    event["callID"]
                    for name, event in observed
                    if name == "tool.completed" and event.get("periodID") == period["periodID"]
                ],
                ["echo-root", "echo-followup"],
            )

            history = client.history("batch")
            users = [message for message in history["messages"] if message.get("role") == "user"]
            self.assertEqual(
                [(message["itemID"], message["content"]) for message in users],
                [("root", "root input"), ("followup-a", "first steer"), ("followup-b", "second steer")],
            )
            self.assertEqual(history["inbox"], [])
            self.assertEqual(history["lastExecution"]["itemID"], "root")
            self.assertEqual((history["lastExecution"]["steps"], history["lastExecution"]["physicalAttempts"]), (3, 3))
            echo_calls = [
                call
                for message in history["messages"]
                if message.get("role") == "assistant" and message.get("tool_calls")
                for call in message["tool_calls"]
            ]
            self.assertEqual([call["id"] for call in echo_calls], ["echo-root", "echo-followup"])
            echo_results = [
                (message["tool_call_id"], message["content"])
                for message in history["messages"]
                if message.get("role") == "tool"
            ]
            self.assertEqual(echo_results, [("echo-root", "JS:root"), ("echo-followup", "JS:followup")])
            self.assertNotIn("CRITICAL - MAXIMUM STEPS REACHED", json.dumps(history))


if __name__ == "__main__":
    unittest.main()
