from pathlib import Path
import unittest

from agent_transform_failure import run_agent_transform_failure
from driver import settings


ROOT, RUST_BIN, BUN, HOST = settings()
BROKEN = Path(__file__).with_name("broken-effect.ts").resolve()
HEALTHY = Path(__file__).with_name("healthy-effect.ts").resolve()


class AgentContextA08(unittest.TestCase):
    def test_failed_agent_transform_closes_only_its_plugin(self):
        run_agent_transform_failure(self, ROOT, RUST_BIN, BUN, HOST, "effect", BROKEN, HEALTHY, "a08")


if __name__ == "__main__":
    unittest.main()
