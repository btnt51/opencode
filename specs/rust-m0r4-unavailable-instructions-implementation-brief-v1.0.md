# Implementation brief v1.0 — 1-152 / M0.46.r04

- **UA01**. Reuse accepted Original M0F runner v1.3 at baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a, full report SHA df7b43ca7586d668fe7fc5f142e8c541cd60758870b5ea8fdaff4fb9ffc8938a. Prerequisite M0.46.r02 accepted. Validate review, all 19 checks, exit receipt, and cleanup. The evidence policy calls for zero new Original executions here.
- **UA02**. M0F03 op2 returns Instructions.InitializationBlocked and keys [corpus/first]. Op3 established unavailable produces empty delta/blobs, op5 retains the exact previous hash. Op6/7 show explicit removal and dropped value.
- **UA03**. Op0 records a real access failure on owned project/AGENTS.md under Linux effective UID 1000, mode 000, EACCES. Op27 restores mode 0644 and preserves the observed byte hash. Op28/29 close and reopen on the same owned state.
- **UA04**. Ops16–26 settle with one original input pending and zero visible User messages. No baseline or delivery event. The failed execution reports the exact unavailable-source error and the phase has zero context, model, HTTP hooks or provider requests.
- **UA05**. Op30 repeats the same input ID. Ops47/48 show empty inbox and exactly one original User message. Op51 records initial core/instructions hash without chronology text, op52 delivers the original input, and op60 succeeds. Op32, op40 and op41 contain the restored text at context hook, primary HTTP hook and provider request. Op35 is the separate title request.
- **UA06**. Save projected observations with operation IDs and SHA-256 bindings into specs/evidence/rust-m0r4-unavailable-instructions/. Bind the canonical check, run independent review, and save the accepted qualification. Application and test paths remain outside this documentary cycle.

The library observes established-value retention. The real permission scenario observes first-initialization failure followed by recovery on one Linux environment.
