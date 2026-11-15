# Vertex Chat, Messages и Responses: source-профили приняты

Независимые VC01–06 для трёх задач google-vertex-chat/messages/responses,
каждая на попытке1/14. 46 проверок identity/member/anchor и семь файловых
insertion proofs — PASS. Независимая public documentary QA — PASS по каждому;
семантическое ревью закреплённых исходников — CLEAR по каждому.
[Эталон и границы](rust-m0r2-vertex-children-config-reference.md).
[Акт с отдельными вердиктами](rust-m0r2-vertex-children-config-qualification.json).

Зафиксированы eager configure, default global, OAuth-only и порядок ошибок,
различия Config/Settings и собственные options/protocol/defaults. Сохранены
Messages REP/body/version/header и Responses raw OpenResponses. Core plugin
default/host и slash/flat credential/loading/rewrite границы отделены от direct API.
ADC lifetime описан по исходникам; фактические env, credentials, ADC, SDK,
network, model, config, приложения и тесты не запускались. Это K, не runtime PASS.

Приняты24 из43 source-конфигурационных профилей; остаются19. Полные r01/M0.32,
auth/catalog/wire/runtime открыты. M0 30/65, родители43/58/92, матрица968/1/969.
Далее — следующий provider из source inventory.
