# Amazon Bedrock Mantle: конфигурационный source-профиль принят

M0.32.r01.provider-amazon-bedrock-mantle.config-coverage принят на попытке1/14.
AMR01–06: поля/типы, native Responses/Chat, Core selector, defaults, Config/Settings,
Mantle auth и legacy/native projection. 27 проверок идентичности/полей/якорей — PASS;
семь точных изменений документов — PASS; независимая QA — PASS; source review — CLEAR.
[Контракт и ограничения](rust-m0r2-mantle-config-reference.md).
[Итоговый акт](rust-m0r2-mantle-config-qualification.json).

Все новые результаты К; N не наблюдалось. Native model остаётся Responses даже для
gpt-oss; Core отдельно выбирает Chat по case-sensitive gpt-oss. Общий provider ID
amazon-bedrock не объединяет этот namespace с Converse. Модули, config/effects,
реальные env/credentials/AWS/network/models/tests/recordings не исполнялись.
Приняты3 конфигурационных source-профиля из43, остаются40. Auth lifecycle, catalog/
model selection, wire/runtime и весь r01/M0.32 открыты. M0 30/65; родители43/58/92;
матрица968/1/969. Далее — следующий provider из source inventory.
