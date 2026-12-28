import unittest

from skill_editor_failure import check_skill_editor_failure


class AgentContextA66(unittest.TestCase):
    def test_promise_skill_transform_fails_after_confirmed_add(self):
        check_skill_editor_failure(self, "a66", "promise", "added", baseline_rpc=True)
