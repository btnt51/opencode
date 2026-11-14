# Amazon Bedrock: конфигурационный source-профиль принят

M0.32.r01.provider-amazon-bedrock.config-coverage принят на попытке 2/14;
первая неудачная setup-попытка сохранена. ABR01–06: поля/типы, регион/endpoint,
Config/Settings whitelist, auth/timing, Core plugin и legacy/native conversion.
26 проверок идентичности/member sets/source anchors — PASS; семь точных изменений
документов — PASS; независимая документальная QA — PASS; source review — CLEAR.
[Контракт и ограничения](rust-m0r2-bedrock-config-reference.md).
[Итоговый акт](rust-m0r2-bedrock-config-qualification.json).

К по закреплённым исходникам; N не наблюдалось. Модули, config/effects, реальные
credentials/environment, AWS/сеть/модели и тесты не исполнялись. Eager bearer/region
selection, deferred chain/signing, plugin-stage activation и body replacement описаны
отдельно. Ещё41 профиль, включая Mantle, а также auth lifecycle, catalog/model selection и
wire/runtime этим результатом не принимаются. С Alibaba приняты 2 source-профиля
конфигурации из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
