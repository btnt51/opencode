# Full M0 closure ledger — 2026-11-09

**Итог M0 для Linux ARM64.** Приняты все 174 истории эпика 1. Сборка OpenCode 2.3.2 и границы приёмки приведены в [итоговом акте](rust-m0-linux-arm64-closure.md). Промежуточные отметки ниже отражают состояние на момент их записи.

**Текущий checkpoint:** [M0.32.r01 source-config scope принят](rust-m0r2-config-profile-reconciliation-status.md):
43 namespace profiles /76 provider paths /27 loading boundaries связаны с точными cases/clauses.
Только Config/default/precedence baseline; runtime/auth/catalog остаются открытыми, M0.32 partial.
M0 30/65; родители43/58/92; CLI matrix968/1/969. Далее — r02 credential discovery; предыдущие checkpoints — история.


**Текущий checkpoint:** приняты [source-профили XAI, ZAI и ZAICodingPlan](rust-m0r2-xai-zai-config-status.md):
три независимых XZ01–06; точные API/options/media selectors/defaults и условные Core stages.
Приняты43профиля из43 source inventory; это не приёмка всего r01/M0.32. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — сверка достаточности всего r01 и его оставшихся границ; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [source-профили TogetherAI, TypeSafeAI и VercelAIGateway](rust-m0r2-together-typesafe-vercel-config-status.md):
три независимых TV01–06; Chat и два отдельных evaluation-контракта, HTTP/auth timing и границы Core.
Приняты40профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [source-профили Replicate, Runway и Stability](rust-m0r2-replicate-runway-stability-config-status.md):
три независимых RS01–06; media Config, точные request types, descriptor routes и границы Core.
Приняты37профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [source-профили OpenCodeZen и OpenRouter](rust-m0r2-zen-openrouter-config-status.md):
два независимых ZR01–06; Zen evaluation-only, OpenRouter Chat/evaluation и отдельные Core configuration stages.
Приняты34профиля из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [source-профили compatible Chat и Responses](rust-m0r2-compatible-config-status.md):
два независимых OC01–06; required base/selected identity, raw versus configured metadata и API-key-only auth.
Приняты32профиля из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [source-профили Moonshot и OpenAI](rust-m0r2-moonshot-openai-config-status.md):
два независимых MO01–06; Moonshot API domains и OpenAI staged defaults/query/media/Core configuration.
Приняты30профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [source-профили MiniMax и Mistral](rust-m0r2-minimax-mistral-config-status.md):
два независимых MM01–06; MiniMax Messages/Chat/Responses domains и Mistral own7 options/protocol.
Приняты28профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [source-профили Groq и Meta](rust-m0r2-groq-meta-config-status.md):
два независимых GM01–06; собственные options/compatibility, Meta API/media/native-tool declarations.
Приняты26профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [source-профили Vertex Chat, Messages и Responses](rust-m0r2-vertex-children-config-status.md):
три независимых VC01–06; eager configure, OAuth-only и собственные protocol/default/Core boundaries.
Приняты24профиля из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [конфигурационные source-профили Google и Google Vertex](rust-m0r2-google-config-status.md):
два независимых результата GG01–06; Google LLM/media defaults и Vertex Express/OAuth/project/location/Core stages.
Приняты21профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [конфигурационные source-профили Fal и Fireworks](rust-m0r2-fal-fireworks-config-status.md):
два независимых результата FF01–06; Fal image/video queue paths и Fireworks compatibility/Settings/Core context.
Приняты19профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [конфигурационные source-профили Deepgram и ElevenLabs](rust-m0r2-deepgram-eleven-config-status.md):
два независимых результата DE01–06; два Deepgram media selectors, Eleven speech и отдельные request-only defaults/auth schemes.
Приняты17профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [конфигурационные source-профили DeepInfra и DeepSeek](rust-m0r2-deep-config-status.md):
два независимых результата DD01–06; DeepInfra /openai normalization, DeepSeek endpoint guard и собственные compatibility patches.
Приняты15профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [конфигурационные source-профили Cloudflare AI Gateway и Workers AI](rust-m0r2-cloudflare-config-status.md):
два независимых результата CF01–06; raw/configured endpoints, Gateway selectors/headers и Workers Core plugin stages.
Приняты13профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [конфигурационные source-профили Cartesia и Cerebras](rust-m0r2-cartesia-cerebras-config-status.md):
два независимых результата CC01–06; speech/LLM границы, Cartesia version/path и Cerebras compatibility/plugin header.
Приняты11профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [конфигурационные source-профили Baseten и BlackForestLabs](rust-m0r2-baseten-bfl-config-status.md):
два независимых результата BBL01–06; LLM/image границы, defaults без GPT5 injection, Config/Settings и endpoint guards.
Приняты9профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [конфигурационные source-профили AssemblyAI и Azure](rust-m0r2-assembly-azure-config-status.md):
два независимых результата AAZ01–06; media/LLM границы, Config/Settings и Azure endpoint/channel predicates.
Приняты7профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [конфигурационные source-профили Anthropic и Compatible](rust-m0r2-anthropic-config-status.md):
два независимых результата ANT01–06; ключи/auth, Config/Settings, endpoint/identity и Core mappings.
Приняты5профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** принят [конфигурационный source-профиль Mantle](rust-m0r2-mantle-config-status.md):
собственные API/defaults/Settings, Mantle auth и Core/legacy selector. С Alibaba и Converse
приняты3профиля из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider source inventory; прежние checkpoints ниже — история.


