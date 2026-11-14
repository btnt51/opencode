# M0.31.r04 public operation v2

Return a short plan first; await READY. Same public brief plus analyst clarification
v1.1. Standard bounded manual read/hash only. No apps, imports, installation, network,
raw-source reading/searching, private helpers, snippets, new code or validators.

Review affected DYN03/DYN06 SDK-DISPATCH trigger, two cache scopes, exact key fields,
hit bypasses, function identity, write order and error/result limits. Confirm revised
publication attempt2 and evidence bindings. Other 26 contracts/source scan are reused
unchanged; recorded 16 machine checks are coordinator evidence, not manual proof.
QA1 remains historical and does not accept the correction. Source K only.

283 raw paths listed in hash-only-inputs2.txt authorize sha256sum only, never reading.
Standard command permitted:

`sha256sum --quiet --check /home/btnt51/ai/opencode/specs/evidence/rust-m0r1-provider-loading-boundaries/hash-only-inputs2.txt`

## Public-read absolute allowlist

- /home/btnt51/ai/opencode/specs/rust-m0r1-provider-loading-boundaries-tester-brief.md
- /home/btnt51/ai/opencode/specs/rust-m0r1-provider-loading-boundaries-reference.md
- /home/btnt51/ai/opencode/specs/evidence/rust-m0r1-provider-loading-boundaries/sites2.json
- /home/btnt51/ai/opencode/specs/evidence/rust-m0r1-provider-loading-boundaries/contracts2.json
- /home/btnt51/ai/opencode/specs/evidence/rust-m0r1-provider-loading-boundaries/mechanical-check2.json
- /home/btnt51/ai/opencode/specs/evidence/rust-m0r1-provider-loading-boundaries/hash-only-inputs2.txt
- /home/btnt51/ai/opencode/specs/evidence/rust-m0r1-provider-loading-boundaries/public-operation2.md

## Analyst clarification v1.1 — DYN03/DYN06, attempt2

Two value caches belong to each AISDK locationLayer instance: SDK and language model.
A language hit returns before marker/options/hooks. On language miss, marker/options
and SDK key are computed; an SDK hit skips runSDK but continues language construction.
Language key: providerID/canonical/id/modelID/package/settings/headers/body/limit.
SDK key: providerID/canonical/normalized package/settings/headers/body. Function
serialization preserves function identity. Missing SDK produces InitError. Successful
SDK is retained before the language hook/fallback; language is stored only on success.
No in-flight deduplication or runtime execution is established. Scope/requirement IDs
are unchanged. Attempt1 is unsuccessful and retained; correction uses attempt2/14.
