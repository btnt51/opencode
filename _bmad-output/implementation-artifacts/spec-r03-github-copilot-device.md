---
status: done
baseline_commit: 1a10ff2ab886f9830ad79d181d627b093bb0f366
story_key: 1-006
atomic_task: M0.32.r03.provider-github-copilot.device
review_loop_iteration: 0
---

# Ограниченный контракт Core GitHub Copilot device

Девять K связываются с пятью общими Auth N и тремя Console N с origin4/5,
без выдуманного literal GitHub completion. Первичный refresh hook отсутствует;
модельное/транспортное/зависимое обновление сохраняет отдельных владельцев.

Производственные файлы и runtime-код не меняются. Координатор владеет актами,
свежая публичная QA сверяет только контракт и разрешённые наблюдения, reviewer
проверяет канонические источники. Новые Original и runtime-тесты не нужны;
обязательны source hashes, QA, canonical, whitespace, review и сохранение14IDs.
Принятие этого листа не завершает стори 1-006, M0.32 или эпик.

## Review Triage Log

CLEAR: девять K и 52 хеш-ссылки подтверждены. QA2 завершила недостающую
проекцию ID стандартным Python; успешные проверки QA1 переиспользованы при
совпавших данных. Canonical1 и whitespace2 прошли. Setup-сбой jq в попытке 1
сохранён. Лист принят в 2; стори остаётся in_progress (5/14).
