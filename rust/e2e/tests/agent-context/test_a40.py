import unittest

from command_failure import assert_command_failure


class AgentContextA40(unittest.TestCase):
    def test_effect_command_reads_keep_both_owners_open_until_transform_failure(self):
        assert_command_failure(self, "a40", "effect", repeat_before_failure=True)


if __name__ == "__main__":
    unittest.main()