**Текущий checkpoint:** принят [конфигурационный source-профиль Amazon Bedrock](rust-m0r2-bedrock-config-status.md):
Config/Settings, region/auth, Core plugin и legacy/native projections; Mantle не включён.
Вместе с Alibaba это два профиля; весь r01/M0.32 открыт. M0 — 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** принят [конфигурационный source-контракт Alibaba](rust-m0r2-alibaba-config-coverage-status.md):
семь конечных групп, включая Settings collisions, lazy auth strategy и Core URL templates.
Это один provider-профиль; весь r01/M0.32 открыт. M0 — 30/65; родители — 43/58/92; матрица — 968/1/969.
Далее — конфигурационные профили остальных providers; прежние checkpoints ниже — история.


**Текущий checkpoint:** принята [граница Alibaba Core/settings](rust-m0r2-alibaba-core-settings-status.md):
пять декларативных карточек объединения, package mapping, фильтрации и Settings API.
M0 — 30/65; родители — 43/58/92; матрица — 968/1/969. M0.32 и семейство provider открыты.
Далее — сверка оставшихся конфигурационных классов Alibaba; старые checkpoints ниже — история.


**Текущий checkpoint:** приняты четыре [Alibaba placement/API case](rust-m0r2-alibaba-placement-api-status.md):
missing-location-error, unmapped-region-error, messages-default, responses-default.
Вместе с четырьмя ранее принятыми случаями это восемь конкретных исходов по исходникам (К).
M0 — 30/65; родители — 43 принято /58 частично /92 открыто; матрица — 968/1/969.
M0.32 и семейство provider остаются незавершёнными. Далее — граница Core overlay/settings.
Предыдущие checkpoints ниже сохранены как история.


**Текущий checkpoint:** приняты3 [Alibaba override cases](rust-m0r2-alibaba-config-overrides-status.md):
explicit-base-url,base-url-over-region,workspace-derived-host — отдельныеatomicIDs/Konly.
С ранее принятым default-config это4исхода, не всёM032/r01/providerfamily.
M030/65,parents43/58/92,matrix968/1/969 безизменений. Далее
`M0.32.r01.provider-alibaba.missing-location-error`. Старые checkpoints ниже — история.


**Текущий checkpoint:** принят [Alibaba default-config](rust-m0r2-alibaba-default-config-status.md)
(`M0.32.r01.provider-alibaba.default-config`, ALD-DEFAULT-CHAT, толькоsourceK).
M0.32 частично; M0 **30/65**,193parents **43принято/58частично/92открыто**.
Далее `M0.32.r01.provider-alibaba.explicit-base-url`; r01template/другиеproviders ещё
не приняты. Матрица968/1/969 неизменна. Старые checkpoints/counts ниже — история;
[актуальный акт](rust-m0r2-alibaba-default-config-qualification.json).


