---
title: 'Эпик 1, история 1-003: первое получение Bedrock/Mantle credentials'
type: chore
created: '2026-11-17'
status: done
baseline_commit: d18a5b5f301dde9b1ebe08f5d9d6189ed27b61f2
route: dispatch
review_loop_iteration: 0
context:
  - '{project-root}/specs/rust-m0r2-iam-tester-brief-v1.md'
  - '{project-root}/specs/rust-m0r2-iam-public-operation-v1.md'
  - '{project-root}/specs/rust-m0r2-vertex-adc-tester-supplement-v6.md'
  - '{project-root}/specs/rust-m0r2-iam-public-clarification-v1a.md'
  - '{project-root}/specs/rust-m0r2-iam-public-clarification-v1b.md'
  - '{project-root}/specs/rust-m0r2-iam-public-clarification-v1c.md'
  - '{project-root}/specs/rust-m0r2-iam-tester-supplement-v2.md'
  - '{project-root}/specs/rust-m0r2-iam-tester-supplement-v3.md'
  - '{project-root}/specs/rust-m0r2-iam-tester-supplement-v4.md'
  - '{project-root}/specs/rust-m0r2-iam-tester-supplement-v5.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Полный эпик 1 содержит 174 истории. После принятых DIRECT и ADC
следующий открытый результат IAM.RESOLUTION — первое native static/default
credential acquisition. Прежние декларации и Core CG/AV не наблюдали его.

**Approach:** Выполнить 16 конечных случаев через genuine Bedrock/Mantle auth,
synthetic credentials/config files и собственный ECS endpoint. Принять только
доказанный результат и продолжить остальные истории эпика по зависимостям.

## Boundaries & Constraints

**Always:** IAM01–06 и fixed16cases/13requests public oracle. Fresh Bun child на
случай, process bindings до factory, собственные AWS config locations. Outcome
и plain captures сохраняются до assertion. Private namespace/network proof,
deadlines и cleanup; первая failed gate завершает попытку. Test ownership,
paired briefs, independent review и shared14budget; attempt1 зарезервирована.

**Never:** Пользовательские AWS/SSO profiles/files/processes, web identity/IMDS,
настоящие cloud/model calls, SDK/Auth/HTTP mocks, cache reset/introspection,
production edits, ослабление oracle, полная signature/remote-validity/lifecycle
квалификация или принятие всего r02/M0.32 от одной истории.

## I/O & Edge-Case Matrix

| Сценарий | Вход | Наблюдение | Requests/errors |
| --- | --- | --- | --- |
| Static/session | genuine BD/MR/MC,synthetic options | selected key/session,configured scope | 0HTTP |
| Default env/profile | BD/MR,owned env/INI | selected env/named-profile key | 0HTTP |
| ECS | BD/MR/MC,owned endpoint | IAM_CONTAINER/session/scope | по1GET |
| Empty chain | BD/MR,empty own files,IMDS off | точный Authentication prefix | 0GET |
| Invalid ECS | BD/MR,owned invalid200 | Authentication prefix | по5SDKcalls,не taskretry |

</frozen-after-approval>

## Code Map

- `specs/rust-m0r2-iam-public-operation-v1.md` — exact imports,selectors,
  bindings,16IDs и13captures,публичные projections/operation details.
- `rust/e2e/tests/iam-resolution/` — новый tester-owned standalone стенд.
- `specs/rust-m0r2-native-auth-resolution-qualification.json` — DIRECT9 bearer
  BR01–04/BM01–04 reuse; static/default IAM там не наблюдались.
- `specs/rust-m0r2-vertex-adc-tester-supplement-v6.md` — только публичный контракт
  finalizer и real-tempdir regression; чужой fixture source не читать.
- `specs/rust-task-attempts.json` — coordinator-owned IAM budget.
- `_bmad-output/implementation-artifacts/epic-1-execution.json` — весь эпик,
  сейчас2/174 accepted,далее1-003; planning snapshot не переписывается.

## Tasks & Acceptance

**Execution:**
- [x] `rust/e2e/tests/iam-resolution/runner.ts` — 16 genuine public cases,
  ECS receiver, signing-envelope/typed-error assertions и plain evidence.
- [x] `rust/e2e/tests/iam-resolution/launcher.py` — fresh children, immutable
  readiness, raw isolation proof, deadlines/reap/finalizer без skipped removal.
- [x] `rust/e2e/tests/iam-resolution/test_cleanup.py` — real-tempdir regression
  actual finalizer с prior failure, без mocks/SDK.
- [x] `rust/e2e/tests/iam-resolution/package.json` и `tsconfig.json` — strict
  active-runner typecheck и правильные import-only package links, без installs.
- [x] `specs/evidence/rust-m0r2-iam-resolution/` — coordinator сохраняет source/
  reuse decision, actual runtime, meaningful checks и independent review.
