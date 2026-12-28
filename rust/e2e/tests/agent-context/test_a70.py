import unittest

from skill_editor_failure import check_skill_editor_failure


class AgentContextA70(unittest.TestCase):
    def test_promise_skill_get_missing_existing_and_partial_before_failure(self):
        check_skill_editor_failure(self, "a70", "promise", "get-confirmed", baseline_rpc=True)
