# M0E benchmark document — public tester brief v1.12

Stable M0E01–07; public tester v1.10/v1.11, public contract v1.2 and fixture v1.7
remain authoritative. Plan first; CLI/environment/dependencies unchanged.

M0E02/06: benchmark exits0, stderr empty. Stdout is one complete JSON document with
terminating newline; internal pretty-formatting newlines are valid. Reject trailing
non-whitespace/additional documents. Output file equals stdout bytes. Preserve
four genuine lanes, artifact identity, explicit selected baseline/pinned tree and
provenance guards. Separate corpus framing and all other tests remain unchanged.

Own only benchmark stdout assertion in test_m0e_corpus.py. No production
inspection/introspection/edits, installation or external calls. Root runs focused
benchmark unittest then full nine from rust/ using existing commands. Report actual
results and sanitized failures; no production formatting change requested.
