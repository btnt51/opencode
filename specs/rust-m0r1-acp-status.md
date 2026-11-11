# M0.16 — конечный reference-профиль ACP

**Принят конечный reference-профиль; финальное ревью CLEAR.**
ACP01–06, briefs v1.0.5; один независимый тест, два процесса
`acp`, четыре запроса к локальному провайдеру: **1/1 PASS за 37.000 с**.
Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. Production и shared helper не менялись;
полный/native/platform ACP-паритет остаётся открытым.

## Подтверждённое поведение

- JSON-RPC handshake сообщает version local/protocol1 и ожидаемые capabilities.
  Session/new выбирает rooth/local и rooth; до prompt локальных запросов нет.
- Успешный prompt возвращает end_turn, usage10/4/14 и полный ответ FIRST/LAST.
- Отмена удерживаемого prompt через session/cancel даёт cancelled и частичный
  ответ FIRST с сохранённым пробелом; запрос после отмены в той же сессии успешен.
- Session/list содержит созданную сессию. Session/load воспроизводит три пары
  user/assistant в порядке истории, с теми же assistant message IDs; новых
  запросов к провайдеру нет. Session/close возвращает пустой объект.
- EOF после обычного закрытия и закрытие клиентских pipe во время удерживаемого
  prompt завершают ACP с exit0/пустым stderr, без fallback.

Модель подтверждается до любого prompt. Изолированный OPENCODE_MODELS_PATH
указывает на собственный models.json с `{}`+LF; global ROOTH config задаёт только
локальный endpoint. Private standalone URL/password не извлекаются: протокольные
доказательства получены через ACP; наблюдение за ОС выполнено отдельно.

## Доказательства и границы

Полный Bun check35/35 прошёл в этом цикле (35cached); AST/globalnames и diff check
пройдены. CLI/stdio frames, operation timing, provider counts и сохранность
конфигурации проверены. OSwitness подтверждает два поколения ACP и два их
собственных private-server child, затем original nonrunning и отсутствие root;
exitcode дочерних демонов отдельно не заявляется. Временные provider/reader workers
завершены; fallback/timeout не считается успешным закрытием.

Первый начальный capture R1 не прошёл setup: без отдельного пустого каталога моделей
выбрана встроенная бесплатная модель; два ошибочно отправленных synthetic prompt
получили quota error, локальный fixture не получил запросов. Этот результат
не принят; второй lifecycle в нём не запускался. Процесс/child/root очищены.
Наблюдавшийся выбор встроенной модели без отдельного catalog fixture остаётся
открытым config/default-профилем M0.29; корректный выбор настроенной модели
в целевом ACP проверяется в M6.10, этим актом не принимается.
После исправления setup начальный R2 дал локальный положительный профиль.
Его отдельное предупреждение Python BadFD относится к capture-harness teardown,
не к пустому ACP stderr; независимый тест обязан закрывать stream objects один раз.
Начальные captures не заменяют независимую приёмку и сохранены отдельно.
Независимый v104-r1 прошёл1/1 за36.775с, но ревью оставило ACP06 открытым:
исключение ранней cleanup-стадии могло пропустить последующие попытки очистки.
После точечного исправления v105-r2 также прошёл runtime; до финального ревью
исправлена обнаруженная статически обработка not-applicable listener cleanup.
Итоговый весь профиль повторён как v105-r3; все прогоны сохранены.

[Qualification](rust-m0r1-acp-qualification.json),
[manifest](evidence/rust-m0r1-acp/manifest.json),
[public archive](evidence/rust-m0r1-acp/public-observations.tar.gz),
[matrix reconciliation](evidence/rust-m0r1-acp/matrix-reconciliation.json).
Original JSON/streams/provider bodies/system text/config private и связаны хешами;
архив публикует отдельные очищенные проекции и определения fixtures.

Матрица802 accepted/167 missing, все969IDs и исходные operations/
variants сохранены. Меняется только существующая ACP handler cell; локальных
parameter residuals нет, globals остаются в своих задачах. Wholecommands0;
полный M0–M8 и RUN09M6.12 открыты. Следующий пункт **M0.17 models**.
