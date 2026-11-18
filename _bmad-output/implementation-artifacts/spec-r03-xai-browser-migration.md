---
status: done
baseline_commit: b6f629d55ecff80d8e91ba5f3bf2da81a835cff0
story_key: 1-006
atomic_task: M0.32.r03.provider-xai.browser-credential-migration
review_loop_iteration: 2
---

# Наблюдение реальной миграции XAI credentials

Given пять синтетических credentials в owned file DB до Location activation, when
реальный XAI plugin активирован, then только два XAI OAuth/browser methodID меняются
на device; остальные поля, три controls, ID/order/key-active сохраняются.
Given полностью закрытый графA, when свежий global-only графB читает ту же DB без
Location activation, then весь postactivation набор и порядок сохраняются.
Given реальные disposals, when launcher завершён, then два интервала<=10s, child<=60s,
overall90s отдоunshare и фактические exit/reap/rootcleanup подтверждены.

Production/helper writes NONE. Tester владеет rust/e2e/tests/xai-browser-migration/;
координатор owns docs/evidence/outer bounded orchestration. FirstfailedgateSTOP,
14attemptbudget/14familyIDs сохраняются. Строгая проверка, отдельные Python/Bun parse gates, readiness9, saved validation9 всех7групп, canonical9 и format9 PASS. Runtime origin5/один Original child; повторного запуска нет.

## Review Triage Log

Review8: XM06 explicit parse receipts missing; attempt8 unsuccessful.
Attempt9: минимальная launcher-only коррекция, фактические parse receipts и readiness refs.
Affected review9 CLEAR,65hashrefs verified. Native5 retained, historical outer5 FAIL preserved.
