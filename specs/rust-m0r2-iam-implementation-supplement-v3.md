# Implementation supplement v3 — IAM01–06

Oracle remains 16 cases/13 requests; production writes NONE. Root recheck:
property existence leaves the code value unknown. Before serializing into a
string|undefined field, narrow the property value to string. Only exact
ECONNREFUSED passes closure; missing/nonstring/other codes fail.

The other public v2 boundaries remain explicit: exported Config type, validated
numeric port, independently bounded unconditional root removal. No further
essential public typing ambiguity was identified; strict gate is still required.
Attempt2 failed before target. Reserve3 and bind evidence to corrected inputs.
