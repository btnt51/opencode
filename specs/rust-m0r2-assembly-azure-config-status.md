# AssemblyAI и Azure: source-профили приняты

Два независимых результата AAZ01–06 приняты, каждый на попытке1/14:
M0.32.r01.provider-assemblyai.config-coverage и
M0.32.r01.provider-azure.config-coverage.
40 проверок идентичности/полей/якорей и семь точных изменений документов — PASS;
документальная QA — PASS по каждому; semantic source review — CLEAR по каждому.
[Контракты и ограничения](rust-m0r2-assembly-azure-config-reference.md).
[Акт с отдельными вердиктами](rust-m0r2-assembly-azure-config-qualification.json).

AssemblyAI предоставляет queued transcription, без Config generation/Settings/LLM facade.
Azure Responses/Chat различают endpoint/query/Settings; plugin WebSocket default и route
channel capability проверены как разные предикаты, без утверждения соединения.
Все новые результаты К; модулей/config/effects/реальных env/credentials/network/models/
tests не запускали. Entra lifecycle/hooks остаются downstream.
Приняты7 конфигурационных source-профилей из43, остаются36. Весь r01/M0.32,
auth lifecycle/catalog/model selection/wire/media/runtime открыт. M0 30/65;
родители43/58/92; матрица968/1/969. Далее — Baseten и BlackForestLabs source inventory.
