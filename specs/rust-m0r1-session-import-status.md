# M0.10 — session import reference

**Принят конечный reference, final review CLEAR.** Независимый runtime test
**1/1 PASS, 74.544с**, пять CLI import calls. SESSIMPORT01–05, briefs v1.0.3.

| Случай | Подтверждённый результат |
| --- | --- |
| Local raw transfer | exit0, Imported session: ses_sessimport_local + LF, stderr empty |
| Modified duplicate | exit0, stdout empty, Session already exists + LF; полный canonical export unchanged |
| HTTP URL + destination | exit0, Imported session: ses_sessimport_url + LF, stderr empty; destination project/location |
| Syntax `{` | exit1, stdout empty; SchemaError: Expected a valid JSON string |
| Schema `{}` | exit1, stdout empty; SchemaError: Missing key, path info |

Три собственные сессии: пустой template и две импортированные истории. Каждая
история содержит два user messages и одно синтетическое вложение, с различными
ID сообщений между local и URL. Сообщения сравниваются целиком с типизированным
fixture; info сохраняется целиком кроме destination project/location и updated.
Local destination равен cwd, URL destination — явно указанному собственному
каталогу, project ID сверяется через публичный location endpoint.

Повторный вход меняет title/text; полный экспорт сравнивается сразу до и после
повтора. После каждого из пяти вызовов проверяется inventory; оба некорректных
файла не создают сессий и не меняют уже импортированные экспорты. Template export
и config bytes сохранены, active empty, service identity stable. URL fixture
получила ровно один GET /transfer.json и завершилась с закрытым listener.

Переиспользован frozen TestMcpList API; production/shared helpers не менялись.
Initial capture — отдельный gate, не приёмка unittest. Одна статическая correction
round завершена до runtime; final runtime прошёл с первого запуска. Внешний OS
witness подтвердил один live generation по PID/start identity/owned CWD, затем
original nonrunning и rootabsent. Nonrunning наблюдался до возврата stop; это не
утверждение OS daemon exit code. Source baseline tracked clean.

Bun check **35/35, 3.33с, cached**; AST/global names/diff и audit SHA256 PASS.
Framework stderr tails приватны и hash-bound; публичный oracle содержит только
логические строки. Synthetic HTTP readbacks опубликованы отдельно с привязкой
к raw body hashes; encoded authentication header исключён. Модели/tools, реальные
учётные записи и пользовательские файлы не использовались.

[Qualification](rust-m0r1-session-import-qualification.json),
[manifest](evidence/rust-m0r1-session-import/manifest.json),
[public archive](evidence/rust-m0r1-session-import/public-observations.tar.gz),
[matrix reconciliation](evidence/rust-m0r1-session-import/matrix-reconciliation.json).

Все969ID и original operations/input_variants сохранены. Матрица796 accepted/173
missing; четыре parameter residuals standalone/server/file/directory остаются
missing/partial M0.29. Help/parser evidence переиспользован без повторного запуска.
Whole commands0; HTTPS, relative paths, read/fetch failures, другие history/file
types, платформы и полная Rust parity остаются открытыми.

Следующий пункт **M0.11 — reference session delete**.
