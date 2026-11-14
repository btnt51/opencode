# M0.29 — upgrade method: npm/Bun проверены, весь параметр открыт

Сохранён полный scope: один параметр, пять вариантов, 11 входов, 55 измерений;
offeredVersion = 9.8.8. Матрица остаётся 965 принятых / 4 открытых / 969;
M0 — 28/65, M0.29 partial. Текущая публикация — попытка 4/14, без новых CLI.

На capture3 выполнены два genuine target и четыре supporting version probes:

| Method | До | Target | После | Время target |
| --- | --- | --- | --- | --- |
| npm 11.19.0 / Node 24.21.0 | A 9.8.7 | upgrade 9.8.8 --method npm, natural exit 0 | B 9.8.8 | 8.98 s |
| Bun 1.4.2 | A 9.8.7 | upgrade 9.8.8 --method bun, natural exit 0 | B 9.8.8 | 3.56 s |

Actual package/bin readbacks содержат точный принятый B SHA256
`74aab983c1fbfac0529704cf605a32f0e84f4de2cdaf1f2f62c8d81432a2fe26`.
Config/sentinel/shell сохранены в snapshot после target до следующего CLI.
Все прямые процессы reaped, pipes закрыты, fixture workers остановлены,
owned roots удалены, fallback termination отсутствует. Supporting probes имеют
собственную фазу. Источники A/B не изменены.

Каталог `@opencode/cli@9.8.8` — synthetic owned fixture с настоящим compiled B,
не опубликованный upstream пакет. A изначально размещён как подготовленный package
layout, не как наблюдавшаяся установка менеджером. Tool entries ведут на настоящие
npm/Bun; HOME/global-prefix/config/cache/tmp принадлежат тестовому окружению.

По каждому method наблюдались metadata, packument и tarball requests только к
named controlled resources. Локальная отправка всех 80 298 092 байтов архива
завершилась за 2.84 s (npm) / 2.78 s (Bun). Подтверждённые local send counts
не объявляются количеством полученных клиентом байтов; успешная установка B
доказана отдельно. Response deadline <=30 s и внутри общего target bound120 s.
TLS verification включена; новый owned сертификат действителен во время операции.

## Сохранённые неуспешные попытки

1. Target npm exit1 до manager execution: TLS connection error. Старый сертификат
   истёк 13 ноября20:16UTC, запуск был14ноября. Это сильное диагностическое
   объяснение, но точный exception прежний helper не сохранил. Bun не запускался.
   Public tester также обнаружил отсутствие полной карты frozen11inputs.
2. Новый TLS сработал и настоящий npm запустился, но tarball transfer оборвался
   с ECONNRESET. Прежний fixture ставил socket timeout2s и записывал HTTP200 до
   завершения sendall. Timeout/backpressure был гипотезой, точная ошибка не записана.
   Bun не запускался. Public tester обнаружил отсутствие прямого optional/default
   контракта в разрешённых файлах.
3. Runtime обоих methods прошёл. Public validation остановилась из-за трактовки
   wrapper started_at как времени первого CLI. Аналитик и reviewer подтвердили:
   preflight выполняется внутри той же операции до первого dependent CLI.
   Ошибочная validation interpretation сохранена как failed publication;
   успешные raw runtime records не переписаны.
4. Публикация переиспользует capture3 без новых запусков. Paired v1.5 различает
   wrapper start и CLI; источник порядка отмечен К. UTC и monotonic timestamps
   напрямую не сравниваются, новые timestamp задним числом не придуманы.

Независимая manual public validation v1.5: PASS для ограниченного npm/Bun scope.
Final integration review указан в [partial receipt](evidence/rust-m0r1-option-upgrade-method-parameters/npm-bun-qualification4.json).

## Доказательства и остаток

- [Подготовка3](evidence/rust-m0r1-option-upgrade-method-parameters/npm-bun-preparation3.json).
- [Наблюдения3](evidence/rust-m0r1-option-upgrade-method-parameters/npm-bun-observations3.json).
- [Source-derived порядок preflight](evidence/rust-m0r1-option-upgrade-method-parameters/source-sequence4.json).
- [Implementation brief v1.5](rust-m0r1-option-upgrade-method-parameter-research-brief.md).
- [Public tester brief v1.5](rust-m0r1-option-upgrade-method-parameter-validation-brief.md).
- [Постоянный счётчик](rust-task-attempts.json).

Следующее: genuine owned fixtures и runtime для pnpm, yarn, vp, brew; затем
сопоставление omitted/curl/invalid/alias с принятыми актами и pinned parser по
каждому frozen ID. После полной method-приёмки остаются два профиля и completeness
M0.29. Весь method-record и M0 этим частичным результатом не закрываются.
