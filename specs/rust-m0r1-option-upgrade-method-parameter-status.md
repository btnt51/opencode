# M0.29 — upgrade method: не принято

Попытка **1/14 неуспешна**. Общий scope сохраняется: один параметр, пять
вариантов, 11 входов, 55 измерений; offeredVersion = 9.8.8. Матрица остаётся
965 принятых / 4 открытых / 969; M0 — 28/65, M0.29 partial.

Подготовлен synthetic owned npm-каталог `@opencode/cli@9.8.8` с точными байтами
принятого compiled B. Это тестовая упаковка, не опубликованный upstream пакет.
Настоящие npm 11.19.0, Node 24.21.0 и Bun 1.4.2 привязаны к хешам. Начальный
A размещён как подготовленный package layout, а не результат установки менеджером.

Фактически выполнены один supporting `--version` (A 9.8.7, exit 0) и один
`upgrade 9.8.8 --method npm`. Target завершился самостоятельно с exit 1 за
5.32 s: запрос update metadata оборвался на TLS до запуска npm. Менеджерный
подпроцесс и HTTP response не наблюдались. Bun после первого сбоя не запускался.
Это не доказательство поведения успешного npm upgrade и не отсутствия поддержки.

Выявлен дефект fixture: прежний синтетический сертификат истёк **13 ноября 2026,
20:16 UTC**, проверка выполнялась 14 ноября. Чтение `openssl x509 -noout -dates
-ext subjectAltName` подтвердило даты и SAN `opencode.ai`, `registry.npmjs.org`.
Истечение срока — сильное диагностическое объяснение TLS-обрыва; точный TLS
exception прежний helper не сохранил, поэтому причина обрыва прямо не наблюдалась.
TLS-проверка не отключалась. Принятый прежний сертификат не изменён; следующая
попытка требует нового owned сертификата и проверки его срока до запуска.

Все два прямых процесса reaped, pipes закрыты, fixture worker остановлен,
временный root удалён; fallback termination не понадобился. Запуск повторно
внутри попытки не выполнялся. [Счётчик](rust-task-attempts.json) фиксирует failed.

Публичные факты:

- [Подготовка](evidence/rust-m0r1-option-upgrade-method-parameters/npm-bun-preparation1.json).
- [Наблюдения](evidence/rust-m0r1-option-upgrade-method-parameters/npm-bun-observations1.json).
- [Implementation brief v1.2](rust-m0r1-option-upgrade-method-parameter-research-brief.md).
- [Public tester brief v1.2](rust-m0r1-option-upgrade-method-parameter-validation-brief.md).

Независимая публичная проверка остановилась на UPGM01: preparation содержит
агрегат 11/55, но не полный список frozen case IDs/argv. Это дополнительный
документальный дефект; текущие записи не исправляются задним числом.

Следующее действие: отдельная попытка с новым тестовым TLS, явной картой всех
11 входов и прежними genuine npm/Bun target/readbacks. Затем pnpm, yarn, vp,
brew; все шесть non-curl runtime-пробелов пока открыты. Полная приёмка method,
два профиля и completeness M0.29 ещё впереди. Никакой продуктовый статус
этой записью не повышается.
