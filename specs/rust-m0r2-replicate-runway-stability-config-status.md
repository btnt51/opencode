# Replicate / Runway / Stability: source config status

Три независимых RS01–06 профиля, приёмка2/14 каждого с неизменённым source evidence1, приняты только после
публичного QA PASS и независимого source/documentary ревью CLEAR.
[Эталоны](rust-m0r2-replicate-runway-stability-config-reference.md),
[акт](rust-m0r2-replicate-runway-stability-config-qualification.json).

Зафиксированы пять Config fields, отдельные request option types, селекторы,
media route identities, deferred paths, base/auth/HTTP/header precedence и timing.
Core generic loading отделён от invocation media factories. Это К по закреплённым
исходникам; Н не наблюдалось. Нового запуска Original не требуется для доказанных
конфигурационных утверждений. Media wire/validation/lifecycle, actual credentials,
loading/discovery/catalog и весь r01/M0.32 остаются открытыми.

Принято37source profiles из43; осталось6. M0 30/65, родители43/58/92,
CLI matrix968/1/969 не меняются. Production/tests не изменялись и не запускались.
Следующий provider — TogetherAI по принятому inventory.

Попытка1 не принята из-за неверной служебной привязки при интеграции до изменения
плана. Исходные QA/source review1 остаются фактическими; приёмка2 отдельно проверяет
lineage, пути и preimages. История попыток сохранена, новые runtime факты не заявлены.
