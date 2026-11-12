# Rust migration: исполняемый план M0–M8

**Текущая контрольная точка:** существующий TUI подключён к Rust в принятом текстовом профиле [TUI-1–4](rust-mvp-tui.md), включая сохранение истории. Приняты [M0.01](rust-m0r1-debug-startup-status.md), [M0.02](rust-m0r1-cli-matrix-status.md) и [конечный root/TUI reference M0.03](rust-m0r1-root-tui-status.md). Акты дочерних A–J перечислены ниже. Принят [M0.04: `mcp add`](rust-m0r1-mcp-add-status.md). Принят [M0.05: `mcp auth`](rust-m0r1-mcp-auth-status.md). Принят [M0.06: `mcp list`](rust-m0r1-mcp-list-status.md). Принят [M0.07: `mcp logout`](rust-m0r1-mcp-logout-status.md). Принят [M0.08: `session list`](rust-m0r1-session-list-status.md). Принят [M0.09: `session export`](rust-m0r1-session-export-status.md). Принят [M0.10: `session import`](rust-m0r1-session-import-status.md). Принят [M0.11: `session delete`](rust-m0r1-session-delete-status.md). Принят [M0.12: `run` reference](rust-m0r1-run-status.md) с открытым RUN09. Принят [M0.13: `mini`](rust-m0r1-mini-status.md). Принят [M0.14: `serve`](rust-m0r1-serve-status.md). Принят [M0.15: `api`](rust-m0r1-api-status.md). Принят [M0.16: `acp`](rust-m0r1-acp-status.md). Принят [M0.17: `models`](rust-m0r1-models-status.md) как reference с открытым MODELS06. Принят [M0.18: `pair`](rust-m0r1-pair-status.md) как конечный reference. Принят [M0.19: `reload`](rust-m0r1-reload-status.md) как конечный reference. Принят [M0.20: `stats`](rust-m0r1-stats-status.md) как конечный reference. Принят [M0.21: `upgrade`/`update`](rust-m0r1-upgrade-status.md) как конечный reference. **Новый порядок по решению пользователя: Rust-реализация → сравнение того же сценария с оригинальным OpenCode → проверки, ревью и коммит. M4.05.a/b приняты: native bash/process isolation и обычные timeout/cancel. M4.01.a принят: native text/directory read,20 paired-сравнений. [M4.02](rust-native-search-status.md) принят: native glob/grep. M4.03.a принят: native write/edit без форматтера. M4.03.b принят: registered formatter,10 Native/10 Original; родитель M4.03 закрыт. [M4.04](rust-native-patch-status.md) принят:21 Native/20 Original. [M4.07.a](rust-native-permission-status.md) принят:17 Native/17 Original flow IDs; [M4.07.b](rust-native-form-status.md) принят:18 Native tests/14 paired groups, HTTP/SSE, retention и review CLEAR; родитель M4.07 частичный, следующий результат — M4.07.c. M4.01.b–e остаются открытыми.** M0.22 и остальные reference-задачи сохранены в backlog; отдельная последовательная кампания M0 больше не блокирует Rust. [Текущая очередь поставок](rust-delivery-plan.md).

