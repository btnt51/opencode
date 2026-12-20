from pathlib import Path
import unittest

from agent_transform_failure import run_agent_transform_failure
from driver import settings


ROOT, RUST_BIN, BUN, HOST = settings()
BROKEN = Path(__file__).with_name("broken-promise.ts").resolve()
HEALTHY = Path(__file__).with_name("healthy-promise.ts").resolve()


class AgentContextA10(unittest.TestCase):
    def test_failed_agent_transform_closes_only_its_plugin(self):
        run_agent_transform_failure(self, ROOT, RUST_BIN, BUN, HOST, "promise", BROKEN, HEALTHY, "a10")


if __name__ == "__main__":
    unittest.main()
