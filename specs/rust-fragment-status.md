# Unidentified fragments — correction status

2026-11-09: retained M3B test reproduced terminal PROVIDER_PROTOCOL after one
attempt, with an invalid empty-identity assistant call in history. Argument-only
fragments are not model output; they must preserve the pre-output retry path.

The candidate skips failure settlement only when the existing output classifier
finds no text or identified call. Identified incomplete echo still settles its
linked failure and keeps the completed-error/EOF-continuation distinction.

Validation: three unchanged public tests passed in29.244s (bare arguments plus
both recognized incomplete-echo cases). Production check, debug build, workspace
format check, all-target Clippy-Dwarnings and36Rust tests passed. Focused review
found no defects. Tested debug SHA256:
9597e43ac3e1f93cd4725373881d7d36e651d3bdbf82f66731445801c595dd25.
The frozen release a24c9766 remained unchanged. Its broader retained runtime
run subsequently finished: 219 tests, seven failures and one error. That run
includes the fragment failure corrected here; other recovery and fixture
failures remain under investigation. This correction does not qualify all of M3D.

Evidence lives in rust/target/qualification/fragment-{affected-r1,debug-build,
clippy,workspace-tests}.log. No retained assertion or protocol shape changed.
