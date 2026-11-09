# NI04 DATE-RENDER — implementation brief v1.0

NI04; unchanged NI01–08 v1.4. Render exact initial "Today's date: DATE" and
changed "Today's date is now: DATE", with no appended punctuation. Preserve
datevalue/local-date semantics/canonicalhash and allother rendering.

Production ownership ONLY continuation rust/cli/src/instructions.rs, narrow
initial/changed date rendering. Preserveothers'edits; no unrelatedcleanup/tests.
Pinnedpublic wire date hasno terminalperiod; nativepublic wire appendsone,
a confirmed rendering mismatch. Both renderers mustmatch exactliterals. Root
builds/freezes newcandidate for independentqualification; preserve19andallevidence.
Appropriatefocusedchecks required; sourceinspection alone not runtimeacceptance.