**Актуальная проекция после M0.31.r06:** [M0.31 принят](rust-m0r1-provider-media-closeout-status.md),
M0 **30/65**,193родителя **43принято/57частично/93открыты**; далее **M0.32.r01**.
[Единственная актуальная проекция](rust-m0r1-provider-media-closeout-qualification.json).
Матрица968/1/969 неизменна; M0.30 и platforms/M0.36 остаются открытыми. Предыдущие
checkpoints/counts ниже сохранены как история; при исполнении действует эта проекция.


[M0.31.r05 принят](rust-m0r1-provider-media-capabilities-status.md):870canonical IDs/43provider+23media mappings; далее M0.31.r06. M0.31 остаётся partial.

[M0.31.r04 принят](rust-m0r1-provider-loading-boundaries-status.md):270source+4manifest/123sites/27boundary contracts; далее M0.31.r06. M0.31 остаётся partial.

[M0.31.r03 принят](rust-m0r1-ai-subpath-reconciliation-status.md):4manifest entries/196pattern targets/197concrete keys; далее M0.31.r06. M0.31 остаётся partial.

[M0.31.r02 принят](rust-m0r1-media-declaration-reconciliation-status.md):23media declarations/public shapes; далее M0.31.r06. M0.31 остаётся partial.

[M0.31.r01 принят](rust-m0r1-provider-export-reconciliation-status.md):43provider namespace/value-export mappings; далее M0.31.r06. M0.31 остаётся partial.

**Current checkpoint, 2026-11-14:** [M0.29 accepted](rust-m0r1-option-rules-closeout-status.md),
M0 **29/65**, [M0.30.r03 accepted](rust-m0r1-combination-reconciliation-status.md), [M0.30.r02 accepted](rust-m0r1-option-reconciliation-status.md), [M0.30.r01 accepted](rust-m0r1-command-reconciliation-status.md), next M0.31.r06. Matrix968/1/969 unchanged; platforms/M0.36 and full
CLI completeness remain open. Older dated navigation/counts below are retained history;
this current checkpoint and the main task registry govern execution. Full M0 remains open.

**Current checkpoint, 2026-11-11:** retained text TUI MVP and historical repair are accepted. [M0.01 startup reference](rust-m0r1-debug-startup-status.md) is accepted in its fixed scope. Full M0 remains open; M1 alone is accepted at macro level.

## Current navigation — 2026-11-11

Follow [M0.01–M0.65](rust-migration-tasks.md), [M0.02 matrix accepted](rust-m0r1-cli-matrix-status.md), [M0.03.a explicit TUI reference accepted](rust-m0r1-root-tui-a-status.md), [M0.03.b configured runtime accepted](rust-m0r1-root-tui-b-status.md), next **M0.03.c** version policy; parent M0.03 stays open. Startup acceptance records 17/17 independent checks, archived report replay 17/17 with original fixture paths, Bun 35/35 and affected review CLEAR. No full native parity or new runtime capture is implied.

The dated checkpoints below are retained evidence and historical sequencing.
Their old “next”/“immediately next” instructions do not override the new queue.
Registry counts below are the last recorded inventory, not a fresh runtime audit.

Full M0 remains OPEN. The baseline is
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Authoritative implementation
and inventory paths are in rust/target/continuation-worktree. Qualification
artifacts are retained under the main workspace rust/target/qualification.
The requirement groups below preserve the original migration scope.

