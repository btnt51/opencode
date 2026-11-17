# Core GitHub Copilot device OAuth: ограниченный эталон

Задача `M0.32.r03.provider-github-copilot.device`, стори 1-006; baseline
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. Core identity github-copilot/device.
В принятых 43 native-профилях отдельного соответствующего namespace нет; это
ограничение inventory, без общего вывода о поддержке произвольных маршрутов.

[Факты](evidence/rust-m0r3-github-copilot-device/facts-v1.json) фиксируют девять K:
формы и нормализацию домена, запрос device code, авто-режим, немедленный первый
poll и интервалы pending/slow_down, ошибки HTTP/токена, entitlement lookup и отказы,
форму credential и отсутствие первичного refresh hook. Точные поля, строки ошибок
и примеры находятся в [публичном контракте](rust-m0r3-github-copilot-device-public-contract-v1.md).
Нормализация apiEndpoint удаляет все конечные слеши до проверки непустоты.

Первичная запись: OAuth method device, access=refresh=GitHub access token, expires0.
Название поля refresh не устанавливает наличие refresh-token grant. Отсутствие
Integration hook — source_not_applicable только для первичного обновления. Оно не
устанавливает серверную валидность токена и не закрывает downstream lifecycle.
Модельная синхронизация, транспорт и поведение зависимостей сохраняют владельцев
в catalog/model-selection и protocol/transport задачах; здесь не квалифицируются.

Переиспользованы пять общих N Auth-v1.5: O01/O05 — auto/code OAuth persistence,
O02 — failed callback, O04 — отмена, I07 — command-method persistence между
standalone-вызовами. Три N из принятого Console7 сохраняют actual origins:
OC01/OC03 из 4, OC05 из 5. Это собственные Console device/credential/refresh
наблюдения и общие механизмы Core, без выполнения GitHub авторизации и без
переноса Console refresh на первичный Copilot method. Хеши выбранных записей и
их исходных актов сохранены в отдельной проекции.

Классификация source_composed, literalGitHubCompletionObserved:false,
downstreamLifecycle:separately_owned_not_qualified. K и принятых общих N достаточно
для ограниченного соответствия; вопроса, требующего нового Original, не найдено.
Новых исполнений или runtime-тестов нет, реальный GitHub account не использовался.
Ненаблюдавшимися остаются literal GitHub completion/entitlement/persistence и
отдельное модельное/транспортное/зависимое поведение. Сохраняются 14 ID семейства,
остальные 13 обязательств и false whole-r03/M0.32/Epic. Проверки и приёмка —
в [отдельном акте](rust-m0r3-github-copilot-device-qualification.json).
