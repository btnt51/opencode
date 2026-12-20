import os
from pathlib import Path
import unittest

from agent_transform_failure import run_agent_transform_failure


ROOT = Path(__file__).resolve().parents[2]
BROKEN = Path(__file__).with_name("broken-effect.ts").resolve()
HEALTHY = Path(__file__).with_name("healthy-effect.ts").resolve()
RUST_BIN = Path(os.environ.get("OPENCODE_RUST_BIN", ROOT / "target" / "release" / "opencode-rust"))
BUN = Path(os.environ.get("OPENCODE_BUN", "/home/btnt51/.bun/bin/bun"))
HOST = Path(os.environ.get("OPENCODE_BRIDGE_HOST", ROOT / "bridge-host" / "main.ts"))


class AgentContextA08(unittest.TestCase):
    def test_failed_agent_transform_closes_only_its_plugin(self):
        run_agent_transform_failure(self, ROOT, RUST_BIN, BUN, HOST, "effect", BROKEN, HEALTHY, "a08")


if __name__ == "__main__":
    unittest.main()
