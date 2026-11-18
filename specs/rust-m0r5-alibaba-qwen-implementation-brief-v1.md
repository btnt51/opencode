# Implementation brief v1 — M0.32.r05 / 1-008

Deliverable: source-derived Alibaba/Qwen catalog metadata reference. Require accepted r04 and the accepted r01 Config/default/precedence source gate specified in supplement v1a.

- MC01: Pin the snapshot and exactly 51 Qwen IDs; retain the other five Alibaba models outside this family.
- MC02: Record provider identity, environment, endpoint and native package declarations. Catalog declarations do not establish availability.
- MC03: Project normalized model identity, name, family, package/settings inheritance, capabilities, compatibility, variants, release timestamp, ordered cost tiers, status/enabled and limits. Preserve omitted fields. Follow the source mapping guide in the private source card; do not execute Original normalization functions.
- MC04: Preserve filtering, inheritance, actual tiers and the two reasoning-content mappings. No selected deprecated models, per-model provider overrides or experimental expansion.
- MC05: Metadata values are K. Reuse CG5 C1–C7 registration/name/environment/reload and AV5 F0–F6 definition/availability only within their accepted scope. Neither proves these 51 normalized model values were observed.
- MC06: Bind finite claims to sources and accepted acts. Zero new Original/runtime. Retain selection/unknown-model (r06), wire/model execution, cloud freshness, platforms and performance owners. Whole M0.32/Epic remain false.

Production, helper and test writes: NONE. Coordinator owns `specs/rust-m0r5-alibaba-qwen-*`, `specs/evidence/rust-m0r5-alibaba-qwen/` and authorized tracker/ledger changes. Reconcile history and reserve before work. Required gates: source hashes, complete 51-row projection, independent field-level source verification, public artifact QA, canonical/format checks and final review. First required failure stops the attempt.
