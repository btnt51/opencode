---
title: 'Эпик 1, история 1-002: первое получение Vertex ADC credentials'
type: chore
created: '2026-11-17'
status: done
baseline_commit: d2c74a9c6ac158927841f6f201525bb3cc3213b0
route: dispatch
review_loop_iteration: 0
context:
  - '{project-root}/specs/rust-m0r2-vertex-adc-tester-brief-v1.md'
  - '{project-root}/specs/rust-m0r2-vertex-adc-public-operation-v1.md'
  - '{project-root}/specs/rust-m0r2-native-auth-resolution-public-isolation-v1.5a.md'
  - '{project-root}/specs/rust-m0r2-vertex-adc-public-clarification-v1a.md'
  - '{project-root}/specs/rust-m0r2-vertex-adc-public-clarification-v1b.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Пользователь поручил выполнить все 174 истории эпика 1. После принятой
1-001 следующим открытым результатом является ADC.RESOLUTION: первое получение
Vertex ADC credentials или установленная ошибка. Source contracts и прежние Core
наблюдения не доказывают этот native acquisition.

**Approach:** Проверить 16 конечных случаев через настоящие публичные facade и
google-auth-library с собственными credentials files и loopback HTTP endpoint.
Затем принять только доказанный результат и продолжить следующую доступную
историю эпика без остановки после этой истории.

## Boundaries & Constraints

**Always:** ADC01–06 и неизменный finite oracle из public operation v1. Fresh Bun
child на случай, новая factory/selector, только первое auth.apply. Plain header
projections с синтетическими значениями; outcome сохраняется до assertion.
Private namespaces/loopback-only proof, реальные deadlines и измеренный cleanup.
Общий исходный бюджет14, попытка1 зарезервирована; первый failed gate STOP.
Paired briefs, fresh public tester, ownership, independent review и commit.

**Never:** Production edits, пользовательские credentials/HOME/APPDATA, внешние
адреса, LLM requests, SDK/transport mocks, cache introspection/reset, ослабление
oracle, принятие lifecycle или всего r02/M0.32 от одного результата.

## I/O & Edge-Case Matrix

| Сценарий | Вход | Результат | Ошибка |
| --- | --- | --- | --- |
| File ADC | 4facades,external_account/subject file | TOKEN,по1STS request | Missing file: MISSING,0requests |
| Bad file/exchange | root empty/rejected STS,malformed JSON,unsupported type | точный MISSING | Counts1/1/0/0 |
| Metadata | root owned host,token/empty/404 | METADATA/MISSING/MISSING | по1request,без внешнего fallback |
| Custom | root custom headers,несуществующий ADC | seed+custom,0requests | ADC не запрашивается |

</frozen-after-approval>

## Code Map

- `specs/rust-m0r2-vertex-adc-public-operation-v1.md` — 16 точных IDs, API, files,
  endpoint requests/responses и projections; единственный публичный oracle.
- `specs/rust-m0r2-native-auth-resolution-public-isolation-v1.5a.md` — namespace
  IDs и фактическая loopback-only network проверка.
- `rust/e2e/tests/vertex-adc-resolution/` — новый tester-owned standalone стенд.
- `specs/rust-task-attempts.json` — общий счётчик; coordinator owns эту запись.
- `specs/rust-m0r2-native-auth-resolution-qualification.json` — accepted DIRECT9,
  explicit Vertex token/Express/child-none reuse, без default ADC.
- `_bmad-output/implementation-artifacts/epic-1-execution.json` — весь эпик и
  следующий результат; не изменяет исходный planning snapshot.

## Tasks & Acceptance

**Execution:**
- [x] `rust/e2e/tests/vertex-adc-resolution/runner.ts` — 16 public cases и real
  receiver, только public imports/types; сохранить outputs перед assertions.
- [x] `rust/e2e/tests/vertex-adc-resolution/launcher.py` — strict readiness,
  namespace gate, fresh children, deadlines/cleanup и immutable evidence.
- [x] `rust/e2e/tests/vertex-adc-resolution/package.json` и `tsconfig.json` —
  strict standalone typecheck активного runner, import-only links без install.
- [x] `specs/evidence/rust-m0r2-vertex-adc-resolution/` — coordinator сохраняет
  source/reuse decision, фактические результаты и independent review.
- [x] `specs/rust-m0r2-vertex-adc-qualification.json` — принять результат только
  после всех обязательных gates; обновить leaf/ledger/epic progress и commit.

**Acceptance Criteria:**
- Given16fresh inputs приложения, when native auth применяется впервые, then все
  exact projections/requests/counts совпадают: 16PASS и9loopbackrequests.
- Given каждый child, when его operation завершена, then scope close≤10s,
  receiver stop/TCP refusal подтверждены до child exit, процессы собраны и roots
  удалены; total target≤180s,parent≤210s.
