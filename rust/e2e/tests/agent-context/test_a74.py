import unittest

from skill_editor_failure import check_skill_editor_failure


class AgentContextA74(unittest.TestCase):
    def test_promise_skill_list_and_get_confirm_partial_entry_before_failure(self):
        check_skill_editor_failure(self, "a74", "promise", "list-confirmed", baseline_rpc=True)
