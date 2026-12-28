import unittest

import test_a65


class AgentContextA69(unittest.TestCase):
    def test_promise_skill_get_tracks_missing_first_and_replaced_objects(self):
        # A65 compares get with list by reference inside both synchronous callbacks.
        test_a65.AgentContextA65.test_promise_skill_add_copies_and_replaces_in_place(self)
