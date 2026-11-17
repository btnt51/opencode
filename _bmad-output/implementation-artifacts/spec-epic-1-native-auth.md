---
title: 'Эпик 1: первое native-разрешение авторизации'
type: chore
created: '2026-11-17'
status: done
baseline_revision: 98dd56b75933561dd2af45b2a704ce956905ea8a
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/specs/rust-m0r2-native-auth-resolution-tester-brief-v1.4.md'
  - '{project-root}/specs/rust-m0r2-native-auth-resolution-public-operation-v1.1.md'
  - '{project-root}/specs/rust-m0r2-native-auth-resolution-public-isolation-v1.5a.md'
  - '{project-root}/specs/rust-m0r2-native-auth-resolution-tester-supplement-v1.7.md'
  - '{project-root}/specs/rust-m0r2-native-auth-resolution-tester-supplement-v1.8.md'
warnings: [multiple-goals]
deferred: []
---

<intent-contract>

## Intent

**Problem:** Эпик1 требует проверяемого эталона миграции. Его первый незавершённый
результат — story1-001, M0.32.r02.direct-auth-resolution: 78 native auth случаев
ещё не наблюдались; подготовительные проверки попыток1/2 не прошли.

**Approach:** Исполнить ограниченный первый результат по публичному контракту,
сохранив счётчик и oracle. Остальные173истории и full M0 closure остаются отдельной
работой по зависимостям; один leaf не завершает эпик.

## Boundaries & Constraints

**Always:** DR01–06 из public tester briefv1.4 и все78случаев приложенияv1.1;
fresh configuration, first-resolution, genuine transport, private namespace,
loopback-only, deadlines, first failure STOP, immutable evidence и cleanup.
Продолжить активную попытку3/14, без обнуления. Перед правками вернуть test plan.

**Never:** Production writes, source inspection, oracle changes, default ADC/IAM,
external requests, user credentials, retry внутри попытки, приёмка всего r02/M0.

## I/O & Edge-Case Matrix

| Сценарий | Вход | Наблюдение | Ошибки |
| --- | --- | --- | --- |
| LLM | 49 inputs из приложения | точные headers и seed preservation | prescribed typed failure считается ожидаемым |
| Opaque auth | 29 media/evaluation inputs | один capture для resolved/no-auth; ноль при missing auth | fixture401 либо prescribed InvalidRequest |
| Setup/cleanup | private namespace, синтетические env/roots | bounded release, listener refusal до exit, reap/root removal | первый failed gate завершает попытку, cleanup отдельно |

</intent-contract>

## Code Map

- `rust/e2e/tests/native-auth-resolution/runner.ts` — tester-owned public API fixture.
- `rust/e2e/tests/native-auth-resolution/launcher.py` — tester-owned bounded launch/parse/cleanup.
- `rust/e2e/tests/native-auth-resolution/results/` — immutable parse/run evidence.
- `specs/rust-m0r2-native-auth-resolution-public-operation-v1.1.md` — read-only API/oracles.

## Tasks & Acceptance

**Execution:**
- `rust/e2e/tests/native-auth-resolution/runner.ts` — привести fixture к публичной операции без изменения78oracles.
- `rust/e2e/tests/native-auth-resolution/launcher.py` — обеспечить readiness, hash-bound parse reuse, isolation gate, deadlines и cleanup.
- `rust/e2e/tests/native-auth-resolution/results/attempt3/` — сохранить фактические checks/results; target запускает coordinator после readiness.

**Acceptance Criteria:**
- Given все78inputs приложения, when выполнена первая native auth операция каждого,
  then точные public headers/errors/capture counts совпадают и каждый outcome сохранён.
- Given target завершён либо отказал, when выполнен cleanup, then scope≤10s,
  receiver refusal подтверждён до child exit, owned процессы reaped, roots удалены.
- Given78PASS и43-namespace applicability, when independent review CLEAR,
  then принимается только leaf; при failed gate попытка заканчивается без повторения.

## Spec Change Log

Попытка3 завершена own parse failure, target0. Analyst operation recheckv1.5:
перед единственным gate требуется исправить собственный стенд. DR01–06/oracle KEEP.
Продолжение — попытка4 того же бюджета; команды Verification заменяют attempt3 на attempt4.

