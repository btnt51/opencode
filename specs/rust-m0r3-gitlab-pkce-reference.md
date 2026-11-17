# Core GitLab PKCE: ограниченный эталон

Задача `M0.32.r03.provider-gitlab.pkce`, стори 1-006; baseline
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. Фактическая Core identity gitlab/pkce.
В принятом inventory43native namespaces отдельного GitLab Config API нет; это
ограниченное утверждение о замороженном inventory.

[Одиннадцать K](evidence/rust-m0r3-gitlab-pkce/facts-v1.json) фиксируют выбор instance
и client ID, PKCE/state, callback и повторы, URL-form grant/refresh, token schema,
expiry/metadata, issuing-client совместимость, single-flight/retention и диагностику.
Точные поля и строки — в [публичном контракте](rust-m0r3-gitlab-pkce-public-contract-v1.md).
Callback фиксирован: http://127.0.0.1:8080/callback. Для self-managed host без
собственного client ID действует объявленное ограничение bundled application.

У refresh приоритет metadata.clientID, затем trimmed environment override, затем
legacy application ID. Успешный ответ заменяет токены/expiry и задаёт instance/client
metadata. Заявлены совместный exchange по instance+old refresh token, удержание
успеха до60000мс после settlement и удаление неуспеха. Это K, без наблюдения
конкурентности, реального времени удержания или производительности кэша.

Переиспользован literal EXTERNAL AUTH_GITLAB: принятие8, исполнение7, начало,
unmatched404, отмена, TCP ECONNREFUSED того же endpoint, scope240мс, exit0/reap и
удаление каталога. Endpoint127.0.0.1/family4/8080 относится к одной Linux arm64/
Bun1.4.2 среде. Отдельная проекция сохраняет точные record/result/parent хеши.

Пять Auth-v1.5 N сохраняют общий смысл O01/O05 auto/code persistence, O02 failure,
O04 cancel, I07 command-method standalone persistence. Два Console N — OC01 origin4
и OC05 origin5 при принятии7 — подтверждают собственные shared Core replacement и
failure-retention, без literal GitLab rotation. Оба набора ссылок сохранены отдельно.

Классификация source_composed; literal GitLab completion/refresh/concurrency/cache
не наблюдались. Неразрешённого детерминированного вопроса или противоречия,
требующего нового Original, не найдено. Настраиваемый собственный instance делает
прогон возможным, но не требует повторять уже установленные общие механизмы.
Новых Original/runtime-тестов нет. Model/project/GraphQL discovery, transport/dependency
и broader cache/embedding сохраняют владельцев. Все14ID и13остальных обязательств
сохранены; стори/M0.32/эпик не принимаются этим листом. Проверки и решение —
в [отдельном акте](rust-m0r3-gitlab-pkce-qualification.json).
