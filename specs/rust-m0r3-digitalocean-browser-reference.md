# Core DigitalOcean browser OAuth: ограниченный эталон

Задача `M0.32.r03.provider-digitalocean.browser`, стори 1-006; baseline
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. Core integration digitalocean,
метод browser. В замороженных 43 native-профилях отдельного DigitalOcean Config API
нет; это ограниченное утверждение об inventory, а не общий запрет внешних маршрутов.

[Публичные факты](evidence/rust-m0r3-digitalocean-browser/facts-v1.json) содержат семь
K: URL и параметры implicit-token авторизации, callback-страницу и token POST,
схему строковых полей и приоритет ошибки, HTTP400/200 и сообщения, base10 parseInt
с запасным сроком 2592000 секунд, OAuth-данные и отсутствие refresh hook.

Переиспользована точная запись EXTERNAL: принятие в попытке 8, исполнение в 7,
AUTH_DIGITALOCEAN. Начало авторизации, unmatched404, отмена, TCP ECONNREFUSED того же
endpoint, закрытие области 256 мс, exit0/reap и удаление каталога действительно
наблюдались. Endpoint был ::1, family6, port1456 в одной Linux arm64/Bun1.4.2 среде;
это не требование IPv6 или доказательство других платформ. Хеши исходной записи,
result и parent сохранены в отдельной публичной проекции.

Пять N из Auth-v1.5 сохраняют общий синтетический смысл: O01/O05 — auto/code OAuth
и сохранение; O02 — отказ callback; O04 — отмена; I07 — command-method сохранение
между standalone-вызовами. Ни один не объявляется фактическим завершением
DigitalOcean OAuth или перезапуском с DigitalOcean-учётной записью.

Классификация — source_composed, literalDigitalOceanCompletionObserved:false.
Регистрация не содержит refresh hook: managed renewal — source_not_applicable.
Core возвращает сохранённое OAuth-значение без обновления; из expiry не выводятся
валидность токена или автоматическое удаление. Router/catalog синхронизация имеет
собственный guard и отдельного владельца.

Для ограниченного соответствия достаточно K, общих N и literal begin/cancel N;
неразрешённого детерминированного вопроса или противоречия, требующего нового
Original, не найдено. Новых исполнений и runtime-тестов нет. Реальные браузер/облако,
token POST completion, provider-specific persistence и router inventory остаются
ненаблюдавшимися. Сохраняются все 14 ID семейства и остальные 13 обязательств;
вся стори, M0.32 и эпик этим листом не принимаются. Проверки и приёмка —
в [отдельном акте](rust-m0r3-digitalocean-browser-qualification.json).
