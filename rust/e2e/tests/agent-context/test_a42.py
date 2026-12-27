import unittest

from command_failure import assert_command_failure


class AgentContextA42(unittest.TestCase):
    def test_promise_reload_succeeds_before_during_and_after_transform_failure(self):
        assert_command_failure(self, "a38", "promise", reload_before_failure=True)


if __name__ == "__main__":
    unittest.main()