Перепроверен 11 ноября 2026 года. Это детализация [исходного плана](rust-migration.md),
а не новый объём переноса. Baseline: `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
Состояние сверено с актами приёмки и рабочими деревьями `rust-foundation`
(`da4bbbb8ab`) и `rust-continuation` (`c7914da52a`) до этого изменения документации.
Реализация находится в `rust/target/continuation-worktree`.

**Принят 1 из 9 этапов — M1. Открыты 8: M0 и M2–M8.** В M2/M3 уже есть
принятые экспериментальные части. Они сохраняются и используются при завершении
этапов. Работу продолжать по одной задаче до её приёмки; принятые результаты повторно не реализовывать.

## Как исполнять и считать завершение

- **Принято** — завершён именно результат строки в указанном объёме, есть акт.
- **Частично** — есть относящийся к задаче код или принятый ограниченный профиль;
  критерий всей строки ещё не выполнен.
- **Проверить** — подготовлена текущая работа, но её последние изменения ещё
  не прошли требуемую проверку и итоговое ревью.
- **Открыто** — результат не принят; это не утверждение об отсутствии любого кода.

ID задач постоянны. Одна строка — один проверяемый результат и один акт его
завершения. До исполнения строки с несколькими операциями/платформами её brief
фиксирует конечный список случаев из baseline. Если это несколько самостоятельных
изменений, они получают дочерние ID вида `M5.01.a`; родитель закрывается после всех
дочерних задач. Новые требования не добавляются через бесконечное расширение
профиля: найденный пробел записывается в соответствующую открытую строку.

Для изменения поведения цикл один: согласованные implementation/tester briefs →
реализация и независимые публичные тесты → требуемые проверки → ревью → акт и
коммит. Это критерии завершения каждой задачи, а не дополнительные этапы плана.
Тестер получает только публичный контракт. Исправления направляются владельцу
кода или тестов по `AGENTS.md`. Для документации достаточно проверки ссылок,
полноты и согласованности статусов. Значительный завершённый результат коммитится;
чужие и незавершённые изменения в этот коммит не включаются.

Приёмка этапа требует всех его обязательных задач, входных зависимостей и общего
exit gate исходного плана. Число строк не является процентом готовности: их
трудоёмкость различается. Успешный reference-прогон TS не означает Rust-паритет;
проверка деклараций не заменяет выполнение поведения. Неуспешные прогоны остаются
неуспешными. Уже принятые доказательства повторно используются, если их исходники
и контракт не изменились; полный обязательный набор выполняется перед приёмкой.

## Очередь и зависимости

По новому решению пользователя сначала поставляется работающая Rust-возможность,
затем тот же конечный сценарий запускается на оригинале pinned baseline. Полный
список задач ниже сохраняет обязательства и статусы; порядок числовых ID больше
не является очередью реализации. [Очередь поставок](rust-delivery-plan.md) задаёт
следующий результат и его входные зависимости.

Полный M0 не требуется перед новой Rust-функцией. Для её приёмки нужен baseline
именно её публичного поведения. Готовые reference-факты переиспользуются; пробел
проверяется при сравнении с оригиналом. Полная сверка M0 и итоговый паритет
остаются обязательными перед переключением продукта и M8.

| Этап | Состояние | Разработка и приёмка |
| --- | --- | --- |
| M0 | Частично | Сравнения по мере готовности соответствующих Rust-возможностей; полный реестр перед переключением |
| M1 | Принято | Существующий мост переиспользуется |
| M2 | Частично | Существующий native runner/TUI развивается; приёмка по полному M2 corpus |
| M3 | Частично | Нужные Session/recovery операции развиваются вместе с потребляющей возможностью |
| M4 | Частично | Первый приоритет: shell/process isolation, затем files/edit и permissions; side effects только в разрешённой границе |
| M5 | Частично по задачам | После нужных tool/security границ; совместимость существующих плагинов сохраняется |
| M6 | Открыто | Клиентские операции добавляются вместе с функцией; итоговая приёмка после M4/M5 |
| M7 | Открыто | Изолированные данные сейчас; приёмка миграции после M6 |
| M8 | Открыто | После полного required corpus, данных, M0 completeness и rollback |

Следующие зависимости относятся к итоговой приёмке соответствующих групп; они
не запрещают поставлять готовую сквозную возможность раньше. Исходные связи:

| Задача | Предшествующие результаты |
| --- | --- |
| M0.30 | M0.02–29; legacy-контракты учитываются отдельно в M0.35 |
| M0.37 | M0.31–36 и уже принятый CLI inventory |
| M0.64–65 | Все группы M0-R1–R7; готовые evidence links можно заполнять по мере закрытия строк |
| M3.14 | M3.12–13, M3.15–17; проверяется Session-семантика, файловый revert интегрируется в M4.14 |
| M3.16 | M3.15 и M3.06–09 |
| M4.15 | M4.01–14; до готовности policy инструменты проверяются только в изолированных fixtures |
| M5.12–13 | M3 durable state и M1 bridge; исполнение side effects требует M4 |
| M6.13–18 | Нужные данному потребителю операции M6.01–12 и M5 |
| M7.09 | M7.01–08; M7.11 требует M7.10; M7.12 требует M7.09–11 и M6 |
| M8.11 | M8.01–10; M8.12 после M8.11, M8.13 после переключения |

## M0 — контракты и измерения исходной версии

Все строки M0 относятся к исходной версии, кроме сверки трассировки. Rust-реализация
соответствующих возможностей принимается в M2–M8. Владельцы текущего и целевого
поведения фиксируются в реестре; общий [ledger M0](rust-m0-closure-ledger.md)
сохраняет подробную историю доказательств.

### M0-R1: текущая работа и CLI

Приняты ограниченные help/invalid, service state/channel/lifecycle, plugin, auth
и debug-after-activation профили. Их границы и ссылки собраны в
[CLI remaining](rust-m0r1-cli-remaining.md). Они не требуют повторного создания.

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M0.01 | Принято | Закрыть текущий debug early-startup профиль v1.0.1 | Последняя версия независимых тестов проверена на сохранённом захвате 20 случаев/60 CLI/120 HTTP; устранены подтверждённые дефекты, выполнены требуемые проверки и итоговое ревью; акт, воспроизведение и значимый коммит сохранены. Ненаблюдавшиеся фазы не объявлены наблюдавшимися |
| M0.02 | Принято | Составить конечную матрицу оставшихся CLI-профилей | Каждая из 45 команд, alias update, 121 local parameter и globals связаны с принятым либо конкретным отсутствующим случаем; обязательные сочетания config/env/channel/platform перечислены без требования полного декартова произведения |
| M0.03 | Принято | Зафиксировать запуск root/TUI | [Конечный reference A–J](rust-m0r1-root-tui-status.md): server/directory/startup/локальные параметры, errors и close/reopen зафиксированы; H baseline failure сохранён, unproven variants → M0.29 |
| M0.04 | Принято | Зафиксировать `mcp add` | [Акт](rust-m0r1-mcp-add-status.md): пять групп/12 вызовов PASS1/1, local/remote overwrite, четыре project-пути, global и пять errors; scoped matrix и CLEAR, остатки вариантов → M0.29 |
| M0.05 | Принято | Зафиксировать `mcp auth` | [Акт](rust-m0r1-mcp-auth-status.md): три loopback OAuth ветки PASS3/3, accept/persistence через restart, reject400/CLIexit1, SIGINT130 pending; четыре поколения nonrunning, scoped matrix и CLEAR; name variants → M0.29, server-attempt cancellation → M0.38/M5.16 |
| M0.06 | Принято | Зафиксировать `mcp list` | [Акт](rust-m0r1-mcp-list-status.md): PASS1/1, три settled local stdio профиля — empty, sorted connected, failed initialize; exact outputs/exit0, конфиги unchanged, live generation/child cleanup, scoped matrix и CLEAR; cold/auth/remote/native parity открыты |
| M0.07 | Принято | Зафиксировать `mcp logout` | [Акт](rust-m0r1-mcp-logout-status.md): PASS1/1, genuine OAuth seed, exact removal/repeat outputs, durable absence после restart; frozen harness, три live generations/nonrunning, scoped matrix и CLEAR; name variants → M0.29, broader auth/native parity открыты |
| M0.08 | Принято | Зафиксировать `session list` | [Акт](rust-m0r1-session-list-status.md): PASS1/1, семь CLI cases, default100/limits1 и101, project/newest-child filters, exact formats/refused error;103 snapshots unchanged, bounded cleanup, scoped matrix и CLEAR; четыре parameter residuals → M0.29 |
| M0.09 | Принято | Зафиксировать `session export` | [Акт](rust-m0r1-session-export-status.md): PASS1/1, четыре raw/sanitize/missing CLI cases, typed two-user/file history, exact bytes/redaction/no-creation/preservation, bounded cleanup, scoped matrix и CLEAR; четыре parameter residuals → M0.29 |
| M0.10 | Принято | Зафиксировать `session import` | [Пять local/repeat/URL-destination/syntax/schema cases](rust-m0r1-session-import-status.md): runtime1/1,74.544с, история/каталог/неизменность/cleanup; final review CLEAR; option residuals M0.29 |
| M0.11 | Принято | Зафиксировать `session delete` | [Parent/child removal и repeat absent ID](rust-m0r1-session-delete-status.md): runtime1/1,53.986с, preserved exports/config/identity, OS cleanup; final review CLEAR; parameter residuals M0.29 |
| M0.12 | Принято | Зафиксировать `run` | [Семь localhost reference cases](rust-m0r1-run-status.md): characterization1/1,82.067с, final review CLEAR; функциональные потери JSON не PASS, RUN09 открыт M6.12;15parameterresidualsM0.29 |
| M0.13 | Принято | Зафиксировать `mini` | [Шесть PTY source cases](rust-m0r1-mini-status.md): runtime1/1,128.956с; финальное ревью CLEAR;11parameterresidualsM0.29 |
| M0.14 | Принято | Зафиксировать `serve` | [Пять loopback source cases](rust-m0r1-serve-status.md): runtime1/1,82.596с; финальное ревью CLEAR;5parameterresidualsM0.29 |
| M0.15 | Принято | Зафиксировать `api` | [Девять source CLI вызовов](rust-m0r1-api-status.md): 1/1 PASS,87.585с; финальное ревью CLEAR;6parameterresidualsM0.29 |
| M0.16 | Принято | Зафиксировать `acp` | [Два source ACP lifecycle](rust-m0r1-acp-status.md): 1/1 PASS,37.000с; четыре local prompts; финальное ревью CLEAR |
| M0.17 | Принято | Зафиксировать `models` | [Четыре source CLI случая](rust-m0r1-models-status.md): characterization1/1,71.420с; standalone functional verdict отдельно, MODELS06 открыт M6.12; ревью CLEAR |
| M0.18 | Принято | Зафиксировать `pair` | [Четыре source CLI случая](rust-m0r1-pair-status.md): default/HTTP/HTTPS/occupied port,1/1,192.148с; QR presentation only; ревью CLEAR |
| M0.19 | Принято | Зафиксировать `reload` | [Три source CLI случая](rust-m0r1-reload-status.md): OLD→NEW/standalone/refused,1/1,80.908с; сессия сохранена; ревью CLEAR |
| M0.20 | Принято | Зафиксировать `stats` | [Десять source CLI случаев](rust-m0r1-stats-status.md): empty/seeded ranges/projects/details/refused,1/1,95.288с; ревью CLEAR |
| M0.21 | Принято | Зафиксировать `upgrade`/alias `update` | [Шесть isolated-install source случаев](rust-m0r1-upgrade-status.md): detection/same-version/latest/explicit/alias/refusals,1/1,59.899с; --dry-run отсутствует, version skip отдельно; ревью CLEAR |
| M0.22 | Открыто | Зафиксировать `uninstall` | Удаление, сохранение данных и повторный запуск имеют контракт на отдельной установке |
| M0.23 | Частично | Закрыть недостающие service-профили | Только отсутствующие клетки M0.02 по полям, каналам, legacy replacement и host failures дополнены наблюдениями |
| M0.24 | Частично | Закрыть недостающие auth-профили CLI | Пробелы config/env/channel/platform относительно принятого v1.5 закрыты; provider auth описывается также в M0.32 |
| M0.25 | Частично | Зафиксировать холодную инвентаризацию plugin CLI | Результат до активации, порядок переходов и граница готовности проверены отдельно от settled-профиля |
| M0.26 | Частично | Зафиксировать удалённое разрешение plugin CLI | Controlled package/git sources, версии и ошибки разрешения имеют reference-результаты |
| M0.27 | Частично | Закрыть оставшиеся debug-профили | Незаполненные selector/env/channel/platform клетки после M0.01 связаны с доказательствами |
| M0.28 | Открыто | Зафиксировать framework globals | Version/completions/wizard/log-level/print-logs имеют отдельные случаи и ожидаемые side effects |
| M0.29 | Частично | Зафиксировать общие правила CLI options | Inheritance, aliases, negation, defaults, permitted cardinalities (включая quoted-empty/missing values) и config/env precedence имеют конечную таблицу случаев |
| M0.30 | Частично | Сверить полноту CLI reference | Все клетки M0.02 закрыты доказательством или явно обоснованной неприменимостью; отсутствующие платформы остаются блокерами, а Rust-паритет отнесён к M6.12 |

### Дочерние результаты M0.03

193 строки основного плана — родительские результаты; дочерние ID уточняют их, не меняя объём переноса.

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M0.03.a | Принято | Explicit-server TUI и directory | [Пять pinned reference случаев](rust-m0r1-root-tui-a-status.md), VT/HTTP/exit evidence, проверки и ревью приняты |
| M0.03.b | Принято | Настроенный source-dev managed startup/reuse | [B01/B02 и stop](rust-m0r1-root-tui-b-status.md) приняты в объявленном runtime после bounded witness и CLEAR; failed clean/config-projection attempts сохранены, clean portability не заявлена |
| M0.03.c | Принято | Политика несовпадения версии в конечном runtime-профиле | [C01/C02](rust-m0r1-root-tui-c-status.md): source explicit warning/preservation; compiled dev9.8.7→9.8.8 implicit replacement; bounded lifecycle witness и CLEAR |
| M0.03.d | Принято | Source-dev standalone TUI lifecycle | [D01/D02](rust-m0r1-root-tui-d-status.md): actual Home/quit0, private generations nonrunning в10с, sentinel сохранён и остановлен публично; полный8/8 и CLEAR |
| M0.03.e | Принято | Source-dev explicit connection errors | [E01–03](rust-m0r1-root-tui-e-status.md): missing/wrong password и refused TCP; CLI/отдельные HTTP probes/cleanup, required5/5 и CLEAR |
| M0.03.f | Принято | Явный выбор существующей сессии в source-dev TUI | [F01/F02](rust-m0r1-root-tui-f-status.md): sidebar title и выбранный каталог160×30, сохранность пустых сессий/серверной identity; gate2/2 и CLEAR |
| M0.03.g | Принято | Source-dev continue по каталогу и порядку updated/ID | [G01/G02](rust-m0r1-root-tui-g-status.md): подходящая latest-сессия/empty Home без создания; corrected G1/1, bound F reuse и metadata-only label fix; CLEAR |
| M0.03.h | Принято | Начальный prompt: reference + Rust target delta | [H status](rust-m0r1-root-tui-h-status.md): H01 functional FAIL сохранён; исправленный H02 PASS и оба bare Rust startup PASS; cleanup limits раскрыты, CLEAR |
| M0.03.i | Принято | Permission mode flags root/TUI | [Акт](rust-m0r1-root-tui-i-status.md): все четыре фазы PASS1/1,100.573с, ask/replied/pending и deny, нормальный quit/EOF, disclosed diagnostics; CLEAR |
| M0.03.j | Принято | Ошибки выбора сессии root/TUI | [Акт](rust-m0r1-root-tui-j-status.md): два случая PASS1/1,59.612с, error→Home, independent state/sentinel/normal quit/EOF, CLEAR |

M0.03 принят в конечном reference-профиле A–J. Девять original parameter residual cells остаются missing/partial под M0.29 (aliases/explicit true-false/negation/quoted-empty/missing values), с исходными IDs/вариантами. Cross-cutting config/globals/platform/completeness — M0.27/.28/.29/.30/.36; полный Rust parity — M6.12. H01 failure и runtime limitations сохранены; новых root runtime-подпунктов для этой строки не требуется.

### M0-R1: остальной инвентарь; сверяется по потребляющей Rust-возможности

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M0.31 | Частично | Закрыть публичный provider/media inventory | Помимо 43 exports/23 declarations перечислены wildcard subpaths, dynamic boundaries и отдельные IDs всех публичных операций |
| M0.32 | Открыто | Зафиксировать provider configuration/auth/model selection | Defaults, credentials/refresh, model metadata и ошибки разрешения имеют публичные reference-случаи |
| M0.33 | Открыто | Зафиксировать LLM wire-профили | Для каждого baseline-протокола есть text/tools/usage/cache/error/continuation/stream-cancel fixtures без скрытой нормализации |
| M0.34 | Открыто | Зафиксировать media-профили | Для inline/stream/queued протоколов перечислены body/decoder/model-specific варианты и подтверждены submit/poll/resume/cancel/errors |
| M0.35 | Частично | Выделить legacy-контракты | Зафиксирован источник прежней `dev`, отдельные IDs API/plugin/import/auth/shell контрактов и целевые адаптеры; V2 и legacy не смешаны |
| M0.36 | Открыто | Зафиксировать платформенную матрицу | Для каждого поддерживаемого OS/arch/runtime указаны требуемые возможности, средства проверки и известные ограничения |
| M0.37 | Частично | Завершить каталог возможностей | У каждого capability ID есть точная операция, current/target owner, этап и публичный сценарий; 4 773 unresolved записи разобраны, enumeration_complete подтверждён полнотой, а не сменой флага |

### M0-R2: публичные транспорты; после инвентаря

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M0.38 | Частично | Дополнить HTTP reference результатами доменов | Каждая операция связана с success/error/defaults, auth/CORS/Location; расхождения OpenAPI и исходников объяснены |
| M0.39 | Частично | Зафиксировать SSE/replay | Cursor, порядок, replay→live, Unicode/framing, disconnect/cancel/backpressure наблюдаются через публичный transport |
| M0.40 | Открыто | Зафиксировать WebSocket/RPC | Handshake, запрос/ответ/ошибка, correlation и закрытие соединения закреплены |
| M0.41 | Открыто | Зафиксировать forms | Создание, ответ, отклонение, отмена и исчезновение потребителя имеют reference-контракт |
| M0.42 | Открыто | Зафиксировать PTY/persistent PTY | Create/read/write/resize/attach/detach/restart/exit проверены отдельно для обоих lifecycle |
| M0.43 | Открыто | Зафиксировать потребительские протоколы | Конечные сценарии существующих web/TUI/desktop/SDK/ACP потребителей связаны с реальными вызовами; декларации клиента не заменяют запуск |

### M0-R3: сессии; после транспортных контрактов

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M0.44 | Частично | Завершить admission/delivery reference | Принятые 34 clauses дополнены отсутствующими control/conflict/cancel/steer случаями; закреплены атомарность доставки и first-admission semantics |
| M0.45 | Частично | Завершить execution/retry/restart reference | Дополнены существующие 10 clauses: Step/Attempt, allowance, continuation, interrupt, claims, crash boundaries и durable limit accounting |
| M0.46 | Частично | Завершить Instructions reference | К принятым 30 clauses добавлены недостающие producers и fork/move/revert/epoch/unavailable-source профили |
| M0.47 | Открыто | Зафиксировать compaction | Plugin strategy selection, prepared request, replacement window, overflow/rejection, usage и checkpoint имеют случаи |
| M0.48 | Открыто | Зафиксировать controls/jobs | Pending move/compaction, порядок controls, background jobs и их восстановление имеют публичные сценарии |

### M0-R4: данные; reference, без реализации Rust-мигратора

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M0.49 | Частично | Подготовить versioned datasets | Поддерживаемые schema versions представлены обезличенными данными с sessions/events/instructions/plugin state/claims/jobs и ожидаемыми связями |
| M0.50 | Открыто | Зафиксировать import/export и отказ схем | Форматы и поведение unknown/corrupt schema подтверждены на копиях |
| M0.51 | Открыто | Зафиксировать WAL-consistent backup | Полученная согласованная копия открывается и проходит сверку IDs/relationships/event order |
| M0.52 | Открыто | Определить проверяемый rollback-контракт | На TS fixtures зафиксирован набор подтверждённых записей и проверка их сохранения после обратного импорта; Rust reverse export принимается только в M7 |

### M0-R5: плагины и SDK

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M0.53 | Частично | Собрать corpus текущих плагинов | Каждый публичный V2 domain/method связан с unchanged fixture, ошибками, ordering и side effects; пользовательские плагины включены при наличии, недоступные отмечены блокерами |
| M0.54 | Частично | Собрать corpus legacy-плагинов | Старые package entrypoints/hooks/options/tools/auth/shell/SDK/TUI имеют неизменённые fixtures, отдельно от V2 |
| M0.55 | Частично | Зафиксировать instance/scope lifecycle | Setup, selected instances, reload, dispose/finalizers, reentrant SDK, storage и RPC наблюдаются вне ограниченного M1 proof |
| M0.56 | Частично | Зафиксировать embedding/Workerd baseline | Existing Promise/Effect embedded apps и Workerd entrypoints имеют повторяемые runtime-сценарии и явно перечисленные ограничения |

### M0-R6: security и доработки форка

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M0.57 | Открыто | Зафиксировать sandbox/files/process policy | Allow/deny, symlinks, cwd, env, output bounds и owned-process cleanup имеют отрицательные и положительные случаи |
| M0.58 | Открыто | Зафиксировать network policy | Restricted relay и provider/MCP networking дают ожидаемые allow/deny/proxy результаты на controlled endpoints |
| M0.59 | Открыто | Зафиксировать `/goal` | Complete и sandbox-blocked fixtures воспроизводят статус и инструкции; общий бесконечный scheduler не обещается |
| M0.60 | Открыто | Зафиксировать Telegram/proxy | Уведомления, ошибки доставки и per-destination proxy проверены с изолированным endpoint |

### M0-R7: измерения и поставка

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M0.61 | Частично | Записать baseline производительности | К четырём basic lanes добавлены latency/throughput/cancel/recovery/memory с фиксированными входами, окружением и статистикой |
| M0.62 | Открыто | Установить численные performance gates | Для каждой метрики задан предел и метод сравнения до измерения Rust-кандидата; нет произвольного «достаточно быстро» |
| M0.63 | Открыто | Зафиксировать жизненный цикл поставки | Install/update/start/stop/uninstall/rollback покрывают M0.36 на отдельных установках; CLI-результаты M0.21–22 переиспользованы |

### M0-R8: трассировка и приёмка

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M0.64 | Частично | Связать capability → scenario → evidence | Дополнены текущие 314 mapped/34 unmapped claims и 136 linked/818 unlinked features; relation-only links не повышают статус возможности |
| M0.65 | Частично | Принять полный M0 | M0.01–64 закрыты, обязательный reference corpus воспроизводим, все R1–R8 и численные gates проверены, итоговый акт перечисляет доказательства без неизвестных обязательных границ |

## M1 — каркас и проверка совместимости

Этап принят как **feasibility/readiness**, а не полная совместимость. Входом был
declaration foundation M0. Нижеследующее разбиение отражает существующий
[акт M1](rust-m1-closure.md); заново выполнять весь этап не требуется.

| ID | Статус | Атомарный результат | Готово, когда / принятый объём |
| --- | --- | --- | --- |
| M1.01 | Принято | Cargo/toolchain/lock/bootstrap | Воспроизводимая локальная сборка и закреплённые зависимости; удалённый CI ещё не квалифицирован |
| M1.02 | Принято | Rust supervisor ↔ Bun protocol | Handshake, frames, IDs, errors, bounds и lifecycle доказаны в M1a/b |
| M1.03 | Принято | Promise/Effect synchronous editors | Неизменённые sample plugins сохраняют порядок и семантику transform |
| M1.04 | Принято | AI handles/stream/cancel | Ограниченный model bridge выполняет stream/tool/cancel и освобождение ресурсов |
| M1.05 | Принято | Explicit instances и reentrant SDK | Callback не блокирует обратный RPC; изоляция, reload/dispose и Rust-owned KV доказаны в M1c; это не durable product storage |
| M1.06 | Принято | Legacy tools/hooks proof | Неизменённые samples, execution hooks и awaitable dispose квалифицированы в M1d/e |
| M1.07 | Принято | Crash/cancel/lifetime proof | M1f подтверждает bounded failure и owned-child cleanup; detached descendants и другие платформы остаются M4/M6/M8 |
| M1.08 | Принято | TUI plugin proof | Сохранённый production renderer выполняет unchanged plugin, command/keybinding/render/unload; Node capture проверен |
| M1.09 | Принято | Embedded/Workerd архитектурное решение | Стратегия и runtime-блокеры записаны; TS host сохраняется до M6, HTTP не подменяет same-process API |
| M1.10 | Принято | Акт готовности моста | Доказательства и downstream blockers сведены в акт от 7 ноября; полный M0 и паритет не объявлены принятыми |

## M2 — автономный Rust-агент

Вход для разработки: принятый M1 и существующий native runtime. Для приёмки M2
нужен M2-specific paired corpus; остальные группы M0 не блокируют разработку.
Имеющиеся доказательства: [M2A](rust-m2a-status.md), [M2B](rust-m2b-status.md),
[M2C](rust-m2c-status.md). Экспериментальный `/experimental/m2` не выдаётся за V2 API.

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M2.01 | Открыто | Сопоставить экспериментальный агент с baseline его операций | Составлен конечный список расхождений минимального агента и M0; full V2 consumers оставлены в M6 |
| M2.02 | Частично | Изолированное durable-хранилище агента | Create/open, atomic writes, schema ошибок и повторное открытие проходят M2-specific corpus; нет TS writer |
| M2.03 | Частично | Native model request/stream | Один нативный протокол проходит text/tool/error/usage/cancel fixtures без TS SessionRunner |
| M2.04 | Частично | Prompt → assistant response | Создание сессии, prompt, stream и terminal state связаны одним публичным ID и сохраняются |
| M2.05 | Частично | JS transform в native запросе | Неизменённый plugin изменяет подготовленный запрос в ожидаемой фазе через принятый мост |
| M2.06 | Частично | Безопасный JS tool → continuation | Детерминированный tool без shell/произвольной записи возвращает связанный результат, модель продолжает ответ |
| M2.07 | Частично | Interrupt автономного агента | Публичная отмена останавливает stream/tool в границах M2 и не оставляет активную работу |
| M2.08 | Частично | Reopen history | После рестарта видны подтверждённые сообщения и tool results; нет неявного запуска TS runner |
| M2.09 | Частично | CLI и HTTP/SSE входы агента | Одинаковые M2 операции проходят через оба входа с auth/errors/закрытием соединения |
| M2.10 | Частично | Финальный M2 deterministic и live smoke | Замороженный кандидат проходит обязательный corpus и отдельный OpenRouter stream/tool/cancel smoke; выбор самой дешёвой пригодной модели проверяется на момент запуска, секреты не логируются |
| M2.11 | Открыто | Принять M2 | M1 и M2-specific baseline приняты; M2.01–10 выполнены на согласованном кандидате, exit gate prompt→tool→answer→reopen подтверждён актом |

## M3 — Session Core и восстановление

Вход: принятый M2. Уже подготовлены [FIFO M2E](rust-m2e-status.md),
[drain M2F](rust-m2f-status.md), [steering M2G](rust-m2g-status.md),
[concurrency M2H](rust-m2h-status.md), [claims M3A](rust-m3a-status.md),
[Steps M3B](rust-m3b-status.md), [coordinator M3C](rust-m3c-status.md),
[shared Step M3D](rust-m3d-closure.md). Это части реализации, не полный M3.

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M3.01 | Частично | Durable admission/delivery | Enqueue публикуется до wake; consume inbox и visible message атомарны, resume:false остаётся admit-only |
| M3.02 | Частично | Idempotency ID | Pending/delivered user и synthetic соблюдают first admission wins; cross-Session/type конфликтуют |
| M3.03 | Частично | Pending cancel/update | До доставки можно отменять и менять queue/steer; публичные результаты совпадают с M0 |
| M3.04 | Частично | Порядок queue/steer | Safe/idle boundaries, compaction priority до move, FIFO и один queued item дают baseline порядок |
| M3.05 | Частично | Process-local coordinator | Same-Session join/coalesced wake и параллельные разные Sessions проходят corpus; coordinator принимает Session ID без Location layer |
| M3.06 | Частично | Logical Step/Physical Attempt accounting | Один stream на Attempt, pre-output retry не расходует новый Step; allowances сбрасываются при продвижении нового ввода по baseline |
| M3.07 | Частично | Durable continuation | Перед продолжением перечитывается история; incomplete stream и один full-context retry после rejection сохраняют counters и checkpoints |
| M3.08 | Частично | Claims lifecycle | Completion/failure/user interrupt снимают claim, shutdown/death сохраняют; takeover живого владельца запрещён |
| M3.09 | Частично | Managed restart | Claimed top-level Sessions восстанавливаются с точным durable attempt accounting/limit и terminalization; нет обещания exactly-once |
| M3.10 | Частично | Session interruption | Active local chain отменяется; known idle/unowned — no-op, unknown Session — публичная ошибка |
| M3.11 | Частично | Location и selected plugin instance | Runner/model/tools/permissions привязаны к Location; выбранный instance сохраняет cache key, isolation и cleanup |
| M3.12 | Частично | Instructions assembly/persistence | Built-ins/discovery/guidance/entries и blobs/state/changed hashes формируют запрос и хронологические updates; guidance/skills/MCP/reference/plugin producers из NI07 подключены по baseline |
| M3.13 | Частично | Instructions unavailable sources | Сохраняется последнее значение; только initial complete delta блокируется по baseline; отказ и восстановление проверены публичным corpus |
| M3.14 | Открыто | Instructions epochs | Compaction/move/revert/fork интеграции NI07 дают правильные baseline/current значения и chronological text, включая ранний fork cutoff |
| M3.15 | Открыто | Native compaction strategy bridge | Plugin registry выбирает последнюю стратегию и преобразует prepared request в replacement window; Core сохраняет policy/accounting |
| M3.16 | Открыто | Overflow-compaction recovery | Единственный rebuild, rejection/interruption/usage и durable checkpoint проходят reference cases |
| M3.17 | Открыто | Move/compaction controls | Control conflicts, pending delivery и порядок выполняются по M0, без подмены user idempotency |
| M3.18 | Открыто | Background jobs persistence | Состояние, отмена, restart и связь с Session сохраняются по baseline |
| M3.19 | Открыто | Event projections/replay | Durable events содержат новые факты; производное состояние строится проекциями, replay ownership отделено от execution |
| M3.20 | Частично | Crash-boundary qualification | Матрица до/после admission/delivery/claim/provider/tool/job/host crash проходит; допустимые повторные эффекты явно записаны |
| M3.21 | Открыто | Принять M3 | Все R3 reference cases, оставшиеся Instructions/compaction/controls/jobs, physical/default profiles и включение по умолчанию квалифицированы; обязательный regression и итоговое ревью пройдены |

## M4 — инструменты и security

Вход: M3 и готовые reference-контракты M0-R6. Policy-задачи M4.08–12
обязательны до выполнения tools/MCP с побочными эффектами вне изолированных тестов.

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M4.01 | Частично | File read/list | Пути, кодировки, отсутствующие файлы и ограничения вывода совпадают с baseline |
| M4.02 | Принято | Search | [Native glob/grep](rust-native-search-status.md):19 случаев,17 registered-original comparisons, порядок/exclusions/truncation, checks и SEARCH01–06 review CLEAR |
| M4.03 | Принято | Edit/write | [M4.03.a](rust-native-write-status.md):20 Native/18 Original; [M4.03.b](rust-native-formatter-status.md):10 Native/10 Original с реальным formatter, checks/review CLEAR |
| M4.04 | Принято | Apply patch | [Native patch](rust-native-patch-status.md):21 Native/20 Original, multi-file/move/context/BOM/format, preparation-atomic и application/post-read partial effects, checks/review CLEAR |
| M4.05 | Частично | Shell execution | Cwd/env/stdin/stdout/stderr/exit, timeout/cancel и streaming проверены |
| M4.06 | Открыто | Background process tools | Spawn/status/read/stop и cleanup descendants соблюдают документированную границу владения |
| M4.07 | Частично | Permission decisions/forms | [M4.07.a](rust-native-permission-status.md) принят: file-tool decisions, saved/pending API,17 paired flows; [M4.07.b](rust-native-form-status.md) принят: question/Form,18 Native tests/14 paired groups; остальные tool gates остаются c |
| M4.08 | Открыто | Filesystem sandbox | Allowed roots, traversal/symlink и deny cases проверены реальными файловыми операциями |
| M4.09 | Открыто | Restricted networking/relay | Разрешённые endpoints доступны, запрещённые недоступны; proxy и relay не обходят policy |
| M4.10 | Открыто | Provider/MCP network policy | Оба транспорта применяют baseline policy; отказы и отмена не оставляют соединения |
| M4.11 | Открыто | Environment/credential boundary | Передаваемые env и redaction соответствуют M0; secrets не попадают в публичный output |
| M4.12 | Открыто | Resource/output limits | Process/time/output limits и truncation/cancel воспроизводят baseline без зависаний |
| M4.13 | Открыто | Snapshot | Снимок рабочего состояния пригоден для baseline diff/revert и не захватывает лишние данные |
| M4.14 | Открыто | Revert | Подтверждённый revert восстанавливает files/session state и Instructions согласно M3 |
| M4.15 | Открыто | Реальная задача изменения проекта | Rust-агент читает, меняет и проверяет тестовый проект; отдельно проходит denial и cleanup |
| M4.16 | Открыто | Принять M4 | Положительные/отрицательные M0-R6 cases и M4.15 проходят; ограничения arbitrary JS и owned processes явно сохранены |

### Разрешения и формы — дочерние задачи M4.07

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M4.07.a | Принято | Permission decisions для read/write/edit/patch и публичный pending/saved API | [Результат](rust-native-permission-status.md):17 Native/17 Original flow IDs, restart/cancel/close, canonical model content, HTTP/SSE, checks и review CLEAR |
| M4.07.b | Принято | Question/Form API | [Результат](rust-native-form-status.md):18 Native tests/14 paired groups, ответы/отмена/history/restart, HTTP/SSE и реальная retention, permission16/TUI10, checks/review CLEAR |
| M4.07.c | Частично | Permission-границы остальных tools | Parsed shell resources, search и внешние пути проверены на Rust и оригинале; неподдерживаемые операции явно запрещены |

Последовательные атомарные поставки внутри M4.07.c (не новые родительские задачи):

| ID | Статус | Результат |
| --- | --- | --- |
| M4.07.c1 | Принято | [Результат](rust-native-search-permission-status.md):14 Native tests/25 calls,23 Original internal calls, HTTP/SSE, lifecycle, checks и review CLEAR; external guard cases Native-only |
| M4.07.c2 | Открыто | Parsed shell permissions до subprocess; pipe/process group isolation сохраняется; paired Original |
| M4.07.c3 | Открыто | external_directory/внешние пути native tools; порядок разрешений и эффекты совпадают с Original |


Принятие каждой дочерней задачи требует полного цикла из
[очереди поставок](rust-delivery-plan.md). Код без завершённого сравнения не закрывает ID.

### Запись и редактирование — дочерние задачи M4.03

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M4.03.a | Принято | Native write/edit без включённого форматтера | [Результат](rust-native-write-status.md):20 Native calls,18 independently reset Original comparisons, before/after bytes/patch/counts, regressions и review CLEAR |
| M4.03.b | Принято | Реальный formatter hook и его совместимость | [Результат](rust-native-formatter-status.md):10 Native/10 Original; точные final bytes/diff, порядок, cwd/env, ошибки, natural close, checks/review CLEAR |

### Чтение файлов — дочерние задачи M4.01

| ID | Статус | Конечный результат | Условие приёмки |
| --- | --- | --- | --- |
| M4.01.a | Принято | Native read обычного текста и каталогов | [Результат](rust-native-read-status.md):22 native cases,20 original comparisons, FILE01–06 review CLEAR; родитель M4.01 частично |
| M4.01.b | Открыто | Изображения и PDF | Те же типы attachments, MIME и ошибки через native provider request и оригинальный read |
| M4.01.c | Открыто | Поиск альтернативных имён | Совпадающий выбор и ошибки при опечатках/неоднозначности, сравнение с оригиналом |
| M4.01.d | Открыто | Инструкции, обнаруживаемые при чтении | Инструкции попадают в следующий model request с исходной областью и порядком; paired-сценарии |
| M4.01.e | Открыто | Остальные filesystem/encoding/MIME границы | Полный agreed corpus, ограничения больших файлов и поддерживаемые платформы; после этого принимается родитель M4.01 |

### Первая поставка shell — дочерние задачи M4.05

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M4.05.a | Принято | Bash в дочернем процессе Rust с отдельными stdin/stdout/stderr pipe | [Результат](rust-native-shell-status.md): шесть native cases1/1,41.206s, split UTF-8 и live output; original5/5; review CLEAR |
| M4.05.b | Принято | Timeout/cancel и завершение принадлежащих команде процессов | [Тот же результат](rust-native-shell-status.md): обычные descendants/маркеры/агент/исходный API проверены вместе с a; detached/sandbox не заявлены; review CLEAR |
| M4.05.c | Открыто | Полный shell-контракт и пользовательский путь | Cwd/env/stdin/output bounds/streaming, permission decisions и реальный вызов из агента/TUI проверены на Rust и оригинале; после этого принимается весь M4.05 |

## M5 — AI, плагины и расширения

Вход: M3; принятие и исполнение расширений с эффектами — после M4.
Состав операций берётся из закрытых M0.31–35 и M0.53–56, а не из новых догадок.
Для больших семейств ниже дочерние задачи создаются по protocol/domain ID до записи кода.

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M5.01 | Открыто | Provider config/catalog/model resolution | Metadata, defaults, model selection и ошибки совпадают с M0.32 |
| M5.02 | Открыто | Provider credentials/auth refresh | Login/token/refresh/logout hooks сохраняют существующие контракты и policy M4 |
| M5.03 | Частично | Native LLM protocol adapters | Все протоколы M0.33 проходят text/tools/usage/cache/reasoning/continuation/error cases; один M2 adapter не закрывает семейство |
| M5.04 | Частично | JS AI SDK providers | Models/streams/abort/resources исполняются в Bun; Rust получает совместимые frames и явные ошибки |
| M5.05 | Открыто | Inline media protocols | Все inline маршруты M0.34 проходят body/result/model-specific/error corpus |
| M5.06 | Открыто | Streaming media protocols | Stream framing/decoder/termination/cancel проходят corpus для каждого маршрута |
| M5.07 | Открыто | Queued media protocols | Submit/poll/resume/cancel и terminal errors совпадают с baseline |
| M5.08 | Частично | Plugin source/options loading | Package/local/git sources, dependency resolution, options и ошибки проходят unchanged fixtures |
| M5.09 | Частично | Promise plugin domains | Каждый Promise domain/method M0.53 проходит transforms/hooks/order/errors без изменения плагина |
| M5.10 | Частично | Effect plugin domains | Каждый Effect domain/method и scopes/finalizers проходит unchanged corpus |
| M5.11 | Частично | Public host API/lifecycle | Source/open/reload/dispose, registration cleanup и failure имеют baseline результат |
| M5.12 | Частично | Durable plugin storage | Read/write/scan/revision и restart используют Rust storage через RPC, без прямого доступа host к продуктовой БД |
| M5.13 | Частично | Plugin RPC/reentrant SDK | Callback/отмена/error/correlation и обратные SDK вызовы проходят без lock deadlock |
| M5.14 | Частично | Legacy plugin adapters | Старые entrypoints, hooks/options/tools/BunShell/auth/SDK callbacks работают на неизменённых M0.54 fixtures |
| M5.15 | Открыто | MCP transport lifecycle | Baseline transports выполняют connect/list/call/cancel/disconnect по M4 policy |
| M5.16 | Открыто | MCP authentication | Auth/refresh/logout/reconnect и отказ проходят controlled provider corpus |
| M5.17 | Открыто | Skills/commands | Discovery, parameters, rendering/invocation и priority совпадают с baseline |
| M5.18 | Открыто | VCS/worktree callbacks | Creation/selection/diff/cleanup и plugin callbacks проходят на отдельных Git fixtures |
| M5.19 | Открыто | Workspace/instance operations | Existing placement, move и cleanup соблюдают M3; omitted workspaceID остаётся implicit-local, новая кластеризация не добавляется |
| M5.20 | Открыто | Websearch/codemode/reference extensions | Публичные операции и ошибки этих доменов проходят corpus и ограничения M4 |
| M5.21 | Открыто | `/goal` | Регистрация, инструкции, complete и blocked поведение совпадают с M0.59 |
| M5.22 | Открыто | Принять M5 | Все V2 и legacy domain IDs закрыты unchanged corpus, включая реальные доступные плагины; отсутствующий обязательный corpus остаётся блокером |

## M6 — API, CLI и существующие потребители

Вход: M4 и M5. Цель — публичный V2/legacy паритет; experimental M2 API его
не заменяет. При изменении Protocol/Server HttpApi клиент генерируется штатным
`bun run generate` из `packages/client`, generated files вручную не правятся.

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M6.01 | Частично | V2 HTTP schemas/routes | Все M0.38 success/errors/defaults и OpenAPI tuples совпадают, включая config/migration/generate |
| M6.02 | Частично | HTTP auth/CORS/Location | Вся матрица доступа и routing проходит существующим клиентом |
| M6.03 | Частично | SSE/replay/live | Cursor/order/framing/reconnect/backpressure/cancel проходят M0.39 без скрытых retries |
| M6.04 | Открыто | WebSocket/RPC transport | Existing clients проходят M0.40, включая disconnect и pending operations |
| M6.05 | Открыто | Forms API | Existing consumer проходит M0.41 совместно с M4.07 |
| M6.06 | Открыто | Обычный PTY | Create/read/write/resize/exit/cleanup совпадают с M0.42 |
| M6.07 | Открыто | Persistent terminals | Attach/detach/reconnect/restart, retention и exit проходят baseline lifecycle |
| M6.08 | Открыто | LSP | Startup, diagnostics, запросы, cancellation и shutdown проходят через публичные операции |
| M6.09 | Открыто | File watchers | Подписка, изменения, удаления/rename и cleanup совпадают с baseline |
| M6.10 | Открыто | ACP adapter | Existing ACP client проходит handshake/session/prompt/cancel/errors |
| M6.11 | Открыто | Service supervisor | Election/discovery/credentials/channel/update/replacement/stop совпадают с service reference |
| M6.12 | Частично | Полный Rust CLI | Каждая команда/flag/env/default M0.02–30 проходит тот же corpus с эквивалентными outputs/exits; Rust запускает сохранённый TUI. Открыт [RUN09: полное JSON-завершение](rust-m0r1-run-status.md#run09): каждая успешная JSON-ветвь выдаёт step_start/text/step_finish, provider failure — step_start/error; дефект исходного CLI не переносится в target  Также открыт [MODELS06](rust-m0r1-models-status.md#models06): configured standalone всегда выдаёт полный отсортированный каталог после инициализации без private endpoint discovery. |
| M6.13 | Открыто | Web consumer | Существующий Solid app проходит M0.43 на Rust server, включая stream/forms/terminal |
| M6.14 | Частично | TUI consumer/plugins | Production TUI и unchanged TUI plugins проходят запуск/session/render/actions/reconnect/dispose на Rust server |
| M6.15 | Открыто | Desktop consumer | Существующий Electron app проходит startup/server lifecycle/session/terminal/update integration |
| M6.16 | Частично | Promise/Effect client SDK | Публичные clients проходят V2 corpus; runtime dependencies не тянут Core/Server в Client |
| M6.17 | Открыто | Same-process embedded SDK | Existing embedding app проходит router/callbacks/plugin registration/asyncDispose с выбранным native bridge, без скрытой HTTP-подмены |
| M6.18 | Открыто | Workerd runtime | Подготовленный для Workerd артефакт проходит existing entrypoints без локального Bun subprocess; переходный TS host сохраняется до этого gate |
| M6.19 | Открыто | Legacy API lane | Старые client calls M0.35 проходят выделенные адаптеры отдельно от V2 |
| M6.20 | Открыто | Telegram/per-destination proxy | Уведомления, failure и маршрутизация совпадают с M0.60 и network policy |
| M6.21 | Открыто | Остальные integration consumers | Simulation/plugin-browser/util/theme/codemode и обращения console/billing/stats/sites/infra к заменяемым API проверены; сами продукты не переписываются |
| M6.22 | Открыто | Принять M6 | HTTP/SSE/RPC/CLI/UI/SDK/ACP/terminal/legacy обязательный corpus и итоговое ревью проходят на одном согласованном кандидате |

## M7 — пользовательские данные и обратный переход

Вход для реализации после исследования: результаты M0-R4; финальная приёмка
только после M6. Используются копии данных. TS и Rust не пишут одну БД одновременно;
две recovery-копии не запускаются с реальными provider/tool credentials.

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M7.01 | Открыто | Migration manifest/version routing | Каждая поддерживаемая source schema M0.49 имеет target mapping, version и reproducible manifest |
| M7.02 | Открыто | Backup перед миграцией | Остановка старого writer и WAL-consistent backup подтверждены проверкой целостности, оригинал сохранён |
| M7.03 | Открыто | Dry-run validator | Не меняя источник, показывает совместимость/объём/ошибки и отклоняет unknown/corrupt schema |
| M7.04 | Открыто | Sessions/messages/events importer | IDs, relations, order и подтверждённые сообщения совпадают после импорта |
| M7.05 | Открыто | Instructions importer | Blobs/state/entries/epochs и history rendering совпадают |
| M7.06 | Открыто | Plugin state importer | Durable storage/options/связи instance переносятся без потери |
| M7.07 | Открыто | Pending inbox/controls importer | Недоставленные элементы, conflicts/delivery mode и controls сохраняют семантику |
| M7.08 | Открыто | Claims/jobs importer | Recovery markers, attempts и jobs переносятся без двойного выполнения при переключении |
| M7.09 | Открыто | Проверка результата миграции | Публичные запросы TS/Rust к эквивалентным копиям подтверждают весь dataset manifest |
| M7.10 | Открыто | Forward export | Rust выгружает документированный переносимый результат с проверкой полноты |
| M7.11 | Открыто | Reverse export в TS schema | После новых Rust-записей TS читает результат и видит все подтверждённые записи |
| M7.12 | Открыто | Rehearsal миграции и возврата | Backup→dry-run→import→Rust writes→reverse export→TS запуск проходит на versioned datasets; неопределённые внешние эффекты явно учитываются |
| M7.13 | Открыто | Принять M7 | Весь data corpus и failure/rollback cases зелёные; возврат старого backup с потерей новых записей не засчитывается |

## M8 — поставка и переключение

Вход: принятые M6 и M7. До M7 rollout использует только отдельные тестовые данные.
Проверки платформ обязательны по M0.36; настроенный CI не равен выполненному CI.

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M8.01 | Открыто | Platform build matrix | Для каждого OS/arch из M0.36 собраны артефакты и выполнены runtime checks на целевой среде |
| M8.02 | Открыто | Bun host/runtime packaging | Установка получает совместимый Bun и JS assets; запуск не зависит от dev checkout |
| M8.03 | Открыто | Native addons/UI assets packaging | OpenTUI/Electron/native dependencies и retained assets присутствуют и запускаются |
| M8.04 | Открыто | Install | Чистая установка, пути/права/channels и offline installed start проходят delivery corpus |
| M8.05 | Открыто | Update | Обновление бинарника/host/assets согласовано с service lifecycle и schema policy; сбой оставляет рабочий путь возврата |
| M8.06 | Открыто | Uninstall | Сервис и собственные артефакты удаляются, пользовательские данные сохраняются согласно baseline |
| M8.07 | Открыто | Release rollback | Артефакты и данные возвращаются по M7 после новых записей; процедура воспроизводима из установленного пакета |
| M8.08 | Открыто | Performance qualification | Все метрики проходят заранее заданные M0.62 пределы в сравнимом окружении; результаты сохранены |
| M8.09 | Открыто | Полный release regression/CI | Обязательные deterministic, plugin, transport, consumer, migration и platform suites проходят; отдельный live smoke записан. Устранено сохранённое в M4.07.a cleanup-исключение тестового TUI HTTP proxy |
| M8.10 | Открыто | Документация установки/эксплуатации | Описаны запуск, плагины, миграция, возврат, ограничения, диагностика и сохранённый Bun runtime |
| M8.11 | Открыто | Canary | Ограниченный rollout по готовому manifest проходит заранее заданные success/stop критерии и проверку возврата |
| M8.12 | Открыто | Rust default и акт M8 | Все M0–M7 приняты, M8.01–11 закрыты, переключение и rollback подтверждены; статус всего переноса обновлён |
| M8.13 | Открыто | Отдельный PR удаления TS backend | После M8.12 выявлены и удалены только заменённые backend paths; сохраняются UI/Bun и ещё нужные совместимые компоненты; regression пройден |

M8.13 — отдельная завершающая работа исходного плана после переключения.
Акт переключения M8.12 не выдаётся за факт удаления TS backend; завершение всего
перечня работ включает и этот отдельный PR. Публикация/merge выполняются в пределах
полученного разрешения, локальная подготовка PR не означает deployment.

## Что исправлено при перепроверке

1. Единая текущая очередь заменяет противоречивые исторические «следующий M0L»
   и «следующий M0G». Их прежние акты и неуспешные попытки не переписаны.
2. Завершение полного M0 отделено от принятого M1 proof и частичных M2/M3.
3. Для каждого этапа появились отдельные результаты и условия приёмки; reference,
   реализация и финальное сравнение имеют разные задачи.
4. Обязательства embedded/Workerd, legacy plugins/API, данных с новыми записями,
   платформ и доработок форка сохранены. Неизвестные обязательные границы блокируют
   приёмку, а не исчезают после маленького успешного профиля.
5. [Agent collaboration](agent-collaboration.md) и
   [subagent Git workspaces](subagent-git-workspaces.md) остаются отдельными
   возможностями **после переноса**, вне M0–M8. Уже подготовленные документы и
   незавершённые startup-изменения сохраняются.

Startup: исправленные независимые проверки прошли 17/17; канонический Bun check — 35/35. M0.01 принят по акту; неизменённые публичные наблюдения сохранены в архиве. Исторический runtime capture не объявляется повторным запуском исправленного producer.

## Правило запуска goal

При возобновлении goal использовать очередь [Rust-поставок](rust-delivery-plan.md), начиная с M4.07.c2: parsed shell permissions с сохранением pipe/process-group isolation. За один цикл закрывать один проверяемый результат: конечные briefs, Rust-реализация, тот же сценарий на оригинальном OpenCode, независимая проверка, ревью и значимый коммит. После приёмки переходить к следующей открытой задаче с учётом зависимостей. Не расширять текущую задачу новым аудитом; обнаруженные пробелы относить к соответствующим ID. Сохранять текущую работу и совместимость плагинов. В отчёте указывать закрытый ID, проверяемое поведение, проверки, коммит и следующий ID. Полный goal завершать только после приёмки всех обязательных задач M0–M8.
