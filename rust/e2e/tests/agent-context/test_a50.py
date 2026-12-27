import unittest

from command_failure import assert_command_failure


class AgentContextA50(unittest.TestCase):
    def test_promise_command_add_before_transform_failure_leaves_no_partial_commands(self):
        assert_command_failure(self, "a38", "promise", repeat_before_failure=True)
