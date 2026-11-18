# Public tester brief v1 — M0.32.r05 / 1-008

Docs-only QA; return a plan before checks. Read only the exact public inputs and access manifest supplied by the coordinator. No production, private proofs, raw catalog/archive, imports, fixtures, HTTP/model calls, tests or writes.

- MC01: Candidate provider/family are `alibaba`/`qwen`. Exactly 51 unique IDs match the approved roster. Confirm accepted r04 dependency and the bounded r01 source gate in supplement v1a.
- MC02: Provider declaration is id `alibaba`, name `Alibaba`, environment `["DASHSCOPE_API_KEY"]`, baseURL `https://dashscope-intl.aliyuncs.com/compatible-mode/v1`, nativePackage `@opencode/ai/providers/alibaba/chat`. This does not establish current callability or valid credentials.
- MC03: Join models by ID and compare normalized `metadata` with the independently source-verified expected projection. Cover identity/name/family, package/settings inheritance, capabilities, compatibility, ordered variants, release timestamp, ordered costs/tiers/cache amounts, status/enabled and limits. Distinguish absent fields from explicit values.
- MC04: Preserve family boundaries and all tiers. No selected deprecated entries, experimental expansion or per-model provider overrides. Only `qwen3.8-max` and `qwen3.8-flash` have the approved reasoning-content compatibility mapping; do not generalize it.
- MC05: Model values remain K. CG/AV reuse is bounded registration/environment/reload/definition/availability N; reject claims of literal observation of the 51 values or catalog presence proving callable models.
- MC06: Zero new Original/runtime, finite evidence bindings, retained r06/wire/cloud/platform/performance owners, unchanged counts and whole M0.32/Epic false.

Use short Python standard-library comparisons or manual assessment. Free-text scopes require semantic assessment, never substring rules. Access `decode`/`hashOnly` are arrays; formats is a map. Decode only allowed paths using declared format; hash-only bytes remain undecoded. Join explicit IDs, not unrelated array positions. Empty reference pointer means whole document. First failed required read/check stops QA with exact path/pointer. Return MC01–06 results and limitations.
