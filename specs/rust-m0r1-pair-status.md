# M0.18 — конечный reference-профиль pair

**Принят конечный reference-профиль; финальное ревью CLEAR.**
PAIR01–05, briefs v1.0.7; четыре CLI-вызова, один независимый тест:
**1/1 PASS за 192.148 с**. Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
Production и общий helper не изменены; это source reference, не Rust parity.

## Наблюдаемое поведение

- Default pair печатает URL принадлежащего тесту loopback сервера, username,
  настроенный синтетический пароль, pairing Link и компактный QR; stderr содержит
  совет о hostname для удалённого доступа.
- HTTP override нормализует scheme/trailing slashes, сохраняя percent-encoded path
  в объявленном URL. Link использует /connect от origin и отбрасывает path.
- HTTPS override успешно объявляется без доступного TLS. Обе override ветви
  не обращаются к объявленным адресам; HTTP/TCP counters0, managed PID/URLs сохранены.
- При занятом configured порту CLI естественно завершается exit1, stdout пуст;
  логическая диагностика Error: Timed out waiting for the background service to start.
  Внутренний source ensure window120s учтён потолком150s. Harness timeout/сигнал/
  fallback не допускаются. Первый естественный capture занял123.898s; это наблюдение,
  не гарантия производительности. Контрольный404 responder сохраняет работоспособность.

Link fragment независимо декодирован как base64url JSON с ожидаемыми credentials.
QR проверен как presentation:23rows×47chars, разрешённый alphabet/indent/visible blocks.
Независимое декодирование QR или правильность encoded QR target не заявляются.
Полные stdout, QR cells, Link fragment, credentials и framework traces приватны.

## Проверки и доказательства

Сохранены фактические bootstrap config bytes до/после, пустые inventory/active map,
health после каждой успешной команды. Все CLI/preflight/service операции имеют
start/reap/bounds; cleanup проверен независимо от основного результата. Root OS
witness подтвердил managed generation и original nonrunning/rootabsent; daemon exitcode
не заявляется. Canonical bun run check35/35 (35cached,3.473s), AST/globalnames/bindings
проверены. Финальное ревью CLEAR.

Неуспешные попытки сохранены: v100-r1 — ошибка coordinator script до CLI;
v100-r2 — passive listener и90s harness timeout; v102-r1 —404 responder и90s timeout,
плюс неполный cleanup witness.90s меньше исходного ensure window120s. Исправленный
отдельный capture v103-r1 завершился естественно и полностью убран. Ни один capture
не заменяет независимый тест. Unexecuted draft сохранён отдельно; найденные до запуска
ошибки теста не являются дефектами приложения. Независимый v106-r1 завершился
FAILED за192.708s: все четыре CLI exit ожидаемые, cleanup/OSwitness PASS,
но assertion ошибочно сравнивал весь paginated inventory envelope. Уточнениеv1.0.7
сохраняет проверку data==[] и разрешает pagination metadata. Этот прогон сохранён
неуспешным; полный повтор — текущий v107-r2.

[Qualification](rust-m0r1-pair-qualification.json),
[manifest](evidence/rust-m0r1-pair/manifest.json),
[public archive](evidence/rust-m0r1-pair/public-observations.tar.gz),
[matrix reconciliation](evidence/rust-m0r1-pair/matrix-reconciliation.json).
Original streams/JSON/config PRIVATE/hash-bound; отдельные recursive projections
защищают также encoded links/QR и diagnostic aliases.

Матрица804accepted/165missing; все969ID/original operations/variants
сохранены. Семь parser/help fixtures переиспользованы; url residual missing/partialM0.29,
wholecommands0. RUN09/MODELS06M6.12 остаются открыты. Следующий **M0.19 reload**.
