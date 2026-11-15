# Public tester brief v1.3 — discovery applicability

Task `M0.32.r02.discovery-applicability`, D01–06. Документарная QA, runtime запрещён.
Сначала план; читать только точный публичный allowlist после публикации.

**D01.** Различать43namespace/module profiles и38literal providerIDs; shared groups
Bedrock2, Vertex4, compatible2. Отдельно76providerpaths,27loadingcontracts,
catalog223/filtered221,31Coreplugins. Из38ID24в bundledcatalog/14вне его.
Catalog absence не unavailable. Arbitrary Config IDs не конечный namespace inventory.

**D02.** Каждый43namespace имеет отдельную строку identity, accepted config authority,
discoverygroups, publicpaths, credential-source applicability, evidence limits.
Shared ID не разрешает удалить строки. Все76paths/27boundaries имеют mapping либо
обоснованный disposition/owner. Namespace count и catalog count не равны по смыслу.

**D03.** Различать:
- methods env/key/oauth/command и stored value kinds key/oauth;
- registered connections и Config/catalog registration;
- explicit/native auth и Core active connection;
- ADC и express key; IAM chain и Bedrock bearer;
- credential absence, auth error и availability.

Expected public special env sets:
- Vertex key declaration `[GOOGLE_VERTEX_API_KEY]`;
- Bedrock key declaration `[AWS_BEARER_TOKEN_BEDROCK]`;
- Workers `[CLOUDFLARE_API_KEY,CLOUDFLARE_WORKERS_AI_TOKEN,CLOUDFLARE_API_TOKEN]`;
- Azure: catalog names с `_API_KEY` suffix, затем `AZURE_COGNITIVE_SERVICES_API_KEY`.

Это declarations, не обнаруженные connections. Остальные provider-specific sets
должны быть явно опубликованы в строках/общих public cards, без «как у другого provider».

**D04.** Accepted Alibaba N доказывает только synthetic registered Integration:
absent→empty/undefined; present→env connection/key; removed→resolve undefined;
empty declaration→empty; declared B,A→active B. Это не observation43providers,
Config bootstrap, SQL sorting, ADC/IAM или requests. Generic CLI N сохраняет свою
область. Source expectations не фактический test run.

**D05.** Каждый gap имеет ID, точное непроверенное утверждение, K/related N,
причину недостаточности, owner и следующий минимальный шаг. Передача owner не
доказательство выполнения. Не требовать43 identical runs.

**D06.** Полный documentary map допустимо принять с явно незакрытым whole r02.
Недопустима r02/parent promotion по counts. Никаких runtime/import/credential/env
reads, validator-программ, source introspection. Большие authorities/production/
helpers — только existence/hash, contents не открывать. Source semantics проверяет
отдельный reviewer; public QA проверяет заявленную полноту, различия, evidence limits.

Проверить каждую собственную публичную строку, все publiclinks и own изменённую
atomic строку bounded read/hash командами, один вывод за вызов. Первый реальный
failure → STOP/report. Сохранённые результаты не изменять. Набор файлов allowlist
будет предоставлен координатором; чужие briefs/diffs/source-map не читать.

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
