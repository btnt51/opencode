# Evidence identity clarification v2d

PI01–06 remain unchanged. Evidence IDs must be nonempty and unique, including when duplicate records are identical. Lookup construction must not hide conflicting records by overwriting one with another.

Every evidence record must retain the allowed source classification and expected authority/hash binding. A duplicate containing N classification or a bad hash must fail whether it precedes or follows its original K record.

Focused regressions cover conflicting duplicates in both orders, identical duplicates, an empty ID, and the unchanged valid frozen publication/oracle. Invalid data must return structured FAIL with actual input cardinalities. Frozen source artifacts and runtime scope remain unchanged.