| ID | Existing evidence | Remaining acceptance evidence |
| --- | --- | --- |
| M0-R1 Inventory | baseline.inventory.json; baseline.behavior.json has954 features; M0J provider/media facade inventory43/23; M0K CLI declarations45nodes/121localparams+global; accepted local state78/117 and channel/migration/nonspawning service165/207 reference corpora | Behavior enumeration_complete=false;4773 unresolved entries. Complete provider wildcard/config/auth/model-selection and behavior profiles; remaining CLI handler/config/environment/default/positive-boundary profiles beyond M0L28, accepted M0-R1 help/rejection corpus (46help/44invalid), local state78/117 and channel/migration/nonspawning service165/207, legacy contracts and platform matrix. Registry still marks all954 baseline features planned; the current M0I evidence overlay links136 distinct features without status promotion. |
| M0-R2 Transports | M0C declaration reconciliation; M0D136 auth boundaries, info and initial SSE | Domain results/errors, custom WebSocket/RPC/forms/PTY/ACP semantics and actual consumer scenarios. Route declarations do not establish behavior. |
| M0-R3 Session | M0E34/34 admission clauses; M0F v1.3 30/30 Instructions clauses (historical v1.2 retains29pass/1unproven); accepted M0G10 execution/retry/restart clauses | Complete execution/retry/restart matrix, compaction/controls/jobs and broader Instructions profiles. Native20pass/14blocked admission comparison is a separate target result. |
| M0-R4 Data | Schema/migration source inventory | Real versioned datasets, imports, unknown/corrupt schemas, WAL backup and rollback preserving newly confirmed writes. |
| M0-R5 Plugins | Accepted M1 bridge and declared public surfaces | Current and legacy plugin corpus, all domains, selected instances, scope/lifecycle behavior and SDK/Workerd baseline evidence. Bridge readiness does not qualify every domain. |
| M0-R6 Security and fork features | Source/test references | Public negative sandbox/network/environment cases, /goal completion and blocked behavior, Telegram and per-destination proxy baseline corpus. |
| M0-R7 Measurements and delivery | Four basic startup/list benchmark lanes in M0E qualification | Session latency/throughput/cancel/recovery/memory baseline; platform/install/update/stop/rollback behavior and numerical performance gates before M2 acceptance. |
| M0-R8 Traceability | Partial closures and explicit status documents | M0I indexes348 scoped accepted claims:314 mapped/34 explicitly unmapped,136 linked/818 unlinked features. Complete remaining mapping, missing corpora, reviews and repeatable checks. |

Sources: rust-migration.md, rust-m0-implementation-brief.md,
rust-m0b-implementation-brief.md, rust-m0c-status.md, rust-m0d-status.md,
rust-m0e-closure.md, rust-m0f-closure.md and rust-m1-closure.md.
The count of unresolved registry entries is not a count of product bugs.

## Historical sequencing checkpoints

M0G is accepted for its declared reference profile (rust-m0g-closure.md): normal completion,
pre-output503 retry and active SIGKILL/reopen recovery, using real public SDK/HTTP
and owned deterministic provider fixtures. Derive the exact public profile from
the pinned baseline and existing observations; do not invent recovery semantics.
Prior reference artifacts ni-reference-retry-r7 and ni-reference-boundaries-r3
can seed scenario design but do not replace full independent qualification.
M0F03 durable unavailable-source integration is now accepted for its v1.3
Linux/euid1000 profile:30/30 clauses,9/9 independent tests and review CLEAR.
See rust-m0f-runner-closure.md; the historical v1.2 result remains unchanged.
No new native M3 feature is part of these baseline deliverables.

M0I now indexes the exact accepted baseline claims in rust/baseline.evidence.json:
314 mapped/34 unmapped claims and136 linked/818 unlinked features. The six
constant/template paths and16 formerly unmatched route tuples are resolved;
4773 registry entries remain unresolved. M0J adds the provider/media facade
declaration inventory; its behavioral and wildcard boundaries stay open.
M0L now qualifies its selected28 source CLI help/parser cases (see phase2 act).
Immediate work remains M0-R1 CLI. Its accepted reference corpus accounts for all45
canonical commands/solealias/121localparams and passes46help/44invalid combined
reference cases after final review CLEAR. Inline --days=-1 now tests the negative
nonnegative-schema boundary, separately from the old lexer case. Valid handlers,
config/environment/defaults, positive boundaries and permitted cardinalities
remain unqualified. Legacy/platform inventory, custom
transports/consumers and all broader Session/data/plugin/security/measurement
requirements remain in the original worklist. No new M3 implementation begins.
The unresolved registry entries and unenumerated public surfaces remain open;
accepted small corpora do not automatically qualify whole domains.

