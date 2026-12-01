import json
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest


sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from test_native_instructions import NativeAgent, NativeGateProvider, chat_message_contents, instruction_updates, public_event_data, event_session


class NativeInstructionAssembly(unittest.TestCase):
    def test_combined_primary_request_and_legacy_upgrade(self):
        artifacts = Path(os.environ.get("OPENCODE_NI_ARTIFACTS", ""))
        if not artifacts.is_absolute() or not artifacts.is_dir():
            self.fail("setup failure: OPENCODE_NI_ARTIFACTS must name the supplied existing artifact directory")
        legacy_binary = Path(os.environ.get("OPENCODE_M3_LEGACY_BIN", ""))
        if not legacy_binary.is_absolute() or not legacy_binary.is_file():
            self.fail("setup failure: supplied immutable M3 legacy public producer is unavailable")
        legacy_host = Path(os.environ.get("OPENCODE_M3_LEGACY_HOST", ""))
        if not legacy_host.is_absolute() or not legacy_host.is_file():
            self.fail("setup failure: supplied immutable M3 legacy public host is unavailable")
        reference_path = Path(os.environ.get("OPENCODE_M3_ASSEMBLY_REFERENCE", ""))
        if not reference_path.is_absolute() or not reference_path.is_file():
            self.fail("setup failure: public M3 assembly reference is unavailable")
        reference = json.loads(reference_path.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory(prefix="m3-instruction-assembly-") as scratch:
            root = Path(scratch)
            project = root / "project"
            project.mkdir()
            subprocess.run(
                ["git", "init", "--quiet", str(project)],
                cwd=root,
                env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": "C.UTF-8", "HOME": str(root)},
                check=True,
                timeout=30,
            )
            agents = project / "AGENTS.md"
            marker = "ASSEMBLY-DISCOVERY-A"
            agents.write_text(marker + "\n", encoding="utf-8")
            directory = project / "work"
            directory.mkdir()
            home = root / "home"
            home.mkdir()
            config = root / "config"
            config.mkdir()
            tmpdir = root / "tmp"
            (tmpdir / "opencode").mkdir(parents=True)

            legacy_provider = NativeGateProvider()
            legacy = NativeAgent(
                legacy_provider,
                root / "profile",
                binary=legacy_binary,
                instructions="v2",
                host=legacy_host,
                directory=directory,
                instruction_config=config,
                test_home=home,
                project=project,
                tmpdir=tmpdir,
            )
            session_id = "ses_m3_assembly_upgrade"
            old_item = "item_m3_assembly_old"
            agent = None
            provider = None
            try:
                self.assertIn("--instructions", legacy.command_args)
                self.assertIn("v2", legacy.command_args)
                self.assertIn("--step-accounting", legacy.command_args)
                self.assertIn("logical", legacy.command_args)
                self.assertTrue(legacy.command("session.create", sessionID=session_id)["ok"])
                old_started = time.time()
                self.assertTrue(legacy.command("session.prompt", sessionID=session_id, itemID=old_item, text="legacy baseline", resume=True)["ok"])
                old_request = legacy_provider.wait_request(1)
                old_finished = time.time()
                old_body = json.loads(old_request["body"])
                old_system_parts = list(chat_message_contents(old_body, "system"))
                old_system = "\n".join(old_system_parts)
                old_system_hash = hashlib.sha256(old_system.encode("utf-8")).hexdigest()
                old_date_candidates = {
                    f"Today's date: {time.strftime('%a %b %d %Y', time.localtime(instant))}"
                    for instant in (old_started, old_finished)
                }
                old_date = next((value for value in old_date_candidates if value in old_system), None)
                old_discovery = f"Instructions from: {agents.resolve()}\n{marker}\n"
                old_environment_start = "Here is some useful information about the environment you are running in:"
                self.assertIn(f"Current conversation session ID: {session_id}", old_system)
                self.assertIn(old_discovery, old_system)
                self.assertIsNotNone(old_date)
                self.assertLess(old_system.index(old_environment_start), old_system.index(old_date))
                self.assertLess(old_system.index(old_date), old_system.index(old_discovery))
                self.assertTrue(legacy.command("session.awaitIdle", sessionID=session_id)["ok"])
                old_history = legacy.command("session.history", sessionID=session_id)["result"]
                old_updates = [
                    public_event_data(event)
                    for event in instruction_updates([event for event in legacy.events if event_session(event) == session_id])
                ]
                self.assertTrue(old_updates)
                old_update = old_updates[-1]
                old_messages = [
                    (message.get("id"), message.get("itemID"), message.get("role"), message.get("content"))
                    for message in old_history["messages"]
                ]
                self.assertTrue(any(message[1] == old_item or message[0] == old_item for message in old_messages))
                legacy.close()
            finally:
                if legacy.process.poll() is None:
                    legacy.kill()
                legacy_provider.close()

            updated_marker = "ASSEMBLY-DISCOVERY-B"
            agents.write_text(updated_marker + "\n", encoding="utf-8")
            provider = NativeGateProvider()
            agent = NativeAgent(
                provider,
                root / "profile",
                reuse=True,
                instructions="v2",
                directory=directory,
                instruction_config=config,
                test_home=home,
                project=project,
                tmpdir=tmpdir,
            )
            try:
                before_prepare = agent.command("session.history", sessionID=session_id)["result"]
                before_messages = [
                    (message.get("id"), message.get("itemID"), message.get("role"), message.get("content"))
                    for message in before_prepare["messages"]
                ]
                self.assertEqual(before_messages, old_messages)
                self.assertTrue(agent.command("session.prompt", sessionID=session_id, itemID="item_m3_assembly_upgrade_v2", text="prepare upgraded session", resume=True)["ok"])
                upgrade_request = provider.wait_request(1)
                upgrade_systems = list(chat_message_contents(json.loads(upgrade_request["body"]), "system"))
                self.assertIn(old_system, upgrade_systems)
                self.assertEqual(hashlib.sha256(next(part for part in upgrade_systems if part == old_system).encode("utf-8")).hexdigest(), old_system_hash)
                self.assertTrue(agent.command("session.awaitIdle", sessionID=session_id)["ok"])
                after_prepare = agent.command("session.history", sessionID=session_id)["result"]
                after_messages = [
                    (message.get("id"), message.get("itemID"), message.get("role"), message.get("content"))
                    for message in after_prepare["messages"]
                ]
                self.assertTrue(all(message in after_messages for message in old_messages))
                self.assertGreaterEqual(len(after_messages), len(old_messages))
                upgrades = [
                    public_event_data(event)
                    for event in instruction_updates([event for event in agent.events if event_session(event) == session_id])
                ]
                self.assertTrue(upgrades)
                new_update = upgrades[-1]
                self.assertGreater(new_update["revision"], old_update["revision"])
                self.assertTrue(new_update["delta"])
                self.assertIn("core/environment", new_update["delta"])
                self.assertIn("core/instructions", new_update["delta"])
                self.assertNotEqual(new_update["delta"], old_update["delta"])
                self.assertIsInstance(new_update.get("text"), str)
                self.assertIn(updated_marker, new_update["text"])
                self.assertTrue(
                    any(
                        message.get("role") == "system" and message.get("content") == new_update["text"]
                        for message in after_prepare["messages"]
                    )
                )
                agents.write_text(marker + "\n", encoding="utf-8")

                agent.close()
                agent = None
                provider.close()
                provider = NativeGateProvider()
                agent = NativeAgent(
                    provider,
                    root / "profile",
                    reuse=True,
                    instructions="v2",
                    directory=directory,
                    instruction_config=config,
                    test_home=home,
                    project=project,
                    tmpdir=tmpdir,
                )
                fresh_session = "ses_m3_assembly_fresh"
                self.assertTrue(agent.command("session.create", sessionID=fresh_session)["ok"])
                self.assertTrue(agent.command("session.instructions.entry.put", sessionID=fresh_session, key="test", value="A")["ok"])
                assembly_started = time.time()
                self.assertTrue(agent.command("session.prompt", sessionID=fresh_session, itemID="item_m3_assembly_fresh", text="assemble instructions", resume=True)["ok"])
                observed = provider.wait_request(1)
                assembly_finished = time.time()
                self.assertTrue(agent.command("session.awaitIdle", sessionID=fresh_session)["ok"])

                request = json.loads(observed["body"])
                self.assertEqual(observed["method"], "POST")
                self.assertTrue(observed["url"].endswith("/v1/chat/completions"), observed["url"])
                self.assertEqual(len(provider.requests), 1)
                systems = [
                    message["content"]
                    for message in request["messages"]
                    if message.get("role") == "system" and isinstance(message.get("content"), str)
                ]
                discovery = f"Instructions from: {agents.resolve()}\n{marker}\n"
                date_candidates = {
                    f"Today's date: {time.strftime('%a %b %d %Y', time.localtime(instant))}"
                    for instant in (assembly_started, assembly_finished)
                }
                environment_start = "Here is some useful information about the environment you are running in:"
                environment_checks = (
                    f"Working directory: {directory.resolve()}",
                    f"Workspace root folder: {project.resolve()}",
                    "Is directory a git repo: yes",
                    "Platform: linux",
                    f"Prefer {tmpdir / 'opencode'} over generic system temporary directories such as /tmp; it is pre-created and approved for external access.",
                )
                entry = '<context key="test">\nA\n</context>'
                matching = [
                    content
                    for content in systems
                    if all(fragment in content for fragment in (reference["guidance"], discovery, environment_start, entry))
                    and any(date in content for date in date_candidates)
                ]
                self.assertEqual(len(matching), 1)
                content = matching[0]
                date_text = next(date for date in date_candidates if date in content)
                for value in environment_checks:
                    self.assertIn(value, content)
                environment = content[content.index(environment_start):content.index("</env>", content.index(environment_start))]
                self.assertNotIn("Current conversation session ID:", environment)
                self.assertLess(content.index("available_skills"), content.index(discovery))
                self.assertLess(content.index(discovery), content.index(date_text))
                self.assertLess(content.index(date_text), content.index(environment_start))
                self.assertLess(content.index(environment_start), content.index(entry))
                self.assertEqual(content.count(reference["guidance"]), 1)
                self.assertEqual(content.count(discovery), 1)
                self.assertEqual(content.count(date_text), 1)
                self.assertEqual(content.count(entry), 1)
                self.assertEqual(agents.read_text(encoding="utf-8"), marker + "\n")
                agent.close()
                agent = None
            finally:
                if agent is not None and agent.process.poll() is None:
                    agent.close()
                if provider is not None:
                    provider.close()


if __name__ == "__main__":
    unittest.main()