- [x] `specs/rust-m0r2-iam-qualification.json` — принять leaf после всех gates,
  обновить ledger/progress и commit; затем продолжить весь эпик.

**Acceptance Criteria:**
- Given16fresh inputs приложения, when первое native auth.apply, then совпадают
  selected credentials/scope/errors и13expectedcredentialrequests,без modelcalls.
- Given native result либо error, when cleanup, then actualscope≤10s,receiverstop/
  TCPrefusal до exit,childrenreaped,rootsremoved дажепри priorcleanupfailure;
  native≤180s,parent≤210s,firstfunctional/cleanuperrorsраздельно.
- Given runtime/cleanup/readiness/strictcheck PASS, when canonicalcheck иreview
  CLEAR, then принимается только IAM.RESOLUTION и продолжается эпик.

## Implementation Notes

Source/reuse: 16 bindings и pinned baseline подтверждены в source-gate1.json. Counts13
пока source-derived: fromHttp4+legacy1 на invalid ECS, не task retry. Publicv1a
задаёт child-owned stop/TCP probe/persist/exit и parent PID/exit/reap без IPC handshake.
Public v1b уточняет literal `AI.Error`. Public v1c задаёт persistent start/end
markers и parent supervision hard10s; один AbortController не гарантирует bound
непрерываемых finalizers. Эти уточнения сохраняют IAM01–06 и finite oracle.

## Spec Change Log

- Attempt1: first gate strict typecheck failed on own runner types. Preserved
  five input snapshots and diagnostics; no later gate or native execution.
  Analyst prepares paired correction supplement before attempt2 reservation.
- Attempt2 reserved after paired v2: own type fixes and existing hard cleanup
  deadline via independently bounded owned remover. Oracle remains 16/13.
  Tester requested a fresh context before any attempt2 edits/runs; restarted
  with only public briefs. The existing unstarted reservation is retained.
- Attempt2: strict gate failed on an unknown TCP error-code value assigned to a
  string projection. Preserved inputs; no cleanup/readiness/native gates run.
  Analyst rechecks the public narrowing contract before another correction.
- Attempt3 reserved after paired v3 root recheck: narrow TCP code's value to
  string, preserving exact ECONNREFUSED and all16/13 inputs. No production edits.
- Attempt3: strict/regression/readiness PASS. Isolated launcher refused an
  existing directory created by readiness itself, before any auth child.
  Artifacts preserved; analyst root recheck required before attempt4.
- Attempt4 reserved after paired v4 root recheck. Disjoint immutable readiness
  and runtime namespaces with matching current input manifest; no evidence wipe.
- Attempt4 review: IAM-R4-1 setup failure could bypass root cleanup; IAM-R4-2
  loopback device alone does not constrain destination ranges. Native4 and
  prior passing gates retained. Attempt4 unsuccessful, acceptance remains false.
- Attempt5 reserved after paired v5: protected setup plus actual filesystem
  collision regression, strict route-family validator plus positive/negative
  public records. Preserve runner/auth inputs and native4 observations.

## Review Triage Log

- Review4 requested IAM-R4-1/R4-2. Paired v5 fixes protect setup finalization
  and restrict route-family destinations; actual filesystem and route regressions
  PASS. Affected review5 CLEAR;21 bindings verified. No production edits.
- Runtime4 reuse approved: same substantive credential inputs; owned-file
  relocation is explicit K+related N composition, not a new SDK observation.

## Design Notes

Signature envelope доказывает selection/application credentials, не полный
SigV4 algorithm/remote validity. Invalid ECS native dependency retries/fallback
составляют одну acquisition operation. Source contracts и DIRECT bearer N
переиспользуются; новый Original оправдан только static/default openN.

## Verification

Accepted on attempt5/14. Strict3 exact typed-input reuse, three real Python
regressions5, current readiness5, canonical5 and affected review5 CLEAR.
Native16/13/0model remains runtime4. Qualification records these origins separately.
Epic progress is3/174; continue story1-004 after recording this result in Git.

Historical attempt4 checkpoint before review: strict3 receipt reused with exact runner/package/tsconfig hashes;
cleanup regression4 and current readiness4 PASS. Isolated operation exit0,
16 unique cases/13 credential requests/0 model requests, parent29.381s,
scope close maximum2ms, 16 children reaped and roots removed. Canonical check4
PASS; independent public verdict/review pending. A coordinator inspection used
the old summary filename once, then read the actual immutable runtime receipt;
no target was repeated and no observation artifact changed.

- Из own directory: `PATH=/home/btnt51/.bun/bin:$PATH bun run typecheck`.
- Из own directory: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest test_cleanup.py`.
- Из rust/e2e: launcher `--check --attempt1`; затем coordinator isolated `--run`.
- Из root: `PATH=/home/btnt51/.bun/bin:$PATH bun run check`.
- Все16cases/13captures,independentpublicverdict,reviewCLEAR,qualification/commit.
