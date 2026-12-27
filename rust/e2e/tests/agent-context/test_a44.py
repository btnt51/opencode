import unittest

from command_failure import assert_command_failure


class AgentContextA44(unittest.TestCase):
    def test_effect_reload_keeps_owners_active_until_failure_and_finalizes_each_once(self):
        assert_command_failure(self, "a40", "effect", reload_before_failure=True)


if __name__ == "__main__":
    unittest.main()
