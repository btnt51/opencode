# M0.43.r02 production TUI consumer flow v1.0

Story 1-125. Preserve accepted M0.38–39 prerequisite gates. Reuse only accepted H02 Original v104-r1 from M0.03.h. Existing evidence covers one production TUI session, render and action flow without a new Original run.

- **TU01** Bind source revision 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a, M0.03.h accepted qualification, exact public archive SHA and exact v104-r1 members by hashes and lengths. This version is the pinned source `local` execution.
- **TU02** Actual Bun/OpenTUI CLI entry and preload. Attach explicit server and seeded session, submit `ROOTH_SESSION_INPUT`, preserve sole session and `ROOTH_PROMPT` title.
- **TU03** Loopback provider POST /v1/chat/completions, model local, streaming true and exact prompt marker. Partial frame with STREAM_FIRST before release and completion; full STREAM_FIRST STREAM_LAST frame after completion. Zero pre-client requests, one valid after start and after shutdown.
- **TU04** Established public seed/list/detail/messages/inbox/active/info readbacks. One user and one completed model rooth/local assistant with finish stop and exact final text `STREAM_FIRST STREAM_LAST`, empty final inbox/active. Keep observer readbacks distinct from exhaustive consumer wire coverage.
- **TU05** Stable server process and URL, normal Ctrl-X then q and exit0/reap, natural EOF server0, original generation nonrunning. Bound startup, partial, quit and shutdown.
- **TU06** Preserve immutable pre-audit flags and reference later final accepted qualification. Other H02 iterations, H01 and Rust target runs outside this one accepted flow.

Coordinator writes candidate and qualification with exact public pointers and evidence classification. Fresh independent tester reads approved public receipts, no code or runtime writes. Canonical check and independent final reviewer. No production changes or parent/epic acceptance.
