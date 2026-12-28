import unittest

from skill_editor_failure import check_skill_editor_failure


class AgentContextA82(unittest.TestCase):
    def test_promise_skill_remove_confirmed_before_failure(self):
        check_skill_editor_failure(self, "a82", "promise", "remove-confirmed", baseline_rpc=True)
