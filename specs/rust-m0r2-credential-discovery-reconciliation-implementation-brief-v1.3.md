# Implementation brief v1.3 — discovery applicability

Task `M0.32.r02.discovery-applicability`, D01–06, общий budget14.
Один конечный source/applicability map и предметный residual; Production/tests NONE.
До writers резервируется attempt. Не назначать43 одинаковых runs, не повышать r02
только по количеству строк. Координатор владеет этим prefix в specs, matching
evidence, собственной записью counter и одной atomic leaf-строкой.

- **D01.** Разделить43 namespace/module profiles и38literal provider IDs: shared
  Bedrock×2, Vertex×4, compatible×2. Отдельно76providerpaths,27loadingcontracts,
  catalog223/filtered221 (исключены azure-cognitive-services и google-vertex-anthropic),
  24из38ID в bundledcatalog/14вне его и31actual Core providerplugins. Catalog absence
  не равна unavailable/import failure; Config IDs — открытый домен.
- **D02.** Каждому43namespace дать отдельный join: accepted r01 authority, public
  paths/aliases, literal ID, package-dependent Core mapping, catalog/config applicability,
  discovery classes, credential sources/evidence/limits. Всем76paths/27boundaries —
  disposition/owner. Переиспользовать RC profiles3/paths3/boundaries3 и принятые M0.31
  inventories, не копировать accepted corpus.
- **D03.** Различать группы: registered key/env +saved/absence; Config/catalog declaration,
  env overrides/availability; configured/direct native explicit/fallback/no-auth;
  Vertex express key/accessToken/custom-auth/ADC (root/children отдельно);
  Bedrock bearer/static/provider/default IAM chain (Mantle отдельно);
  plugin-specific OAuth/command/activation/local-no-key/ambient inputs.
  Это coverage groups, не новые универсальные алгоритмы. Methods env/key/oauth/command;
  stored values key/oauth. Публиковать точные provider-specific env sets; declarations
  не connections. NativeAI fallback отдельно от Core active connection.
- **D04.** Alibaba CD N01–05 reuse только registered env absence/presence/disappearance/
  empty replacement/order. Generic accepted CLI store/list/switch N имеет собственную
  применимость. Tests expectations не executed. Не объявлять observed Config bootstrap,
  activation, ADC/IAM discovery по source или generic N.
- **D05.** Каждый residual: точный вопрос, K/related N и его недостаточность, минимальное
  наблюдение/owner. Отдельно actual Config/catalog registration/override→connections/
  availability; ADC supplied/custom/absent/default initial discovery; IAM bearer/static/
  provider/default-chain selection/failure. Сейчас не запускать. Сначала accepted matching N,
  при необходимости отдельный settled isolated operation contract. Login/refresh/logout —
  r03/r04; enumeration — r05; selected-model/errors — r06; signing/wire/media — M0.33/34;
  external loading — его owner. Передача владельцу не закрывает пробел.
- **D06.** Проверять scopes/pointers, не accepted boolean. Допустим verdict complete
  source/applicability map + finite runtime residual, whole r02 unproved. Принять r02
  можно лишь после разрешения обязательных residual. Parent/matrix counts,11guards,
  histories/budgets неизменны. Никаких runtime/import/env/credential/network операций.

Fresh public QA: только sanitized public map/summary/qualification и own atomic row;
никаких private helper names/source locators. Reviewer получает BOTH briefs, полный
source-map и diff. Coordinator checks independent QA и source review до acceptance.

Technical inputs: `specs/evidence/rust-m0r1-provider-export-reconciliation/catalog1.json#/provider_rows`;
RC `profiles3.json`, `paths3.json`, `boundaries3.json`; loading `contracts2.json#/boundaries`.
Pinned source: Core `plugin/models-dev.ts`, `config/plugin/provider.ts`, `provider.ts`,
`plugin/provider.ts` registry и его31entry; schemas integration/credential; AI Vertex
shared/Bedrock auth helpers. Baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.
Accepted N: Alibaba credential-discovery qualification и generic auth-v15/exact switch-V.

