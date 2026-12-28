import unittest

from skill_editor_failure import check_skill_editor_failure


class AgentContextA78(unittest.TestCase):
    def test_promise_skill_update_throws_after_confirmed_mutation(self):
        check_skill_editor_failure(self, "a78", "promise", "update-confirmed", baseline_rpc=True)