## Evidence boundaries

The v1.3 qualification supplies the loaded-source binding absent from the earlier
ni05-baseline-r2 observation. Its real permission-denial profile proves this
runner scenario, not every unsupported-host/platform or instruction producer.

This ledger is a closure worklist, not acceptance of any missing requirement.
Full M0, M2 and M3 remain open; M0–M8 are unchanged.

## Historical M0H evidence overlay

The accepted M0H overlay indexed exactly348 baseline_ts claims:136 M0C
OpenAPI declarations,136 M0D authentication boundaries, authenticated info and
initial SSE,34 M0E admission clauses,30 current M0F v1.3 clauses and10 M0G
execution clauses. There were282 mapped claims and66 explicitly unmapped claims,
linking120 distinct existing feature IDs;834 features remained unlinked.

M0H route links compared method, path and operation_id, normalizing only
`:parameter` versus `{parameter}`. The16 unmatched route tuples in each C/D
set remained unmapped rather than guessed from names; M0I resolves these tuples.
M0E admission and M0F01 HTTP CRUD links are related_surface references; they do not promote whole
features. Other Instructions library/SDK and M0G SDK execution claims remain
unmapped because the registry does not enumerate their exact boundaries.
SDK observations do not qualify Promise/Effect/TUI plugin execution.

Retained M0E/F/G reports are cited repository-relatively under
rust/target/qualification with exact clause locators. M0D uses its accepted
repository status observation summary because no raw report was found in the
available retained corpus; that availability gap remains explicit. Historical
M0F v1.2 remains29pass/1required-unproven, separate from current v1.3 30pass.
Native M0E20pass/14blocked remains a separate target comparison.

At M0H acceptance the registry was unchanged:954 features,4779 unresolved entries
(4770 generic placeholders,3 parameterized-return and6 HTTP extraction),
enumeration_complete:false.
This is a traceability index, not new runtime qualification or a substitute for
missing corpus. Remaining work includes inventory and custom transports/consumers,
broader Session/Instructions profiles and all original M0-R4–R7 obligations.
Full M0 remains open.

### M0I immutable HTTP extraction transition

M0I01–06 resolves six same-file constant/template paths from the pinned
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a declarations. The current inventory
has136 endpoints and0 unresolved declarations. Explicit operation_id remains
null for ten persistentPty endpoints; their operation_identity uses the immutable
server.experimental group plus endpoint name, checked against pinned OpenAPI
method/path/operationId tuples and the Effect4.0.0-rc.112 lock. The126 explicit
identities retain precedence, including persistentPty.connect.

All954 feature IDs remain stable, including the six historical line placeholders;
corrected endpoint signatures replace their former extraction gaps. Current
registry unresolved entries are4773 (4770 generic placeholders and3
parameterized-return), with enumeration_complete:false,954 baseline planned and
954 Rust blocked. No qualification is promoted.

The348 claim identities and prior evidence are retained. Exact effective identity
matching, normalizing only :parameter/{parameter}, adds32 C/D mappings and16 linked
features: current314 mapped/34 unmapped,136 linked/818 unlinked. Historical M0H
954/4779 and282/66/120/834 remain accepted historical results. Missing corpora,
custom transports/consumers and all original migration/plugin obligations remain
open; full M0/M2/M3 are not closed.

## M0J provider/media declaration boundary

Required M0J checks complete:8/8 independent tests, strict/lint, existing
byte checks and canonical35/35; final review CLEAR (rust-m0j-status.md).
New standalone baseline.provider-media.json enumerates43 exported provider
namespaces and23 media protocol declarations in22 modules:6inline,8stream,9queued.
It records lifecycle/unsupported fields/default routes,67 immutable Git blobs
and38 dynamic declaration fields. Dynamic is distinct from absent. Both Fal
adapters retain shared queued helper lineage; Stability upscale remains distinct.

All seven existing artifacts/generators are byte-preserved;954feature IDs and
4773 registry unresolved records remain unchanged. Stable new provider/media
record IDs support later scenario mapping; no registry qualification is promoted.
Shared migration ownership is AI/Core/Plugin -> Rust AI+Bun SDK adapter,M5.
Per-capability scenario/status mapping and runtime qualification remain open.

