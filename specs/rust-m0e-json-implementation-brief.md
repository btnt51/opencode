# M0E benchmark framing — implementation brief v1.12

Stable M0E01–07; paired v1.10/v1.11, public contract v1.2 and fixture v1.7 remain
authoritative. M0E02/06 preserves existing pretty-printed benchmark JSON: exactly
one complete document, terminating newline and requested file identical to stdout.
Internal formatting newlines are valid. Corpus framing does not change benchmark
formatting.

Full suite r3: nine tests/1357.852s, eight passed; only benchmark's one-physical-
newline assertion failed. Retained actual artifact has four passing genuine lanes.
No production defect identified.

Ownership: only benchmark stdout assertion in test_m0e_corpus.py. No production
writes. Preserve other assertions, artifact identity, explicit baseline/tree,
source/import guards and four genuine lanes. No flags/schema/dependency/format
change. Save both briefs, focused benchmark, full nine and actual evidence review;
retain M0B/canonical gates.
