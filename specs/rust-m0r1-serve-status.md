# M0.14 — finite serve reference

**Принят конечный reference-профиль; финальное ревью CLEAR.**
SERVE01–06, briefs v1.0.4; один независимый unittest,
пять случаев, **1/1 PASS за 82.596с**. Три собственных loopback-сервера.

## Подтверждённое поведение

- Foreground с явными hostname127.0.0.1/port0 сообщает фактический URL;
  один SIGINT завершает его с обычным exit130, без terminating-signal result.
- Stdio сообщает compact JSON {"url":"URL"}+LF; закрытие stdin даёт exit0.
- Service mode использует пароль, заданный публичным CLI; status сообщает тот жеURL;
  public stop даёт CLIexit0/пустые streams, запущенный serve завершается exit130.
- Занятый явно заданный порт: exit1/пустойstdout, логическая диагностика
  `Failed to start server. Is port PORT in use?`; альтернативный URL не объявляется.
  Удерживаемый socket остаётся доступен и затем закрывается владельцем.
- Конфликт service/stdio: exit1/пустойstdout, логическая строка
  `Error: --service and --stdio cannot be combined`.

Health PID совпадает с запущенным процессом; URL принадлежит loopback/ненулевому
выделенному порту. Readiness использует общий90s deadline; полный health503 допускается
до200, без подмены lifecycle-code envelope. Все ожидаемые authenticated запросы
успешны; шесть missing/wrong credential probes дают401/пустойbody/Basic challenge.
Активные Session отсутствуют; запросов к моделям нет.

STDIO: GET для двух разрешённых Origin даёт200/соответствующий allow-origin;
для blocked Origin —200 без allow-origin. OPTIONS даёт204/пустойbody;
allow-origin только для разрешённых Origin. Method/header/Vary token sets и
max-age86400 закреплены. Origin — только HTTP header; внешних запросов нет.

## Доказательства и границы

Все пять процессов reaped без fallback/просроченных deadlines. Три положительных
listener недоступны после остановки; status после каждого случая stopped+LF.
Сохранены bootstrap opencode.json bytes; публичная установка servicepassword —
разрешённый setup, private service storage не инспектируется. Все credentials
синтетические, Authorization headers не записываются. Полные original JSON/streams/
negative stderr/config private/hash-bound; public archive содержит отдельные
recursive projections, логические diagnostics и fixture definitions.

Внешний OSwitness подтвердил три живых поколения по PID/start identity/ownCWD,
затем все original nonrunning и rootabsent. Дополнительный daemon exitcode не
заявляется. Runtime/helpers не менялись. AST/globalnames/diff и hash/matrix audit
пройдены. Canonical Bun35/35 reused из принятого M0.13, inputs TS/Rust/helpers
не изменены; qualification и log сохранены. Начальный capture — отдельное
наблюдение, а не независимая приёмка. Failed runtime attempts не было.

[Qualification](rust-m0r1-serve-qualification.json),
[manifest](evidence/rust-m0r1-serve/manifest.json),
[public archive](evidence/rust-m0r1-serve/public-observations.tar.gz),
[matrix reconciliation](evidence/rust-m0r1-serve/matrix-reconciliation.json).

Матрица:800 принятых/169 незакрытых случаев, все969IDs/original operations/variants
сохранены;5parameterresiduals missing/partialM0.29, wholecommands0. Вывод сгенерированного пароля, поиск свободного порта по умолчанию,
другие host/platform/service replacement/auth/CORS и Rust-паритет
остаются открытыми. RUN09M6.12 открыт. Следующий пункт **M0.15 api**.