M0K adds the declared hierarchy/flags/defaults; M0L real help/argument-validation
is the immediate next M0-R1 deliverable; handler/runtime errors remain required. Provider wildcard subpaths/config/auth/model selection, LLM codecs/
continuation, media body/decoder/error/model-specific and runtime stream/poll/
resume/cancel behavior, plus all original M0 obligations remain required.
Full M0/M2/M3 remains open; declaration enumeration is not runtime qualification.

## M0K CLI declaration boundary

Required checks complete:9/9 independent tests,strict/lint,existingchecks and
canonical35/35; finalreview CLEAR. Source profile
is nine immutable baseline blobs (rust-m0k-public-contract.md). New standalone
baseline.cli.json enumerates45nodes,121local parameters (93flags/28arguments),
oneglobalPrintLogs and44orderedchild edges (7nonleaf/38leaves). It preserves
expansion/positional/alias/choice order,47explicitdefaults,57optional modifiers,
7cardinality modifiers,5hidden params,16flagaliases,5schemas and one transform.
Root naming and pair URL transformation remain explicitly dynamic. Help prose
200/100 is not promoted to parser defaults. Global source is commands.ts:7.

Existingnine artifacts/generators and954/4773 registry remain byte-preserved.
Shared migration owner CLI -> Rust CLI,M6; per-capability scenario/status mapping
remains open. Declarations do not qualify framework flags, option inheritance/
negation, handler/config/env defaults, rendering, runtime errors or exit statuses.

M0L is IMMEDIATELY NEXT: unchanged pinned entrypoint root/subcommand help and
invalid choices/required arguments/integer-schema boundaries/pair URLs, recording
actual stdout/stderr/status/build provenance. Verify isolatedOPENCODE_TEST_HOME/
XDG/CWD with HOME preserved, dotenv disabled, credentials/telemetry/askpass absent,
network denied and subprocesses bounded BEFORE probes. No valid handler-reaching
commands, reconstructed parser or empty-handler substitute qualify this gate.
Full M0/M2/M3, plugins, legacy/platform and all original obligations remain open.


## M0L: принят стенд и захват, фаза 2 обязательна

Фаза 1 принята в профиле v1.6 после независимого ревью CLEAR: неизменённый
исходный CLI со штатными конфигами и Solid preload, отдельная копия закреплённых
исходников, приватное состояние каждого сценария и изолированная сеть.
Проверены 7 908 записей исходников, 114 записей зависимостей и 12 контролей.
Записаны все 28 сценариев: семь help с кодом 0, остальные 21 с кодом 1;
это наблюдения, ещё не приёмка семантики CLI. Все результаты `unproven`.

Полный независимый набор — 8/8, без пропусков; strict/lint/AST и canonical
Bun check успешны. Все 148 собственных путей удалены, 95 поколений процессов
остановлены. Все 11 ранее принятых артефактов/генераторов сохранены.
[Подробности и ограничения](rust-m0l-status.md).

Следующий обязательный пункт — фаза 2 M0L: независимое сопоставление stdout,
stderr и кодов завершения с публичными контрактами выбранных 28 сценариев.
Стенд и сам факт захвата не закрывают M0L или полный M0. Обработчики команд,
остальные CLI-контракты и все исходные обязательства M0 сохраняются. Новые
возможности M3 до закрытия M0 не добавляются.


## M0L: завершена квалификация выбранных 28 CLI-сценариев

Фаза 2 принята по M0L09–13/v1.3 после независимого ревью CLEAR. Все 28 случаев
проверены относительно ожиданий из закреплённых деклараций и CLI framework:
справка, canonical usage/позиционные маркеры, флаги/алиасы/варианты и связанные
диагностики ошибок. Полный набор — 11/11, без пропусков; canonical check успешен.
Повторная проверка встроенного исходного наблюдения также дала 11/11 без CLI.
[Квалификация с привязками и исходным наблюдением](rust-m0l-phase2-qualification.json),
[профиль и ограничения](rust-m0l-status.md).