- Given runtime иcleanup PASS, when strict typecheck/parse/canonicalcheck иreview
  CLEAR, then принимается ADC.RESOLUTION и продолжается весь эпик по зависимостям.

## Implementation Notes

Analyst завершил source/reuse card;14привязок хэшей иpinnedbaseline подтверждены
в source-gate1.json. Это source K иreuse старых наблюдений, не ADC runtime PASS.
Public v1a уточняет ROOT_CUSTOM literalconfigure/input; v1b — plain record copy
полных headers через Object.fromEntries/Object.entries. Oracle16/9 не изменён.

Runtime6:16/16exactprojections,9captures,16TCPcleanupPASS,23.816s,maxscope1.454ms.
Readiness6PASS;strictPASS3reusedссовпадающимиrunner/package/tsconfighashes.
Canonicalcheck6PASS:lint,35typechecktaskssuccessful/cached. PublictesterвердиктPASS.
Приёмкаостаётсяpendingдоindependentreview;весьэпикпродолжаетсяпослеleaf.

## Spec Change Log

Attempt1: strict typecheck FAILED из-за own import links/types; native0. Inputs и
диагностика сохранены в failed-attempt1/failure1.json. Paired supplementv2 уточняет
completion existing ADC05/06 иimport setup. Следующая команда использует attempt2,
frozen attempt1 остаётся исходным checkpoint;16/9oracle KEEP.

Attempt2: strict typecheck FAILED,target0: own Effect entry всё ещё directory,
TCPport не narrowed. После двух failures analyst rootrecheckv3 подтвердил наличие
targetpackage, уточнил exactownlink repair, capturedport иdecodedmetadataquery.
Attempt3 проверяет исправленные inputs; failed1/2 immutable,16/9oracle KEEP.

Attempt3 strict typecheck PASS,readiness missingPythonimport,target0. Attempt4
readinessparse exit1,диагностика не сохранена,target0. Same runnertypechecked3;
не заявляется новый syntaxdefect. Analyst rootrecheckv4 задаёт Bun.Transpiler
own-onlyparse сimmutable diagnostic evidence. Reserve5,oracle16/9 KEEP.

Attempt5readinessPASS,strictPASS3reusedexactinputs; isolatednetworkgateFAILдоchildren,
native0. Actualoffendingrouteне сохранён. Analystv5 исправляетподтверждённыйпуть
ложногоотказа: no-familyrouteoutputнеобязательноIPv4. Явныеfamilyflags/actualfamily
иrawproofдоassertions; reserve6,никакихизменений16/9oracle.

## Review Triage Log

### 2026-11-17 — Review6
- Findings:1, medium1,high0,low0,false0,maybe-false0.
- ADC-R6-1,ADC05,patch: root removal должен выполняться ипри earlier cleanupfailure.
  Reviewer подтвердил16/9runtime и19hash/reusebindings; failurepath rootcleanup
  требует исправления владельцемtests. Native runtime6 сохраняется как фактическое
  наблюдение normaloperation, но leafпока не принят. Никакихизмененийoracle.

## Design Notes

Source-derived ADC.RULES и accepted DIRECT9 повторно не исполняются. Новый default
acquisition проверяется на границе SDK, а не подменяется Core Config observation.
Отдельные процессы исключают кэш SDK без вмешательства во внутреннее состояние.
Преднамеренно заданный metadata host не доказывает platform autodetection.

## Verification

- Из own test directory: `PATH=/home/btnt51/.bun/bin:$PATH bun run typecheck` PASS.
- Из rust/e2e: `python3 tests/vertex-adc-resolution/launcher.py --check --attempt1`
  PASS; затем coordinator запускает `--run --attempt1` в проверенной изоляции.
- Из root: `PATH=/home/btnt51/.bun/bin:$PATH bun run check` PASS.
- Independent public verdict и reviewer CLEAR; qualification, commit, clean tree.


## Завершение истории

Принята только история1-002 на попытке7/14. Native16/9 наблюдались в runtime6;
строгая проверка3 переиспользована по exact input hashes, regression/readiness/
canonical7 PASS, affected review7 CLEAR. ADC-R6-1 исправлен, новых замечаний0,
отложенных0, отклонённых0. Удаление root при prior cleanup failure подтверждено
реальной файловой регрессией. Forced signal/timeout paths проверены статически.

Эпик1не завершён:2/174 приняты, следующая1-003. Commit и проверка clean tree
выполняются как финальная часть этого результата, затем работа продолжается.


### Affected review7

ADC-R6-1 resolved; verdict CLEAR, новых findings0. Reviewer проверил общий
finalizer, actual finally и real-tempdir regression. Runtime6 и strict3 hashes
сохранены; никаких новых SDK/Original запусков в попытке7 не выполнялось.
