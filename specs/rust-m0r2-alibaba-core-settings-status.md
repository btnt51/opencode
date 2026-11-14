# Alibaba Core/settings: ограниченная граница принята

M0.32.r01.provider-alibaba.core-overlay-settings принят на попытке 1/14.
Пять декларативных карточек ACS01–04: overlay, ordered documents, package mapping,
Core key filtering и direct AI Settings adaptation. Проверки идентичности/якорей
исходников — 21 PASS; семь точных изменений документов — PASS; независимая QA — PASS,
ревью — CLEAR. [Карточки и ограничения](rust-m0r2-alibaba-core-settings-reference.md).
[Итоговый акт](rust-m0r2-alibaba-core-settings-qualification.json).

Все результаты — К по закреплённым исходникам, N не наблюдалось. Запусков Original,
конфигурации или модели нет. Это не автоматический Alibaba fold и не полный runtime
путь Core. Discovery order, credentials/templates и model/variant selection остаются
открытыми. Далее — сверка конфигурационных классов Alibaba и оставшегося покрытия r01.
M0.32 не закрыт; M0 — 30/65, родители — 43/58/92, матрица — 968/1/969.