Сырые unproven-флаги неизменны; отдельные reference_qualified относятся только
к выбранным 28 случаям. Rust counterpart=false. Отдельное --days -1 проверяет
лексер, а не отрицательную границу days. Остальные CLI-команды/обработчики,
положительные границы/config/env/legacy/platform и все M0-R2–R8 остаются открыты.
Полный M0/M2/M3 не принят; M0-R1 и трассировка требуют дальнейшей работы.


## M0-R1 CLI scoped reference checkpoint accepted

The unchanged pinned CLI produced39 additional help documents and23 invalid
invocations. Combined with M0L, reference coverage is46help/44invalid,45canonical
commands+update alias,121local parameters. Independent final tests13/13 pass;
canonical Bun check35/35 succeeds. All12 isolation controls pass; no timeout,
signal or output limit. All318 owned paths and197 observed process generations
were cleaned. The original28 fresh regression and original8/11 suites also pass.

The v1.4 source-confirmed diagnostic clarification retains the pre-capture oracle
and failed adjudication; raw capture remains unchanged and unproven. Accepted
[qualification](rust-m0r1-cli-qualification.json), [status](rust-m0r1-cli-status.md).
Final review CLEAR accepts only this scoped reference checkpoint.
No registry features are promoted;954features/4773unresolved remain unchanged.
Handlers/config/env/defaults/positive boundaries/platform/Rust parity and full
M0-R1/M0 remain open. Continue CLI profiles before another domain or newM3 work.


## M0-R1 CLI state scoped reference checkpoint accepted

Fixed local-channel service configuration/path profile:78scenarios/117children,
all5configkeys and10selectors. Independent13/13 passes; originalfresh28/62
regressions and current8/11/13 suites pass. Canonical Bun35/35 cached succeeds.
All12controls pass;398ownedpaths/362PIDgenerations cleaned. Rawcapture and
pre-captureoracle are retained with source-confirmed expectation corrections.
[Status](rust-m0r1-state-status.md), [qualification](rust-m0r1-state-qualification.json).
Durable replay13/13 passes; final review CLEAR covers R1S01–07.
No registry promotion or fullCLI/Rust/M0 claim.
Service lifecycle, remaining handlers/config/env/defaults/global actions/platforms
and original M0-R2–R8 remain open. Continue within M0-R1 CLI.


## M0-R1 CLI service scoped reference checkpoint accepted

Channel-aware configuration/registration migration and nonspawning status/stop:
fixed165scenarios/207children across8 officialbuildprofiles, contractv1.1.
Implementation/pre-capture independent5/5 and review CLEAR are complete.
The fixed165scenario/207child capture and independent6/6 are complete.
All64 owned fixture PID lineages externally corroborate;833paths/696generations
are gone. Durable replay6/6 and10rawroundtrips pass; final evidence review CLEAR
accepts R1V01–08 on2026-11-10. No fullCLI/Rust/M0 or registry promotion. [Status](rust-m0r1-service-status.md),
[remaining CLI worklist](rust-m0r1-cli-remaining.md). Keep within M0-R1; broader
lifecycle and all remaining original obligations stay open.

## M0-R1 CLI Auth scoped reference accepted

Fixed88cases/93CLI/86server/397HTTP offline Linux source/local v1.5 profile
accepted after17/17 independent checks, physical/provenance audit and final
review CLEAR. The negative artifact matrix preserves later independent same-case
failures after missing members and invalid encoded/nested JSON evidence.
All465union generations/4538paths are absent; all267mandatory and9auxiliary
mappings externally match. Sampling is not exhaustive. Failed history retains
its frozen expectations. See [Auth status](rust-m0r1-auth-status.md) and qualification/replay.
No native Rust auth/full CLI/full M0 or registry promotion; continue remaining
M0-R1 CLI profiles before new native M2/M3 functionality.

Текущая зависимость: M0.30.r04 ждёт M0.36; r05 ждёт r04. Следующий исполняемый
M0.31.r06 сверяет принятые r01–r05 и полноту provider/media inventory; весь M0 остаётся открыт.
