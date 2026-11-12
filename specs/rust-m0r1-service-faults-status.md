# M0.23.c — legacy и ошибки хоста

Независимый прогон C01–C03: 1/1 PASS за 78.576 с, без пропусков. M0.23.c принят; итоговое ревью CLEAR.
Baseline: 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a; genuine compiled latest9.8.9 и source-local на Linux arm64.

- C01: отдельный peer возвращает authenticated404 для GET /api/info и POST handoff/shutdown. Оригинальный CLI завершает его через SIGTERM15, waiter его собирает; новый реальный сервис отвечает200. Предупреждение о persistent terminals проверяется целиком.
- C02: под UID1000 directory0555 вызывает настоящий PermissionDenied после остановки старого сервиса. Config bytes сохранены, listener закрыт; исходный mode восстановлен, публичное восстановление создаёт новое здоровое поколение.
- C03: родитель Source P запускается с preload, отдельный ребёнок serve--service из чистой cwd естественно падает на JSX-зависимости. Родитель возвращает1, следующие status/stop/status работают. Таймаут приложения не сокращался.

Root отдельно подтверждает реальные PID/exec/hash, порядок завершения и отсутствие оставшихся процессов/listeners. Helper cleanup True, временный root удалён; artifact/config/sentinel facts проверены. Canonical Bun: lint0/0, typecheck35/35 cached.

Полные stderr не публикуются: C02 сравнивается с одним полным хешем, C03 — с двумя точно наблюдёнными полными hash/length парами. Разрешены только точные literal-path substitutions. Публичные орacles не раскрывают stack frames; оригинальные потоки сохранены приватно и связаны SHA.

Предыдущие попытки сохранены непринятыми: GET-only peer отвечал501 на POST; затем уточнены предупреждение замены, SIGTERM peer, имя observation и две диагностические формы. R6 прошёл runtime, но ревью потребовало пять улучшений самого harness. Его успех не подменяет финальный прогон.

[Qualification](rust-m0r1-service-faults-qualification.json), [oracles](rust-m0r1-service-faults-public-oracles.json), [manifest](evidence/rust-m0r1-service-faults/independent-manifest.json).
Production не менялся; принятие Native/platform/whole-command parity не заявляется. Итог M0.23 принят после сверки16 клеток матрицы.
