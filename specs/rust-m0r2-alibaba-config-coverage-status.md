# Alibaba: конфигурационный source-профиль принят

M0.32.r01.provider-alibaba.config-coverage принят на попытке 3/14; две предыдущие
неудачные попытки сохранены. Семь групп ACG01–06 охватывают поля, placement, три API,
Config/Settings dispatch, reserved slots, lazy auth и Core precedence/URL templates.
39 проверок идентичности/member sets/якорей — PASS; семь точных изменений документов —
PASS; независимая документальная QA — PASS; source review — CLEAR.
[Полное покрытие](rust-m0r2-alibaba-config-coverage-reference.md).
[Итоговый акт](rust-m0r2-alibaba-config-coverage-qualification.json).

Это полнота конфигурационного source-контракта Alibaba, не всего provider или r01.
Другие 42 профиля, credential lifecycle, catalog/model selection, wire и runtime
остаются открытыми. Все новые результаты К; Original, credentials, environment и
requests не исполнялись. Подстановки URL используют только гипотетические bindings.
Прежние девять листьев сохранены без изменения их исторических ограничений.
M0 — 30/65; родители — 43/58/92; матрица — 968/1/969. Следующий шаг — остальные
конфигурационные provider-профили с переиспользованием общих доказательств.
