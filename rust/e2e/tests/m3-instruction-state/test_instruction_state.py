import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from test_native_instructions import NativeAgent, NativeGateProvider, chat_message_contents, instruction_updates, public_event_data


class NativeInstructionState(unittest.TestCase):
    def test_instruction_state_survives_noop_null_remove_and_reopen(self):
        artifacts = Path(os.environ.get("OPENCODE_NI_ARTIFACTS", ""))
        if not artifacts.is_absolute() or not artifacts.is_dir():
            self.fail("setup failure: OPENCODE_NI_ARTIFACTS must name the supplied artifact directory")
        receipt_program = os.environ.get("OPENCODE_M3_INSTRUCTION_RECEIPT")
        if not receipt_program or not Path(receipt_program).is_absolute():
            self.fail("setup failure: OPENCODE_M3_INSTRUCTION_RECEIPT must name the supplied receipt command")

        session_id = "ses_m3_instruction_state"
        key = "m3.state"
        values = ["M3_STATE_A", "M3_STATE_B", "M3_STATE_C"]
        value_hashes = {
            value: hashlib.sha256(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()
            for value in values
        }
        with tempfile.TemporaryDirectory(prefix="m3-instruction-state-") as scratch:
            provider = NativeGateProvider()
            owners = []
            epochs = []

            def open_owner(reuse=False):
                owner = NativeAgent(provider, scratch, reuse=reuse, instructions="v2")
                owners.append(owner)
                return owner

            def prompt(owner, number, text):
                self.assertTrue(owner.command("session.prompt", sessionID=session_id, itemID=f"item_m3_state_{number}", text=text, resume=True)["ok"])
                request = provider.wait_request(number)
                self.assertTrue(owner.command("session.awaitIdle", sessionID=session_id)["ok"])
                self.assertEqual(owner.command("session.history", sessionID=session_id)["result"]["lastExecution"]["status"], "completed")
                return request

            def receipt(database):
                result = subprocess.run(
                    [sys.executable, receipt_program, str(database), session_id],
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                data = json.loads(result.stdout)
                self.assertEqual(data["schema"], 1)
                self.assertEqual(data["session"], session_id)
                self.assertEqual(data["key"], key)
                if not epochs:
                    epochs.append(data["epoch"])
                self.assertEqual(data["epoch"], epochs[0])
                revisions = data["instructionRevisions"]
                self.assertEqual(revisions, sorted(set(revisions)))
                return data

            def observed_context(request):
                return "\n".join(chat_message_contents(json.loads(request["body"]), "system"))

            def close_and_receipt(owner):
                self.assertTrue(owner.close() is None)
                return receipt(owner.database)

            try:
                owner = open_owner()
                self.assertTrue(owner.command("session.create", sessionID=session_id)["ok"])

                self.assertTrue(owner.command("session.instructions.entry.put", sessionID=session_id, key=key, value=values[0])["ok"])
                a_request = prompt(owner, 1, "observe A")
                self.assertIn(values[0], observed_context(a_request))
                a_receipt = close_and_receipt(owner)
                self.assertEqual(a_receipt["initial"]["present"], True)
                self.assertEqual(a_receipt["initial"]["value"], values[0])
                self.assertEqual(a_receipt["current"], a_receipt["initial"])
                owner = open_owner(reuse=True)

                before_noop = len(instruction_updates(owner.events))
                self.assertTrue(owner.command("session.instructions.entry.put", sessionID=session_id, key=key, value=values[0])["ok"])
                prompt(owner, 2, "observe unchanged A")
                self.assertEqual(len(instruction_updates(owner.events)), before_noop)
                noop_receipt = close_and_receipt(owner)
                self.assertEqual(noop_receipt["initial"], a_receipt["initial"])
                self.assertEqual(noop_receipt["current"], a_receipt["current"])
                self.assertEqual(noop_receipt["revision"], a_receipt["revision"])
                self.assertEqual(noop_receipt["instructionRevisions"], a_receipt["instructionRevisions"])
                owner = open_owner(reuse=True)

                requests = []
                self.assertTrue(owner.command("session.instructions.entry.put", sessionID=session_id, key=key, value=values[1])["ok"])
                b_request = prompt(owner, 3, "observe the updated saved context")
                requests.append(b_request)
                self.assertIn(values[1], observed_context(b_request))
                b_receipt = close_and_receipt(owner)
                self.assertEqual(b_receipt["initial"], a_receipt["initial"])
                self.assertEqual(b_receipt["current"]["value"], values[1])
                self.assertEqual(b_receipt["current"]["hash"], value_hashes[values[1]])
                self.assertEqual(b_receipt["storedValues"][b_receipt["current"]["hash"]], values[1])
                owner = open_owner(reuse=True)

                self.assertTrue(owner.command("session.instructions.entry.put", sessionID=session_id, key=key, value=values[2])["ok"])
                c_request = prompt(owner, 4, "observe the updated saved context")
                requests.append(c_request)
                self.assertIn(values[2], observed_context(c_request))
                b_context = observed_context(requests[0])
                c_context = observed_context(requests[1])
                self.assertIn(values[1], b_context)
                self.assertIn(values[2], c_context)
                history = owner.command("session.history", sessionID=session_id)["result"]
                history_system = "\n".join(chat_message_contents({"messages": history["messages"]}, "system"))
                self.assertLess(history_system.index(values[1]), history_system.index(values[2]))
                c_receipt = close_and_receipt(owner)
                self.assertEqual(c_receipt["initial"], a_receipt["initial"])
                self.assertEqual(c_receipt["current"]["present"], True)
                self.assertEqual(c_receipt["current"]["value"], values[2])
                self.assertNotEqual(c_receipt["current"]["hash"], a_receipt["initial"]["hash"])
                self.assertEqual(c_receipt["storedValues"][a_receipt["initial"]["hash"]], values[0])
                self.assertEqual(c_receipt["storedValues"][c_receipt["current"]["hash"]], values[2])
                self.assertEqual(c_receipt["storedValues"][value_hashes[values[1]]], values[1])
                owner = open_owner(reuse=True)

                self.assertTrue(owner.command("session.instructions.entry.put", sessionID=session_id, key=key, value=None)["ok"])
                prompt(owner, 5, "observe explicit null")
                null_updates = instruction_updates(owner.events)
                null_revision = public_event_data(null_updates[-1]).get("revision")
                self.assertIsNotNone(null_revision)
                null_receipt = close_and_receipt(owner)
                self.assertEqual(null_receipt["initial"], a_receipt["initial"])
                self.assertEqual(null_receipt["initial"]["present"], True)
                self.assertEqual(null_receipt["initial"]["value"], values[0])
                self.assertEqual(null_receipt["current"]["present"], True)
                self.assertIsNone(null_receipt["current"]["value"])
                null_hash = hashlib.sha256(b"null").hexdigest()
                self.assertEqual(null_receipt["current"]["hash"], null_hash)
                self.assertIsNone(null_receipt["storedValues"][null_hash])
                self.assertEqual(null_receipt["storedValues"][a_receipt["initial"]["hash"]], values[0])
                self.assertEqual(null_receipt["storedValues"][c_receipt["current"]["hash"]], values[2])
                self.assertEqual(null_receipt["instructionRevisions"], sorted(null_receipt["instructionRevisions"]))

                owner = open_owner(reuse=True)
                self.assertTrue(owner.command("session.instructions.entry.remove", sessionID=session_id, key=key)["ok"])
                remove_request = prompt(owner, 6, "observe removal after null")
                self.assertIn("no longer applies", json.dumps(remove_request["body"], ensure_ascii=False))
                after_remove_count = len(instruction_updates(owner.events))
                self.assertGreater(after_remove_count, 0)
                self.assertTrue(owner.close() is None)
                removed = receipt(owner.database)
                self.assertEqual(removed["initial"], null_receipt["initial"])
                self.assertEqual(removed["current"], {"present": False})
                self.assertEqual(removed["storedValues"], null_receipt["storedValues"])
                self.assertEqual(removed["storedValues"][value_hashes[values[1]]], values[1])
                self.assertEqual(removed["instructionRevisions"], sorted(removed["instructionRevisions"]))
                self.assertGreater(len(removed["instructionRevisions"]), len(null_receipt["instructionRevisions"]))

                owner = open_owner(reuse=True)
                before_reopen_updates = len(instruction_updates(owner.events))
                final_request = prompt(owner, 7, "reopen without instruction changes")
                final_context = observed_context(final_request)
                self.assertIn("no longer applies", final_context)
                self.assertLess(final_context.index(values[1]), final_context.index(values[2]))
                self.assertEqual(len(instruction_updates(owner.events)), before_reopen_updates)
                self.assertTrue(owner.close() is None)
                reopened = receipt(owner.database)
                self.assertEqual(reopened["initial"], removed["initial"])
                self.assertEqual(reopened["current"], removed["current"])
                self.assertEqual(reopened["storedValues"], removed["storedValues"])
                self.assertEqual(reopened["storedValues"][value_hashes[values[1]]], values[1])
                self.assertEqual(reopened["instructionRevisions"], removed["instructionRevisions"])
                self.assertEqual(reopened["revision"], removed["revision"])
                (artifacts / "m3-instruction-state.json").write_text(
                    json.dumps({"initial": a_receipt, "unchanged": noop_receipt, "after_b": b_receipt, "after_c": c_receipt, "after_null": null_receipt, "after_remove": removed, "after_reopen": reopened}, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
            finally:
                for owner in owners:
                    if owner.process.poll() is None:
                        owner.close()
                provider.close()
