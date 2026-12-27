import unittest

from command_failure import assert_command_failure


class AgentContextA38(unittest.TestCase):
    def test_promise_command_list_survives_transform_failure_and_repeated_reads(self):
        assert_command_failure(self, "a38", "promise")


if __name__ == "__main__":
    unittest.main()
