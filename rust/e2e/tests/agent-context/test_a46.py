import unittest

from command_failure import assert_command_failure


class AgentContextA46(unittest.TestCase):
    def test_promise_transform_failure_after_successful_reload_disables_only_its_owner(self):
        assert_command_failure(self, "a38", "promise", reload_before_failure=True)
