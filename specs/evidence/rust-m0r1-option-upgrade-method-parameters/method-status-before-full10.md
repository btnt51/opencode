# M0.29 — upgrade method: все менеджеры проверены; полная сверка открыта

Сохранён полный scope: один параметр, пять вариантов, 11 входов, 55 измерений;
offeredVersion = 9.8.8. Матрица остаётся 965 принятых / 4 открытых / 969;
M0 — 28/65, M0.29 partial. Активная публикация9/14 переиспользует Brew capture7;
все прежние partial receipts сохранены. Полная11input method-сверка ещё открыта.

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

## Продолжение attempt4: pnpm/Yarn

Два новых targets и четыре A/B version probes завершились natural exit0;
восемь supporting manager/config probes подтвердили версии и изолированные пути.

| Method | До | После через созданную менеджером команду | Target |
| --- | --- | --- | --- |
| pnpm 10.32.1 / Node24.21.0 | A9.8.7 | B9.8.8 через shell shim | 18.12s, exit0 |
| YarnClassic1.22.22 / Node24.21.0 | A9.8.7 | B9.8.8 через symlink | 9.27s, exit0 |

Оба underlying executables имеют тот же точный B hash. pnpm разместил пакет в
`global/5/.pnpm/@opencode+cli@9.8.8/node_modules/@opencode/cli`; hash shell shim
отличается от B и записан отдельно. После upgrade `--version` вызывался через
manager-created entry, без ручного исправления shim. Yarn symlink ведёт в пакет
owned global-folder. Root/bin/store/cache подтверждены фактическими config outputs.

Проверены official archive SHA512-integrity, все извлечённые файлы инструментов
(1077 pnpm / 11 Yarn), critical tree/bin/package witnesses. Те же synthetic B
archive и действительный test TLS переиспользованы. TLS preflight имеет actual
monotonic timestamp до supporting CLI; wrapper start включает подготовку.

Все три controlled responses каждого method полностью отправлены в пределах30s;
tarball send занял3.10s/pnpm и7.30s/Yarn. Это local writes, не счётчик полученных
клиентом байтов. Actual B/hash/version, config/sentinel/shell preservation до
следующего CLI и cleanup проверены независимо. Все14 прямых supporting/target
процессов reaped; owned roots/fixture workers убраны, fallback отсутствует.

Public manual validation UPGM01–05: PASS. Final reviewer gate — в
[partial receipt pnpm/Yarn](evidence/rust-m0r1-option-upgrade-method-parameters/pnpm-yarn-qualification4.json).
[Подготовка](evidence/rust-m0r1-option-upgrade-method-parameters/pnpm-yarn-preparation4.json),
[наблюдения](evidence/rust-m0r1-option-upgrade-method-parameters/pnpm-yarn-observations4.json).
Весь method-record остаётся unaccepted; это компонент двух frozen choice IDs.

## VP: capture6

Genuine VP1.6.0 выполнил штатный native self-setup в owned VP_HOME без frontend
зависимостей, eval/source setup-output и изменения shell profiles. Подготовленный
кэш содержит точные Node24.21.0 и полный npm11.19.0 package tree; это runtime
subset, а не заявление о полной upstream Node installation.

Actual supporting `vp install -g @opencode/cli@9.8.7` установил настоящий A из
controlled synthetic catalog. Последующий единственный frozen target
`opencode upgrade 9.8.8 --method vp` завершился natural exit0 за9.67s. Положительно
наблюдались native VP update и managed Node/npm install. Observer сохраняет разные
executable/argv images одного PID с monotonic timestamps; это выборки, не полный
exec trace.

Actual metadata @opencode/cli version9.8.7→9.8.8, разные UUIDv4 installIds,
manager=npm и underlying B hash подтверждены до следующего CLI. Native VP wrapper
и B executable имеют отдельные identities. Версия9.8.8 фактически получена через
VP-created entry после target. Config/sentinel/shell сохранены; requests и полные
local writes обслужены только declared resources, без upstream forwarding.
Local send counts не объявляются client receipt.

Один target, два A/B probes, пять supporting setup/runtime/bootstrap calls и пять
TLS preflight calls завершились/reaped; owned root/fixture workers убраны без
fallback. Public manual UPGM01–05: PASS. Final review — в
[partial receipt VP](evidence/rust-m0r1-option-upgrade-method-parameters/vp-qualification6.json).
[Подготовка6](evidence/rust-m0r1-option-upgrade-method-parameters/vp-preparation6.json),
[наблюдения6](evidence/rust-m0r1-option-upgrade-method-parameters/vp-observations6.json).

## Brew: capture7 / publication9

Genuine Homebrew7.0.13 и portable Ruby4.0.9 запущены в owned custom prefix;
штатные локальные tap/trust и supporting installA создали настоящие keg/receipt/bin.
Source archive A/B содержит точные прежние compiled binaries. Binary-only formula
использует обычный build environment и поддерживаемый skip_clean, без fake compiler,
ELF patching, fabricated receipts или host-global installation.

