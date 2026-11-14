# Baseten и BlackForestLabs: source-профили приняты

Два независимых результата BBL01–06, каждый на попытке2/14:
M0.32.r01.provider-baseten.config-coverage и
M0.32.r01.provider-black-forest-labs.config-coverage.
31 проверка идентичности/полей/якорей и семь точных изменений документов — PASS;
документальная QA — PASS по каждому; semantic source review — CLEAR по каждому.
[Эталон и границы](rust-m0r2-baseten-bfl-config-reference.md).
[Акт с отдельными вердиктами](rust-m0r2-baseten-bfl-config-qualification.json).

Baseten не добавляет автоматические GPT5 defaults; endpoint/auth фиксируются после
extras, Settings rest остаётся options. BFL — queued image facade с отдельными request
options и отложенным token.pollingURL. Все новые результаты К, без наблюдения runtime;
application/module/config/effect/env/credential/network/model/test вызовов нет.
Приняты9 конфигурационных source-профилей из43, остаются34. Весь r01/M0.32,
auth lifecycle/catalog/model selection/wire/media/runtime открыт. M0 30/65;
родители43/58/92; матрица968/1/969. Далее — следующий provider source inventory.