Runtime4:78assertions иcleanupPASS. Проверки4/5 завершены отсутствием Bun в PATH;
check6 — parse errors в immutable historical snapshots. Analystv1.6 добавляет LH01:
узкие lint ignores только архивов. Проверка7 с Bun PATH — PASS (lint;35typecheck tasks cached).
Native runtime4 переиспользуется с совпадающими input hashes; повтор не требуется.

LH01 production/config ownership implementer: `.oxlintrc.json`; оба paired supplementsv1.6 сохранены.

Review7 запросил public API typing correction. Analystv1.7 добавляет standalone strict
typecheck (own package.json/tsconfig.json иimport-only links); attempt8 остановлена
на own type errors. Analystv1.8 уточнил resolvable public imports/Bun/route types.
Attempt9: strict standalone typecheck, parse, new isolated78run иcanonicalcheck PASS.
Attempt3 в исходном intent-contract — входной checkpoint; попытки3–8 завершены,
новый актуальный runtime9 с hashes supersedes runtime4 для текущего runner.

## Review Triage Log

### 2026-11-17 — Review pass7
- verdicts:1finding — high0, medium1, low0, false0, maybe-false0
- `[medium]` `[patch]` DR02/03: standalone fixture type annotations неверно описывают
  публичные модели; canonical workspace typecheck fixture не включает. Исправление
  направлено владельцу tests через публичное уточнение analyst; runtime oracle KEEP.
- Runtime4/evidence/hashes/applicability consistent; forced signal/timeout paths
  проверены статически. Весь эпик не выполнен.

### 2026-11-17 — Affected review9
- verdicts:0newfindings — high0,medium0,low0,false0,maybe-false0.
- R7-1 исправлен владельцем tests: public Auth/model/request types,inferred routes,
  standalone strict typecheck. Reviewer CLEAR, oracle/exact matcher сохранены.

## Verification

Команды из `rust/e2e`:
- `python3 tests/native-auth-resolution/launcher.py --check --attempt3` — Python AST и own-input TS parse PASS.
- `python3 tests/native-auth-resolution/launcher.py --run --attempt3` — только coordinator внутри проверенной private isolation;78PASS и cleanup PASS.

Independent review и applicability reconciliation обязательны до acceptance.

Актуальная Verification: parse/native operation выполнены в attempt4; hash-bound
reuse в verification attempt7. Canonical `PATH=/home/btnt51/.bun/bin:$PATH bun run check` PASS.

Итоговая Verification attempt9: из own test directory `PATH=/home/btnt51/.bun/bin:$PATH bun run typecheck` PASS;
из rust/e2e launcher `--check --attempt9` PASS, затем `--run --attempt9` в проверенной
private isolation PASS78/78,cleanup29/29,2.240s,maxscope3ms. Root canonicalcheck PASS,
35typecheck tasks successful/cached. Applicable source checks86/43namespaces PASS.

## Auto Run Result

Status: done (ограниченная story1-001; эпик1полностью не выполнен).

Исправлен tester-owned native auth стенд, типизированы public API calls, обеспечены
isolation readiness/deadlines/cleanup/immutable evidence; добавлен standalone strict
typecheck. Implementer изменил `.oxlintrc.json` только для historical archive ignores.
Coordinator сохранил paired briefs, failed outcomes3–8, runtime4/9, applicability,
qualification иledger. Контекст эпика включает174истории, остальные173не приняты.

Verification: standalone typecheck,parse,native78/78,cleanup29/29,canonicalcheck PASS;
review7:1medium patch,R7-1исправлен;affectedreview9 CLEAR,0newfindings.
Deferred0,rejected0. Follow-up review recommended:false (однаmediumpatch).
Accepted attempt9/14,5remaining. Native runtime9 supersedes4для текущихinputs;
никакой бюджет не сброшен. Commit выполняется после сохранения этого результата.

Residual limits: redacted serialized headers; forced signal/timeout paths inspected
statically; ADC/IAM/LOCAL/EXTERNAL иparent/phase/остальнойэпик остаются открытыми.
