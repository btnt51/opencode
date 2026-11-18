# Source schema fixture corpus

The fixture inventory has 118 typed schema states. The empty initialization state is a construction boundary. The [corpus receipt](evidence/rust-m0r1-source-schema-fixtures/readback27-corpus.json) lists 117 closed anonymized fixtures and the actual application outcome for each.

| Source lineage | Fixtures | Successful readbacks | Expected rejections |
| --- | ---: | ---: | ---: |
| Current | 48 | 48 | 0 |
| Historical | 57 | 41 | 16 |
| Bridge | 10 | 10 | 0 |
| Next | 2 | 2 | 0 |
| Total | 117 | 101 | 16 |

Structural validation executed the final DDL for 117 endpoints across three journal envelopes. The populated masters contain 4,207 synthetic rows and passed SQLite integrity and foreign-key checks. Each readback used a disposable copy. All 117 master hashes matched before and after execution.

The positive Original runs used the pinned CLI and loopback HTTP. They checked typed readiness, completed migration, exact session membership and export ordering, agreement between HTTP and CLI output, missing-session behavior, and owned service shutdown. The historical rejection runs verified causal SQLite duplicate-column diagnostics, process reap and the absence of a healthy service or successful export.

Attempt 27 ran the remaining 111 cases to exit 0. The combined receipt retains six earlier observations, including the original rejection diagnostic that required an update to the comparison rule. The evidence covers the fixture corpus and its selected public readback. It leaves the wider M0.49 migration tasks to their own acceptance.