Public D04 clarification (analyst, same contract): accepted switch-V also proves
partial owned Config/plugin bootstrap: published key/env/oauth/command methods and
OWNED_AUTH_TOKEN env connection. Config used plugins only, no providers/env. This
does not close provider-config ingestion, catalog bootstrap, empty-list Config
override, activation or credential resolve. It narrows the residual, not the goal.

## Operation clarification v1.1 — attempt2, same D01–06

Attempt1 public profile read had actual truncation; incomplete QA is unsuccessful,
no semantic defect or receipt. Preserve failure1, all public/source identities unchanged.
For profiles read ONE row per model-facing tool result (largest row2857bytes),
max_output_tokens at least6000 for exec_command and outer exec budget at least7000.
One output per call; no aggregation of several profile outputs. Other tables use
at most5rows per result (max619bytes/row), same budgets. Domains/cards/residual
use bounded line spans, never full aggregated files. Empty terminal line ranges
are not substitutes for row coverage. Avoid repeating completed independent facts;
cover every43/76/27/221/31 public row before PASS. No validator as substitute for
reading. Own receipt may use JSON serialization and parser for syntax, no runtime.
Actual source review findings1 may be reused by unchanged identities; pending gates
remain open. Current receipt owner path: rust/e2e/tests/discovery-applicability/
results/attempt2/public-qa.json. Candidate2 preserves reviewed qualification metadata.

## Analyst root recheck v1.2 — attempt3, same D01–06

Failure1: actual truncated output. Failure2: formatted-field prefixes became bad
filesystem paths in ad-hoc extraction. Neither establishes a semantic map defect.
Keep both unsuccessful histories. Eight public-data identities unchanged; reuse
completed manualcoverage2 only by matching hashes, finish raw/logical ID arrays.
Coordinator publishes one flat standard SHA256 manifest of exact allowed public-link
target paths/hashes; source reviewer checks complete target-set correspondence.
Use sha256sum -c; do NOT extract/reconstruct paths with rg/sed. Hash-only targets
remain closed for content; no protected fixture/extra OS access. Immutable candidate3
qualification is hashed instead of mutable canonical qualification.
Tester saves actual exit/output, writes NEW results/attempt3/public-qa.json with
reused coverage2 versus own array/hash checks3, JSON serialization and standard
syntax parse beforehandoff. No new semantic validator, runtime/import/credential
operation or scope expansion. Source findings reused for unchanged identities;
CLEAR only after remaining actual QA/final gates. First failure ends3.

## Analyst root recheck v1.3 — documentary report routing, attempt4

D01–06 unchanged. Failures1–3 preserved; rootissue is reporting operation, not a
semantic dataset defect. Eight public data files, immutable candidate3 and manifest3
retain their identities. Reuse complete manualcoverage2, arrays3 and manifest61PASS3
with exact provenance. No repeated passed checks/programs or runtime.
Tester returns final independent verdict AS MESSAGE, for each D01–06 with coverage,
actual saved manifest exit/output3, reviewed input identities, limits and gaps.
No new receipt script/file writes. Coordinator stores ACTUAL returned verdict as
OWN specs/evidence/rust-m0r2-credential-discovery-reconciliation/public-validation4.json
via standard serialization, binds reviewed identities and checks JSON. Never invent
PASS or edit tester-owned code/results. This is ordinary documentary evidence routing,
not reassignment of test code ownership. Canonical finalization metadata uses4;
candidate3 remains immutable reviewedinput with originalnumber3.
Acceptance still requires full coverage, matching identities, actualhashPASS, independent
finalpublicverdict and reviewerCLEAR/affectedintegrationchecks. New mismatch/failedgate
ends4. No weakened scope, newsemanticvalidator, sourceassertion or budgetreset.
