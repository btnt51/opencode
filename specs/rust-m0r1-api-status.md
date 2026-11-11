# M0.15 — конечный reference-профиль CLI api

**Принят конечный reference-профиль; финальное ревью CLEAR.**
API01–07, briefs v1.0.4; девять CLI-вызовов в одном независимом
тесте: **1/1 PASS за 87.585 с**. Исходная версия закреплена на
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. Это фиксация поведения исходного CLI;
Rust-паритет и полная команда не объявляются принятыми.

## Подтверждённое поведение

- Именованные session.create/get/list используют настоящий OpenAPI сервера.
  JSON body, повторные headers, path/query parameters и явный server работают.
  Полные ответы create/get совпадают с независимым HTTP-чтением;
  list возвращает тот же объект с opaque cursor strings.
- Три сессии доказывают одновременно directory filter и limit=1:
  глобально OUTSIDE → OWNED → OLD, внутри каталога OWNED → OLD.
- Raw DELETE удаляет только OWNED, даёт exit0 и пустые stdout/stderr.
  Последующий GET даёт exit1, JSON SessionNotFoundError+LF в stdout
  и `HTTP 404 Not Found`+LF в stderr; detail/export удалённой сессии дают404.
- Явный неверный Authorization перекрывает configured credential:
  exit1, пустой stdout, `HTTP 401 Unauthorized`+LF в stderr.
- Неизвестная операция, пропущенный sessionID и BrokenHeader дают exit1,
  пустой stdout и соответствующие логические diagnostics после ANSI removal.
  Полные framework traces остаются приватными.

Экспорты OLD и OUTSIDE неизменны сразу после DELETE и после всех ошибок;
итоговый inventory содержит ровно эти две сессии. Active sessions пусты,
version/PID/URLs стабильны, bootstrap opencode.json сохранён побайтно.
Запросов к моделям нет; пароль и все данные синтетические.

## Проверки и границы

CLI ограничен30с, HTTP10с, setup90с; timeout/неполный HTTP не считается успехом.
Readiness допускает полноценный health503 до200 в одном90с окне.
Процессы CLI завершены и reaped без signal/timeout. Public service stop успешен,
последующий status — stopped+LF. OS-наблюдение подтвердило одно живое поколение
по PID/start identity/собственному cwd, затем original nonrunning и отсутствие
временного root. Отдельный daemon exitcode не заявляется.

AST/globalnames и diff checks пройдены. Production и shared helper не изменены;
canonical Bun35/35 повторно использован из принятого M0.14 с hash binding
qualification/log. Начальный capture сохранён отдельно и не заменяет независимый
тест. R1 прошёл runtime, но не принят из-за отсутствия независимого export-readback
созданной сессии. После исправления повторён весь тот же конечный профиль R2;
оба прогона сохранены. Неуспешных runtime-прогонов не было. Pre-run исправления теста сохранены
в истории briefs; последний исполняемый файл и оба brief закреплены хешами.

[Qualification](rust-m0r1-api-qualification.json),
[manifest](evidence/rust-m0r1-api/manifest.json),
[public archive](evidence/rust-m0r1-api/public-observations.tar.gz),
[matrix reconciliation](evidence/rust-m0r1-api/matrix-reconciliation.json).
Original JSON, полные streams, config и Authorization values приватны и связаны
хешами; архив содержит отдельные очищенные JSON-проекции и определения fixtures.

Матрица801 accepted/168 missing, все969 ID и исходные operations/
variants сохранены. Шесть parameter residuals остаются missing/partial в M0.29;
whole_commands_accepted=0. Полный/native/platform паритет открыт. RUN09M6.12 открыт.
Следующий пункт **M0.16 acp**.