Homebrew требует core metadata для compiler lookup. Authentic catalog из
https://github.com/Homebrew/homebrew-core закреплён commit
`da91c77268991e6903630377506a90e5c28e5d11`, tree
`3c4d8b25c6ca0a0ceb9a875e34e94ee155654666`. Зарегистрированный genuine Core из
owned local mirror совпал поHEAD/tree и8731regular formula files. Cellar до/после
содержит только opencode-fixture; Core packages не устанавливались. Runtime
upstream/network/API/analytics/sudo отключены; archives читались по owned file URLs.
Это custom-prefix fixture, не заявление Tier1 или OS sandbox guarantee.

Один frozen `upgrade 9.8.8 --method brew` завершился natural exit0 за10.28s.
До target manager entry вернул9.8.7, после —9.8.8. Actual B hash, versioned keg,
INSTALL_RECEIPT source/version/tap, выбранные opt/bin links подтверждены до nextCLI;
subsequent probe/readback имеет свою фазу. Config/sentinel/shell/trust сохранены.
Positive process samples показывают genuine Brew/Ruby; observed stderr сохранён,
пустой канал заранее не предполагался.

Всего37 прямых calls:1target,2versions,29supporting,5TLSpreflight; natural reap,
workers nonrunning, owned root absent, no fallback. Shutdown K order и10s shared
join budget связаны с существующим observed UTC enclosing window7.153223s:
last-version start13:22:34.089096→operation completion13:22:41.242319. Это более
широкий интервал с lastCLI/postchecks/shutdown/cleanup, не exact stop stopwatch;
listener release не выдаётся за independent socket/rebind probe. Raw7 не изменён.

Public UPGM01–05: PASS. Final review — в
[partial receipt Brew](evidence/rust-m0r1-option-upgrade-method-parameters/brew-qualification9.json).
[Подготовка7](evidence/rust-m0r1-option-upgrade-method-parameters/brew-preparation7.json),
[наблюдения7](evidence/rust-m0r1-option-upgrade-method-parameters/brew-observations7.json),
[shutdown evidence9](evidence/rust-m0r1-option-upgrade-method-parameters/brew-shutdown-evidence9.json).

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
4. Публикация npm/Bun переиспользовала capture3 без новых запусков, затем явно
   согласованное продолжение pnpm/Yarn прошло и принято. Попытка завершилась failed
   при инициализации VP operator до загрузки fixture dependency, без VP calls,
   listener или temporary root. Два ранее принятых partial receipts сохранены.
5. Genuine VP setup/A-bootstrap и target прошли; B/hash/metadata readbacks есть.
   Observer сохранил промежуточный /usr/bin/env и исключил PID из дальнейших
   наблюдений, пропустив Node image для npm install. Первый failed check остановил
   проверку до post-upgrade version probe; cleanup выполнен. Raw5 сохранён.
6. Root recheck исправил дедупликацию PID/executable/argv; VP6 прошёл и принят.
   Затем Brew bootstrapA потребовал отсутствующий Core catalog, попытался external
   clone, получил CONNECT502 и остановился до Original calls. Raw6 сохранён.
7. Core catalog подготовлен подлинным localmirror; Brew runtime7 прошёл. Public
   reader ошибочно объявил target/version_after отсутствующими по усечённому выводу.
   Отрицательный gate учтён; в raw7 все три records присутствуют, данные не переписаны.
8. Адресное чтение подтвердило UPGM01–04. Shutdown10s оставался unverified без
   отдельного elapsed поля; gate сохранён как failed publication.
9. Documentary supplement использует существующие UTC endpoints и K source order;
   affected public gate PASS и независимое ревью CLEAR; Brew partial принят.
   Original повторно не запускался; полная method-сверка остаётся открытой.

Независимая manual public validation v1.5: PASS для ограниченного npm/Bun scope.
Final integration review указан в [partial receipt](evidence/rust-m0r1-option-upgrade-method-parameters/npm-bun-qualification4.json).

## Доказательства и остаток

- [Подготовка3](evidence/rust-m0r1-option-upgrade-method-parameters/npm-bun-preparation3.json).
- [Наблюдения3](evidence/rust-m0r1-option-upgrade-method-parameters/npm-bun-observations3.json).
- [Source-derived порядок preflight](evidence/rust-m0r1-option-upgrade-method-parameters/source-sequence4.json).
- [Implementation brief v1.5](rust-m0r1-option-upgrade-method-parameter-research-brief.md).
- [Public tester brief v1.5](rust-m0r1-option-upgrade-method-parameter-validation-brief.md).
- [Постоянный счётчик](rust-task-attempts.json).

Следующее: полная11input method-сверка, включая
сопоставление omitted/curl/invalid/alias с принятыми актами и pinned parser по
каждому frozen ID. После полной method-приёмки остаются два профиля и completeness
M0.29. Весь method-record и M0 этим частичным результатом не закрываются.
