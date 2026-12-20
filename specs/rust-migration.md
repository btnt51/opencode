# План переноса OpenCode V2 на Rust

**Текущий checkpoint:** [M0.32.r01 source-config scope принят](rust-m0r2-config-profile-reconciliation-status.md):
43 namespace profiles /76 provider paths /27 loading boundaries связаны с точными cases/clauses.
Только Config/default/precedence baseline; runtime/auth/catalog остаются открытыми, M0.32 partial.
M0 30/65; родители43/58/92; CLI matrix968/1/969. Далее — r02 credential discovery; предыдущие checkpoints — история.


**Текущий checkpoint:** приняты [source-профили XAI, ZAI и ZAICodingPlan](rust-m0r2-xai-zai-config-status.md):
три независимых XZ01–06; точные API/options/media selectors/defaults и условные Core stages.
Приняты43профиля из43 source inventory; это не приёмка всего r01/M0.32. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — сверка достаточности всего r01 и его оставшихся границ; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [source-профили TogetherAI, TypeSafeAI и VercelAIGateway](rust-m0r2-together-typesafe-vercel-config-status.md):
три независимых TV01–06; Chat и два отдельных evaluation-контракта, HTTP/auth timing и границы Core.
Приняты40профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [source-профили Replicate, Runway и Stability](rust-m0r2-replicate-runway-stability-config-status.md):
три независимых RS01–06; media Config, точные request types, descriptor routes и границы Core.
Приняты37профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [source-профили OpenCodeZen и OpenRouter](rust-m0r2-zen-openrouter-config-status.md):
два независимых ZR01–06; Zen evaluation-only, OpenRouter Chat/evaluation и отдельные Core configuration stages.
Приняты34профиля из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [source-профили compatible Chat и Responses](rust-m0r2-compatible-config-status.md):
два независимых OC01–06; required base/selected identity, raw versus configured metadata и API-key-only auth.
Приняты32профиля из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [source-профили Moonshot и OpenAI](rust-m0r2-moonshot-openai-config-status.md):
два независимых MO01–06; Moonshot API domains и OpenAI staged defaults/query/media/Core configuration.
Приняты30профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [source-профили MiniMax и Mistral](rust-m0r2-minimax-mistral-config-status.md):
два независимых MM01–06; MiniMax Messages/Chat/Responses domains и Mistral own7 options/protocol.
Приняты28профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [source-профили Groq и Meta](rust-m0r2-groq-meta-config-status.md):
два независимых GM01–06; собственные options/compatibility, Meta API/media/native-tool declarations.
Приняты26профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [source-профили Vertex Chat, Messages и Responses](rust-m0r2-vertex-children-config-status.md):
три независимых VC01–06; eager configure, OAuth-only и собственные protocol/default/Core boundaries.
Приняты24профиля из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [конфигурационные source-профили Google и Google Vertex](rust-m0r2-google-config-status.md):
два независимых результата GG01–06; Google LLM/media defaults и Vertex Express/OAuth/project/location/Core stages.
Приняты21профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [конфигурационные source-профили Fal и Fireworks](rust-m0r2-fal-fireworks-config-status.md):
два независимых результата FF01–06; Fal image/video queue paths и Fireworks compatibility/Settings/Core context.
Приняты19профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [конфигурационные source-профили Deepgram и ElevenLabs](rust-m0r2-deepgram-eleven-config-status.md):
два независимых результата DE01–06; два Deepgram media selectors, Eleven speech и отдельные request-only defaults/auth schemes.
Приняты17профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [конфигурационные source-профили DeepInfra и DeepSeek](rust-m0r2-deep-config-status.md):
два независимых результата DD01–06; DeepInfra /openai normalization, DeepSeek endpoint guard и собственные compatibility patches.
Приняты15профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [конфигурационные source-профили Cloudflare AI Gateway и Workers AI](rust-m0r2-cloudflare-config-status.md):
два независимых результата CF01–06; raw/configured endpoints, Gateway selectors/headers и Workers Core plugin stages.
Приняты13профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [конфигурационные source-профили Cartesia и Cerebras](rust-m0r2-cartesia-cerebras-config-status.md):
два независимых результата CC01–06; speech/LLM границы, Cartesia version/path и Cerebras compatibility/plugin header.
Приняты11профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [конфигурационные source-профили Baseten и BlackForestLabs](rust-m0r2-baseten-bfl-config-status.md):
два независимых результата BBL01–06; LLM/image границы, defaults без GPT5 injection, Config/Settings и endpoint guards.
Приняты9профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [конфигурационные source-профили AssemblyAI и Azure](rust-m0r2-assembly-azure-config-status.md):
два независимых результата AAZ01–06; media/LLM границы, Config/Settings и Azure endpoint/channel predicates.
Приняты7профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** приняты [конфигурационные source-профили Anthropic и Compatible](rust-m0r2-anthropic-config-status.md):
два независимых результата ANT01–06; ключи/auth, Config/Settings, endpoint/identity и Core mappings.
Приняты5профилей из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** принят [конфигурационный source-профиль Mantle](rust-m0r2-mantle-config-status.md):
собственные API/defaults/Settings, Mantle auth и Core/legacy selector. С Alibaba и Converse
приняты3профиля из43; весь r01/M0.32 открыт. M0 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider source inventory; прежние checkpoints ниже — история.


**Текущий checkpoint:** принят [конфигурационный source-профиль Amazon Bedrock](rust-m0r2-bedrock-config-status.md):
Config/Settings, region/auth, Core plugin и legacy/native projections; Mantle не включён.
Вместе с Alibaba это два профиля; весь r01/M0.32 открыт. M0 — 30/65; родители43/58/92; матрица968/1/969.
Далее — следующий provider из source inventory; предыдущие checkpoints ниже — история.


**Текущий checkpoint:** принят [конфигурационный source-контракт Alibaba](rust-m0r2-alibaba-config-coverage-status.md):
семь конечных групп, включая Settings collisions, lazy auth strategy и Core URL templates.
Это один provider-профиль; весь r01/M0.32 открыт. M0 — 30/65; родители — 43/58/92; матрица — 968/1/969.
Далее — конфигурационные профили остальных providers; прежние checkpoints ниже — история.


**Текущий checkpoint:** принята [граница Alibaba Core/settings](rust-m0r2-alibaba-core-settings-status.md):
пять декларативных карточек объединения, package mapping, фильтрации и Settings API.
M0 — 30/65; родители — 43/58/92; матрица — 968/1/969. M0.32 и семейство provider открыты.
Далее — сверка оставшихся конфигурационных классов Alibaba; старые checkpoints ниже — история.


**Текущий checkpoint:** приняты четыре [Alibaba placement/API case](rust-m0r2-alibaba-placement-api-status.md):
missing-location-error, unmapped-region-error, messages-default, responses-default.
Вместе с четырьмя ранее принятыми случаями это восемь конкретных исходов по исходникам (К).
M0 — 30/65; родители — 43 принято /58 частично /92 открыто; матрица — 968/1/969.
M0.32 и семейство provider остаются незавершёнными. Далее — граница Core overlay/settings.
Предыдущие checkpoints ниже сохранены как история.


**Текущий checkpoint:** приняты3 [Alibaba override cases](rust-m0r2-alibaba-config-overrides-status.md):
explicit-base-url,base-url-over-region,workspace-derived-host — отдельныеatomicIDs/Konly.
С ранее принятым default-config это4исхода, не всёM032/r01/providerfamily.
M030/65,parents43/58/92,matrix968/1/969 безизменений. Далее
`M0.32.r01.provider-alibaba.missing-location-error`. Старые checkpoints ниже — история.


**Текущий checkpoint:** принят [Alibaba default-config](rust-m0r2-alibaba-default-config-status.md)
(`M0.32.r01.provider-alibaba.default-config`, ALD-DEFAULT-CHAT, толькоsourceK).
M0.32 частично; M0 **30/65**,193parents **43принято/58частично/92открыто**.
Далее `M0.32.r01.provider-alibaba.explicit-base-url`; r01template/другиеproviders ещё
не приняты. Матрица968/1/969 неизменна. Старые checkpoints/counts ниже — история;
[актуальный акт](rust-m0r2-alibaba-default-config-qualification.json).


**Актуальная проекция после M0.31.r06:** [M0.31 принят](rust-m0r1-provider-media-closeout-status.md),
M0 **30/65**,193родителя **43принято/57частично/93открыты**; далее **M0.32.r01**.
[Единственная актуальная проекция](rust-m0r1-provider-media-closeout-qualification.json).
Матрица968/1/969 неизменна; M0.30 и platforms/M0.36 остаются открытыми. Предыдущие
checkpoints/counts ниже сохранены как история; при исполнении действует эта проекция.


[M0.31.r05 принят](rust-m0r1-provider-media-capabilities-status.md):870canonical IDs/43provider+23media mappings; далее M0.31.r06. M0.31 остаётся partial.

[M0.31.r04 принят](rust-m0r1-provider-loading-boundaries-status.md):270source+4manifest/123sites/27boundary contracts; далее M0.31.r06. M0.31 остаётся partial.

[M0.31.r03 принят](rust-m0r1-ai-subpath-reconciliation-status.md):4manifest entries/196pattern targets/197concrete keys; далее M0.31.r06. M0.31 остаётся partial.

[M0.31.r02 принят](rust-m0r1-media-declaration-reconciliation-status.md):23media declarations/public shapes; далее M0.31.r06. M0.31 остаётся partial.

[M0.31.r01 принят](rust-m0r1-provider-export-reconciliation-status.md):43provider namespace/value-export mappings; далее M0.31.r06. M0.31 остаётся partial.

Актуально после [итоговой приёмки M0.29](rust-m0r1-option-rules-closeout-status.md):
**M0 — 29/65**, осталось36 родительских пунктов. Общие правила CLI приняты:
126 исходных ID,120 остаточных параметров/391 вариант,121 локальное объявление,
6 логических globals и оба профиля; проверки PASS/review CLEAR, новых запусков нет.
Матрица **968 принятых /1 открытая /969** не изменена: открыт platforms/M0.36.
Текущий результат — **M0.31.r06**, итоговая сверка provider/media inventory; [r03 принят](rust-m0r1-combination-reconciliation-status.md); [r02 принят](rust-m0r1-option-reconciliation-status.md); [r01 принят](rust-m0r1-command-reconciliation-status.md). M0.30 и весь M0 открыты;
платформенная полнота M0.30 зависит от M0.36. Прежние акты/counts сохранены как история.

**Действующий порядок пользователя: закончить полностью M0, затем M2, M3, M4.**
[Атомарная детализация оставшихся задач](rust-atomic-plan.md) задаёт конкретные
результаты и условия завершения для всех незавершённых пунктов и будущих этапов.
M1 уже принят; после M4 сохраняются M5–M8. [Активная очередь](rust-delivery-plan.md)
заменяет прежний приоритет инструментов. Текущая задача — M0.31.r06; [r03 принят](rust-m0r1-combination-reconciliation-status.md); [r02 принят](rust-m0r1-option-reconciliation-status.md); [r01 принят](rust-m0r1-command-reconciliation-status.md); [M0.29 принят](rust-m0r1-option-rules-closeout-status.md), M0 —29/65.

[193 задачи](rust-migration-tasks.md):42 принято,58 частично,93 открыты.
Принятые Rust/TUI и M4 результаты сохраняются. Незавершённый M4.07.c2 отложен
на checkpoint9a1844e885; незакоммиченные тесты и контракты не удаляются.
M0 закрывается по всему обязательному reference corpus, затем M2/M3/M4 по полным
критериям этапов. Rust проверяется по установленному эталону Original. Для каждого вопроса сначала
используются документация, закреплённый код, существующие тесты и принятые результаты;
новый Original-запуск нужен только для конкретного пробела.

## Цель

Цель — перенести ядро, сервер и CLI OpenCode на Rust, сохранив существующие UI, данные и JS/TS-плагины. Исходная реализация — ветка `v2-port-base`, в которой доработки форка уже перенесены в V2 Core. Перенос выполняется рядом с работающей версией, с проверкой контрактов до переключения.

## Исходная ветка и подтверждённые изменения

База: `origin/v2-port-base`, commit `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a` (сокращённо `3c50f3a2c0`). Remote refs обновлены через `git fetch origin --prune`. Рабочая ветка — локальная `v2-port-base`, отслеживающая origin. Версия проекта — `2.0.16`, закреплён Bun `1.4.2`; пакеты используют namespace `@opencode/*`.

| Ветка | Назначение | Решение |
| --- | --- | --- |
| `origin/dev` (`e51fc3232e`) | Прежняя база, на которой составлялся первый план | Источник старых контрактов для адаптеров; не база Rust-переноса |
| `origin/codex/port-modifications-from-opencode-to-v2` | Начальный перенос `/goal` | Уже включена в выбранную базу |
| `origin/codex/migrate-basic-linux-sandbox-to-v2` | Linux sandbox в Core | Уже включена |
| `origin/codex/implement-mcp-connectivity-and-sandbox-restrictions` | Provider/MCP networking policy | Уже включена |
| `origin/codex/add-restricted-network-mode-to-v2` | Restricted tool networking | Уже включена |
| `origin/codex/implement-telegram-notification-subsystem-v2` | Telegram в Core | Уже включена |
| `origin/codex/implement-per-destination-proxy-for-telegram` | Прокси для отдельных адресатов | Уже включена |
| `origin/codex/add-v2-goal-registration-and-instructions` | Регистрация и инструкции `/goal` | Уже включена |
| `origin/codex/accept-migration-results-and-update-readme_ru` | Документация приёмки переноса | Уже включена |
| `origin/v2-port-base` (`3c50f3a2c0`) | Объединение переносов PR 12–19 | Основная база |
| `origin/codex/conduct-full-privacy/security-audit-of-opencode-fork` (`b55c602214`) | Добавляет только `SECURITY_PRIVACY_AUDIT.md` поверх базы | Дополнительный источник рисков; функциональных исправлений не содержит |

План составлен 5 ноября 2026 года. При первоначальной проверке были доступны Rust/Cargo `1.85.1`, а Bun не был найден в PATH. Позднее Bun `1.4.2` установлен и использован в проверках, описанных ниже; первоначальная запись не является текущим блокером. Источники baseline: `AGENTS.md`, `README_RU.md`, manifests и исходники выбранной ветки. Статус наличия тестов в документации не означает, что они успешно выполнены в текущем окружении.

## Объём и требования

Текущая контрольная точка, 10 ноября 2026: из 9 крупных этапов принят M1;
M0 остаётся открытым. Внутри M0-R1 закрыт фиксированный reference-профиль
жизненного цикла CLI: 32 сценария, 130 CLI-процессов, 17/17 независимых проверок,
ревью CLEAR. Акт: [lifecycle v1.5](rust-m0r1-lifecycle-v15-qualification.json).
Это проверка поведения исходной версии; паритет Rust CLI ещё не принят.
Незакрытые требования CLI сохранены в [backlog](rust-m0r1-cli-remaining.md).
Текущая очередь теперь определена в [поставках](rust-delivery-plan.md).

Также принят фиксированный reference-профиль plugin CLI v1.4: 36 сценариев,
65 команд плагинов, 17 явных серверных запусков, 66 HTTP-запросов подготовки,
21 Git-репозиторий, 27/27 независимых тестов и ревью CLEAR. Акт:
[rust-m0r1-plugin-v14-qualification.json](rust-m0r1-plugin-v14-qualification.json).
Профиль явно дожидается активации плагинов через публичный API. Холодный старт,
расширенная совместимость плагинов и паритет Rust CLI остаются открытыми.
Первые непройденные попытки сохранены отдельно и не объявлены успешными.
Число принятых крупных этапов остаётся 1 из 9 — M1; полный M0 не закрыт.

Принят фиксированный reference-профиль auth CLI v1.5:88сценариев,93CLI,
86серверных запусков,397HTTP;17/17 независимых тестов и итоговое ревью CLEAR.
Акт: [Auth v1.5](rust-m0r1-auth-v15-qualification.json),
[границы и результаты](rust-m0r1-auth-status.md).
Это reference исходной версии. Другие профили Auth, Rust-паритет и полный M0
остаются открытыми; число принятых крупных этапов остаётся1из9.

Текущий прогресс: реализованы M0 foundation (воспроизводимый Git-инвентарь и
offline Rust CLI), прототип M1a — Rust supervisor с настоящим SDK-backed Bun
host, M1b — ограниченные Rust pipes, model handles и AI stream/cancel,
M1c — явные SDK-host instances с реентрантными RPC callback и Rust-owned KV,
M1d — адаптер legacy custom tools и awaitable dispose,
M1e — execution hooks этих инструментов,
M1f — аварийный lifecycle supervisor/host, M1g — TUI-proof/bootstrap/CI,
M1h — надёжный захват Node-проб в тестовом стенде.
**7 ноября 2026 M1 принят как готовность моста**, по акту
`specs/rust-m1-closure.md`. Полный поведенческий baseline M0 остаётся открытым
и проверяется по мере реализации соответствующих возможностей; полный реестр
обязателен перед переключением продукта.
Host ожидает успешной активации плагинов до ответа open. Готовность моста
не означает готовность Rust Session Core или полного паритета плагинов.
Независимый полный e2e-прогон M0/M1a прошёл: 16 tests. Host typecheck и Rust
fmt/clippy/offline build успешны; финальное review M1a пройдено.
Общий `bun run check` проходит все 35 задач после исправления типизации и
service-графов Core test fixtures. Затронутый runtime-набор: 204 passed,
42 прежних skip, 0 failed. Логи — `logs/bun-check-final.log` и
`logs/bun-check-focused-final.log`; production API не менялся.

На Rust переходят Session Core, сервер, CLI/service supervisor, хранение, конфигурация, встроенные инструменты, разрешения, sandbox, MCP/LSP и нативные model adapters. Сохраняются Telegram/proxy, restricted networking и `/goal`. Веб-интерфейс SolidJS, Electron desktop и Solid/OpenTUI TUI остаются на JS/TS. Rust CLI запускает сохранённый TUI и управляет жизненным циклом процессов.

Bun compatibility host — предлагаемая граница исполнения существующих плагинов, функций и AI SDK-объектов. Его жизнеспособность проверяется до основного переноса. Удаление Bun не входит в критерии готовности. Console, биллинг, Stats, сайты и инфраструктура не переписываются; их обращения к заменяемым API учитываются как интеграции.

| ID | Требование | Критерий |
| --- | --- | --- |
| R1 | Полный инвентарь и Rust Core/Server/CLI при сохранении UI | Каждая публичная возможность baseline имеет владельца и проверку |
| R2 | Сохранение V2 HTTP, SSE, WebSocket и ACP | Existing clients проходят общий публичный corpus; старые API выделены отдельно |
| R3 | Сохранение текущей семантики сессий | Inbox, Steps/Attempts, Instructions, retries и restart recovery проверены |
| R4 | Сохранение данных и проверяемый возврат | Import/backup/validation/reverse export проходят без потери подтверждённых записей |
| R5 | Совместимость JS/TS-плагинов и SDK | Тот же исходный код работает; старое поколение поддерживается дополнительными адаптерами |
| R6 | Сохранение security policy и особенностей форка | Отрицательные проверки, Telegram/proxy и `/goal` проходят |
| R7 | Поэтапная поставка с измеримыми gates | UI/SDK e2e, platform builds, install/update/stop/rollback проходят |
| R8 | Разделение фактов, предложений и результатов | Нереализованные возможности не объявлены проверенными; риски и результаты записаны |

Паритет фиксируется относительно выбранного commit, а новые upstream-изменения учитываются явно. Существующие ограничения не превращаются в обещание более сильных гарантий. Изменения security/recovery-политики сверх baseline рассматриваются отдельно от переписывания.

## Архитектура выбранной базы

| Область | Текущие пути | Значение для переноса |
| --- | --- | --- |
| CLI и сервис | `packages/cli` | Корневой `dev` запускает этот пакет; run/mini/ACP/auth/MCP/plugin/models/stats/session/service/reload/pair/update |
| Ядро | `packages/core` | Sandbox, notification и `/goal` уже здесь |
| Модели и media | `packages/ai` | Протоколы LLM, streaming, generation/media; прежнего `packages/llm` нет |
| API | `packages/schema`, `protocol`, `server` | HTTP, events, RPC, forms, MCP, PTY/persistent PTY, shell, generate, config/migration |
| Сессии | `packages/core/src/session/` | Inbox, execution claims/restart, Instructions state/entries, Steps/Attempts |
| Плагины | `packages/plugin/src/{promise,effect,tui}`, `host.ts` | Расширенный domain API и source loaders |
| SDK | `packages/client`, `packages/sdk` | Promise/Effect, embedded host и Workerd; прежнего `sdk-next` нет |
| UI и средства проверки | `packages/tui`, `app`, `desktop`, `simulation`, `plugin-browser` | Сохраняются; проверяются client/Core dependencies и lifecycle |
| Общие механизмы | `packages/util`, `theme`, `codemode` | Не должны остаться скрытой зависимостью от удаляемого Core |

`packages/opencode`, старый `CONTEXT.md` и старая System Context registry не описывают текущую архитектуру. Их сведения допускаются только в явно обозначенном разделе совместимости со старой версией.

В committed `packages/protocol/openapi.json` подсчитано 136 HTTP operations на 113 paths. `V2_HTTP_API_AUDIT.md` сообщает 139 endpoints: M0 должен согласовать этот снимок, текущий assembled HttpApi, custom transports и реальных потребителей. Число в audit-документе не используется как доказательство полноты. M0C добавляет воспроизводимое сопоставление этих двух закреплённых деклараций: `rust/baseline.http.json`, команда `bun --no-env-file rust/tools/reconcile-http.ts --check`. Отчёт сохраняет расхождения по точным method/path/operation ID; M0D добавляет безопасную проверку реальной сборки fetch-приложения: `bun --no-env-file rust/tools/probe-http-runtime.ts --run`. Проверяются runtime OpenAPI, граница route/auth с unknown-контролем, info и начало event SSE; доменная семантика, websocket upgrades и потребители остаются открытыми.

## Целевая схема

```text
Существующие web / Electron / TUI / SDK
                    │ HTTP / SSE / WebSocket
Rust CLI ────────────┼────────────────── Rust Server
    │ ACP           │                       │
    │               │                 Rust Session Core
    │               │                  │           │
    │               │                SQLite    Tools / MCP / LSP
    │               │                              │
    │               │                        Policy / Sandbox
    │               │
    └─ запуск TUI   └─ public callbacks ───────┐
                                              │
Rust Core ── версионируемый локальный RPC ── Bun compatibility host
                                            plugins / scopes / AI SDK
```

Rust владеет durable-состоянием и Session execution. Bun-host не открывает продуктовую SQLite-БД и не запускает конкурирующий TS SessionRunner. Plugin storage/session/RPC-запросы проходят через контролируемую границу Rust. Одна продуктовая БД имеет одного backend writer.

Предлагается Cargo workspace в `rust/`: `schema`, `core`, `storage`, `ai`, `server`, `cli`, `plugin-bridge`; host — `packages/plugin-host`. Это проектные пути. Сначала достаточно модулей внутри крупных crates; дробление выполняется только по самостоятельным границам зависимостей. Схемы не зависят от сервера, CLI собирает сервисы, UI не получает Rust-internals.

Предлагаемый стек: Tokio, Axum, Serde, rusqlite с выделенным DB executor, HTTP transport, Clap и tracing. Версии, MSRV и features фиксируются в M1 после сборки с доступным toolchain и проверки платформ/лицензий. Управление ресурсами включает сигнал отмены и ожидание остановки задач, как описано в [Tokio graceful shutdown](https://tokio.rs/tokio/topics/shutdown). Кандидаты для transport/storage: [Axum](https://docs.rs/axum/latest/axum/) и [rusqlite](https://docs.rs/rusqlite/latest/rusqlite/struct.Connection.html). Выбор библиотек не доказывает продуктовые гарантии.

## Совместимость плагинов и SDK

Обязательство включает два поколения: текущие плагины V2 и существовавшие ранее публичные JS/TS-плагины. V2 baseline сам по себе не предоставляет старый `@opencode-ai/plugin` API: его поддержка требует дополнительного compatibility adapter/package. Это отдельная обязательная линия работ, а не свойство выбранной ветки.

| Семейство | Что сохраняется | Проверка |
| --- | --- | --- |
| `@opencode/plugin` | Promise setup, синхронные transform editors, async hooks, cleanup | Неизменённый плагин, порядок, reload/dispose, ожидание cleanup |
| `@opencode/plugin/effect` | Effect callbacks, scopes/finalizers и domain interfaces | Замена/удаление освобождает ресурсы и регистрации |
| `@opencode/plugin/host` | Публичные host/source операции | Inventory экспортов и unchanged host integration |
| `@opencode/plugin/tui` | JSX, renderer slots, команды, клавиши | Сохранённый Solid/OpenTUI runtime выполняет тот же плагин |
| Старый `@opencode-ai/plugin`, `./tool`, `./v2/promise`, `./v2/effect`, `./tui` | Публичные hooks, options, BunShell, tools, SDK client и callbacks | Адаптеры и fixtures, зафиксированные по прежней `dev`; не требовать переписывать исходники плагинов |
| `@opencode/sdk` | Promise/Effect embedding, in-memory router, plugin registration, lifecycle | Existing embedding application, asyncDispose, session-selected instances |
| SDK Workerd | Workerd entrypoints и ограничения runtime | Отдельная стратегия поставки и runtime tests до удаления TS host |

M0 раскрывает полный V2 Context: app/location/options, agent/aisdk/command/event, generate, integration/MCP/model/provider, permission/plugin/reference/RPC, session/shell/skill/storage/tool/VCS/websearch/worktree и experimental terminal. Для каждого метода фиксируются side effects, ошибки, ordering, типы и lifecycle. Transform callbacks остаются синхронными; draft/editor и registry values нельзя произвольно заменить JSON patch без проверки семантики.

Проверяются package/local source loading, options, dependency resolution, auth/refresh, workspace/worktree callbacks, пользовательские инструменты, storage scan и plugin RPC. Реальные используемые плагины добавляются в corpus без копирования секретов. Приватные импорты Core не объявляются публичным API; обнаруженный зависимый плагин регистрируется как миграционный блокер.

### Граница Rust и Bun

Функции, AI SDK модели, Streams, AbortSignal и Effect resources остаются в Bun и доступны через ограниченные handles. JS-based provider исполняется в host; Rust получает нормализованный stream. Мост имеет handshake/versioning, framing, request IDs, cancellation, deadlines, backpressure, bounded payloads и кодирование bytes/ошибок/отсутствующих полей. Вывод `console.log` не должен повреждать protocol channel. Transport stdin/stdout либо приватный socket/pipe выбирается в M1.

Host handles привязаны к instance/Location и generation. После перезапуска старые handles недействительны. Выбор plugin instance по Session metadata переносится вместе с cache key, Location, isolation и cleanup. Нельзя незаметно свести разные instance plugins к одному process-global набору.

Нельзя удерживать DB/Session lock, ожидая callback, который обращается к Rust через SDK. Синхронные editors требуют согласованного snapshot и атомарного применения результата. Повтор hooks с побочными эффектами не следует автоматически из конфликта версии. Plugin cleanup/finalizers и закрытие streams должны подтверждаться до выгрузки ресурсов.

Падение host даёт явный operation failure и инвалидирует handles. Политика продолжения связана с baseline restart/retry contract, а не с отдельной бесконечной RPC retry-петлёй. Неопределённые внешние эффекты отмечаются как таковые; exactly-once не обещается. Отдельный процесс не делает произвольный JS-код sandboxed: прямой JS filesystem/network и Rust-mediated операции различаются.

### Embedded SDK и Workerd

Subprocess/network facade не сохраняет автоматически same-process SDK. M1 исследует native bridge для Rust library, JS callbacks и lifecycle существующего embedded host. Workerd не может полагаться на запуск локального Bun subprocess; требуется самостоятельный адаптер/артефакт для этого runtime либо отдельно согласованная поддерживаемая граница.

До закрытия этих gates прежний SDK host сохраняется как явно отмеченный переходный компонент. Полный R1/R5-паритет не заявляется, пока embedded/Workerd-потребители не квалифицированы. Изменение SDK-контракта возможно только отдельным решением, а не скрытой заменой на HTTP client.

## Контракт сессий выбранной ветки

1. `Session.prompt` сначала публикует `session.inbox.enqueued`, проекция сохраняет `session_inbox`; `resume: false` не запускает выполнение. Доставка публикует `session.inbox.delivered`, потребляет pending row и создаёт visible message атомарно. Inbox содержит только недоставленные элементы user/synthetic/compaction/move.
2. Для user/synthetic действует first admission wins: одинаковые ID, Session и type сохраняют первоначальный payload/metadata/delivery, даже если retry прислал другие значения. Повтор работает для pending и уже доставленного ввода. Cross-Session/type конфликтует. Control items имеют собственные правила конфликтов.
3. Pending items можно отменять и менять между queue/steer до доставки. На безопасной границе Step compaction-steers приоритетны до первого move-steer; прочие steers сохраняют порядок. На idle сначала steers, иначе один queue item, после чего пересчитывается continuation.
4. Logical Step и Physical Attempt различаются. Один stream-вызов соответствует Physical Attempt; generic pre-output retries не расходуют новый Step allowance. Переносятся continuation rejection, incomplete stream и overflow-compaction rebuild по исходным правилам. Новый user input сбрасывает allowance, batch steers — один раз.
5. Координатор process-global и Session-ID based, один drain на Session, разные Sessions параллельны. Runner/model/tools/permissions остаются scoped к Location и выбранному instance. Перед durable continuation перечитывается история.
6. Durable execution claim — marker восстановления. Completion/failure/user interruption освобождают claim; shutdown/process death сохраняют. Managed startup восстанавливает claimed top-level Sessions с durable attempt accounting; default limit — 10. Проверяется конкретный момент увеличения счётчика и terminalization, а не только число. Это at-least-once recovery, не fencing, clustering или exactly-once.
7. Известная idle/locally unowned Session при interrupt — no-op; неизвестная Session отклоняется публичным API. Recovery запускается только при установленном условии отсутствия прежнего владельца, а не любым процессом, открывшим БД.
8. Instructions, InstructionDiscovery, state/entries/blobs заменяют прежнюю System Context registry. Runner явно собирает built-ins/discovery/guidance/entries. Новые source keys/hashes и frozen chronological text согласуются с durable events; unavailable source сохраняет прежнее значение.
9. Compaction сдвигает instruction epoch; move сохраняет его и добавляет изменения хронологически; committed revert очищает. Fork принимает новейшие instruction values родителя даже при более раннем cutoff сообщений. Native compaction strategies регистрируются плагинами; Core сохраняет policy/retry/accounting/checkpoint ownership.
10. Replay/live transition не теряет события; порядок aggregate sequences и проекций сохраняется. Restart recovery может повторить внешние эффекты после аварии — проверки и документация отражают этот предел, а не обещают невозможное устранение всех повторов.

Эти правила заменяют предположения первого плана о exact-payload retry, `session_input`, запрете автоматического restart recovery и старой Context registry. Термин «provider turn» не используется для одиночного вызова: текущий контракт различает Step и Attempt.

## Данные и миграция

Rust-разработка использует отдельный data directory. M0 инвентаризирует текущую SQLite-схему, pending inbox, messages/attachments, event sequences, execution claims/attempt counters, instructions state/entries/blobs, jobs/background recovery, plugin storage, credentials, permissions, проекты/workspaces и V1 import paths. Старые таблицы не считаются текущими по памяти о `dev`.

Изучаются оба журнала миграций и TypeScript data transforms. Исторические destructive migrations, включая reset V2 state, не проигрываются заново поверх пользовательских данных. Импорт распознаёт известную схему, отказывает для неизвестной версии и проверяет JSON codecs, индексы, foreign keys, timestamps, пути и числовые границы.

Сначала read-only import согласованного snapshot, затем запись в мигрированную копию. Bun/Rust не пишут в одну продуктовую БД. Plugin-host storage идёт через Rust; отдельные UI-local stores сохраняют свой lifecycle и не смешиваются с Session DB.

Переключение: остановить admission → завершить либо явно остановить работу с корректным состоянием claims → подтвердить остановку прежнего server → согласованная SQLite backup с учётом WAL → dry-run import → валидация → migration manifest → запуск Rust. Старый и новый recovery sweep не запускаются одновременно. Исходная БД остаётся сохранённой.

Проверяются ID/relationships, pending controls, сообщения и нормализованные публичные результаты, event order, plugin state и restart state. Нельзя одновременно восстановить claimed execution на тестовой копии и на продуктовой БД с реальными provider/tool credentials.

До новых Rust-записей возврат использует исходную БД. После новых записей требуется проверенный обратный экспорт в читаемую TS-версией БД. Восстановление старого backup с потерей новых подтверждённых записей не считается успешным rollback. До готовности обратного экспорта rollout ограничен явно отдельными тестовыми данными. Неопределённый внешний side effect нельзя устранить восстановлением SQLite.

## Этапы переноса

Таблица сохраняет исходные результаты и exit gates. Исполняемые задачи каждого
этапа, их статусы и порядок находятся в [подробном плане](rust-migration-tasks.md).

| Этап | Результат | Зависимости | Exit gate |
| --- | --- | --- | --- |
| M0 Контракты baseline | Полный SHA, API/CLI/provider/plugin/platform inventory, corpus, данные и benchmark baseline; отдельный список старых контрактов | Нет | Каждая возможность имеет ID, current/target owner, публичный сценарий и статус; расхождение OpenAPI/audit объяснено |
| M1 Каркас и совместимость | Cargo/toolchain/lock/CI, Bun-host spike, sync transforms, scopes, reentrant SDK, AI SDK stream/cancel, plugin storage/RPC, TUI и legacy adapter proof; embedded/Workerd ADR | Принятый M0 declaration foundation; полный M0 отслеживается отдельно | Неизменённые sample plugins проходят; квалифицированные lifecycle/cancel/crash не зависают; неизвестные границы зарегистрированы как blockers |
| M2 Автономный Rust агент | CLI/server, изолированная SQLite, create/prompt/stream/history/interrupt, один нативный протокол, один JS transform/tool | Полный M0, M1 и M2-specific эталон К/Н | Prompt → stream → безопасный plugin tool → ответ → история после рестарта без TS SessionRunner; deterministic provider и отдельный live smoke |
| M3 Session и recovery parity | Inbox, Steps/Attempts, Instructions, native compaction, claims/restart, pending controls, jobs и выбранные instance plugins | M2 | R3 scenarios и crash recovery с durable limits проходят; документированы пределы at-least-once |
| M4 Инструменты и security | Files/edit/apply_patch/search, shell/background, permissions/forms, sandbox/restricted relay, env, output bounding, snapshot/revert | M3 | Реальное изменение проекта и проверки; fail-closed denial cases и process cleanup проходят |
| M5 AI и расширения | [Claude, OpenAI-совместимые API и OpenRouter](../_bmad-output/specs/epic-6/scope.md), auth, MCP, все V2 domains, legacy plugin adapters, skills/commands, worktrees/workspaces, `/goal` | M3; финальная приёмка после M4 | Корпус текущих и старых плагинов без правок; подтверждены каталог и выбранные подключения |
| M6 API и потребители | Полный V2 HTTP/SSE/RPC/forms, PTY/persistent terminals, LSP/watchers, CLI/ACP/service, web/TUI/desktop, SDK/Workerd, Telegram | M4, M5 | Existing client/UI/SDK e2e и terminal lifecycle проходят; compatibility lane старых API квалифицирован |
| M7 Пользовательские данные | Import/export, backup/dry-run, schema versions, claims/jobs migration и обратный экспорт | Read-only исследование форматов данных; приёмка после M6 | Миграция и возврат после новых записей сохраняют подтверждённые данные |
| M8 Релиз и переключение | Platform artifacts, Bun runtime/host, native addons, install/update/uninstall, canary, performance и docs | M6, M7 | Полный обязательный набор зелёный, rollback отрепетирован; Rust default, удаление TS backend отдельным PR |

**Уточнение последовательности от 7 ноября 2026:** M1 feasibility/readiness
опирается на принятый declaration foundation M0 и независимые proof-прогоны.
Полный M0 является текущим этапом. После его приёмки последовательно закрываются
M2, M3, M4. Прежнее разрешение разрабатывать возможности до полного M0 заменено
последним указанием пользователя. Полный scope сохранён. Paired comparison — сопоставление соответствующих случаев
Rust с установленным эталоном; это не требование нового прогона Original для каждого изменения.

## Матрица паритета

Все строки имеют статус «запланировано», а не «проверено». M0 раскрывает их до операций, fixtures и владельцев.

| Область | Current owner → target owner | Этап | Свидетельство |
| --- | --- | --- | --- |
| V2 HTTP/config/forms/generate | Protocol/Server → Rust Server | M6 | Operations, schemas/errors, auth/CORS, Location routing |
| SSE/replay/RPC | Core/Server/Plugin → Rust + host operations | M3, M6 | Cursor/order, replay/live, disconnect/backpressure |
| Inbox/Steps/restart | Core Session → Rust Core | M3 | First admission, controls, attempts/claims, restart budget |
| Instructions/compaction | Core + plugins → Rust + host strategies | M3 | Blobs/state/entries, fork/move/revert/overflow |
| SQLite/import/jobs/storage | Core → Rust Storage | M7 | Snapshot, journals, pending work, reverse export |
| V2 Promise/Effect/host | Plugin/Core → Bun host + bridge | M1, M5 | Sync editors, scopes, cleanup, runtime callbacks |
| Старое поколение plugins/API | Прежняя dev → дополнительные adapters | M1, M5, M6 | Unchanged старые packages и client calls; не baseline V2 |
| TUI plugins | Plugin/TUI → сохранённый TUI | M1, M6 | JSX/commands/keybindings и lifecycle |
| AI/provider/media | AI/Core/Plugin → Rust AI + Bun SDK adapter | M5 | Выбранные протоколы, continuation metadata, tools, usage/cache и полный API плагинов |
| Tools и policy | Core → Rust Core | M4 | Files/processes, symlinks, deny/env/network |
| MCP/LSP/websearch/codemode | Core/Plugin → Rust adapters + host | M5, M6 | Transports, cancellation, diagnostics, public runtime behavior |
| PTY/persistent PTY/shell | Core/Server → Rust services | M6 | Read/write/resize/attach/restart/exit, separate policy boundary |
| Worktrees/workspaces/instances | Core/SDK → Rust + compatible callbacks | M5, M6 | Instance selection, placement, move and cleanup |
| CLI/service/ACP | CLI → Rust CLI | M6 | Команды, flags, exit codes, daemon election, ACP client |
| UI/SDK/Workerd | App/Desktop/TUI/SDK → UI + native/runtime adapters | M6 | Existing UI e2e, embedding/dispose, runtime qualification |
| Fork features | Core → Rust + compatible notification plugin | M4–M6 | `/goal`, Telegram, per-destination proxy, restricted networking |
| Поставка | CLI/Script/Desktop → Rust build + JS/Electron assets | M8 | Install/update/offline installed start/native addons/platform CI |

## Проверки и измерения

Для анализа Original действует [политика источников и точечных запусков](rust-original-evidence-policy.md). Контракт извлекается из документации, закреплённых исходников, существующих тестов и принятых результатов. Новые Original-запуски закрывают только оставшиеся неизвестные или противоречия; измеряемые эффекты требуют подходящих фактических наблюдений.

Публичный corpus выполняется на Rust с отдельными данными и сравнивается с установленным эталоном Original. Полный повтор Original corpus при каждом изменении не требуется. Нормализуются только заранее разрешённые unstable IDs/timestamps/chunk boundaries. Порядок событий, поля, ошибки и число Physical Attempts не скрываются. Используются существующие simulation/provider fixtures там, где их можно предъявить через публичный transport; tester не получает доступ к production internals.

Обязательные сценарии:

- Retry: A/S/user с новым text/metadata/delivery сохраняет первоначальный ввод; A в другой Session/type конфликтует. Pending cancel/update и compaction/move controls проверяются отдельно.
- Restart: до/после admission/delivery commit, перед/после claim, при server shutdown/SIGKILL, provider stream, background job и падении host. Проверяется восстановление, attempts budget и terminal state; допускаемые baseline повторные внешние эффекты явно учитываются.
- Steps/Instructions: pre-output retry не расходует новый Step, continuation/overflow, instruction deltas/unavailable, compaction/move/revert/fork и plugin strategies.
- Plugins: все семейства и domains, sync editors, hook ordering, async cleanup, scope disposal, storage/RPC, reentrant SDK и session-selected instances; legacy aliases/adapters проверяются отдельно.
- Transports: JSON errors/status/defaults, auth/CORS/Location, SSE/replay/Unicode/frames, PTY/persistent PTY, forms, RPC, ACP, cancellation/backpressure. Reconnect соответствует конкретному клиенту; не вводится скрытый request retry.
- Данные: реальные версии схем, import старых сессий, неизвестная/повреждённая схема, plugins/jobs/instructions, WAL backup и rollback с новыми записями.
- UI/SDK: существующий TUI/web/Electron, terminal attach, plugin rendering, daemon restart, Promise/Effect embedding и Workerd qualification.

Детерминированный provider endpoint используется для обязательной приёмки. Живые model smoke tests запускаются отдельно и требуют фактического доступа к провайдеру; отсутствие доступа не объявляется успехом. `/goal` проверяется на complete и sandbox-blocked fixtures: это instruction-driven сценарий, не доказательство общего бесконечного scheduler.

По выбору пользователя живые проверки выполняются на бесплатных моделях OpenCode
Zen. Профиль `rust/e2e/zen-live-smoke.ts --model <id>` сверяет свежий каталог,
проверяет нулевые цены, использует синтетические данные и не включает платный
fallback. Native SDK использует предусмотренный провайдером анонимный доступ;
профиль `--rotate` чередует до шести бесплатных моделей при модельной квоте или
квоте с неизвестной областью действия. Общая квота, отказ авторизации или
free-tier доступа останавливают запуск. Лимит — восемь последовательных SDK
вызовов и шесть минут; все три проверки должны пройти на одной модели.
Первый прогон 2026-11-05 до добавления ротации:
один запрос к `big-pickle`, результат `QuotaExceeded`; остальные проверки
заблокированы. Отчёт — `logs/zen-live-report.json`. Это не квалификация M1b или
Rust model handles.

Повторный прогон с `--rotate` 2026-11-05 сделал три SDK-вызова: `beam-free` и
`big-pickle` вернули `QuotaExceeded` (HTTP 429, неизвестная область квоты), после
каждого профиль перешёл дальше. `crouton-alpha-free` вернул `Authentication`
(HTTP 403), запуск остановлен. Ни одна модель не квалифицирована; tool/cancel
не проверены. Отчёт — `logs/zen-live-rotation-report.json`.

По последующему выбору пользователя подготовлен профиль OpenRouter:
`bun rust/e2e/openrouter-live-smoke.ts --plan` выбирает самую дешёвую платную
текстовую модель с tools/tool_choice по сумме цен входа и выхода из свежего
каталога, `--run` использует OPENROUTER_API_KEY из окружения. Режим plan
2026-11-05 выбрал `mistralai/mistral-nemo`: $0.029/$0.03 за миллион токенов
входа/выхода, ноль inference-вызовов; `logs/openrouter-live-plan.json`.
Цены маршрута ограничены каталогом, fallback отключён. Credentialed stream,
tool/cancel и Rust model handles этим предварительным выбором не проверены.
Последующий credentialed native-SDK прогон успешно проверил stream/tool/cancel
на `mistralai/mistral-nemo` за три вызова; `logs/openrouter-live-report.json`.
Это baseline провайдера, отдельно от Rust-mediated M1b qualification.

M1b live qualification выполнена через настоящий Rust supervisor и Bun-host:
stream/tool/cancel на `mistralai/mistral-nemo` прошли за три вызова. Model handle
освобождён, SDK закрыт, child exit0; ключ не найден в захваченных выводах,
stderr wrapper пуст. Отчёт — `logs/m1b-openrouter-live-report.json`; рецепт
прогона — `logs/m1b-openrouter-live.ts`. Это проверка ограниченного model bridge,
а не Rust Session Core или полный M1/plugin parity.

Финальный независимый Python corpus M0/M1a/M1b: 39 tests, 0 failures
(`logs/m1b-e2e-final.log`). Проверены real SSE/text/tools, cancel/reuse/EOF,
Promise/Effect, settings boundaries, frame/cumulative limits и slow readers,
реальный synthetic credential scrub/opt-in. Усиленный near-boundary/env набор
также прошёл отдельно (`logs/m1b-e2e-focused.log`). Host typecheck, Rust
fmt/clippy/build/test и общий `bun run check` (35/35) успешны. M1b закрывает
этот ограниченный model bridge; общий domain/runtime parity,
legacy/embedded/Workerd и Session Core остаются открытыми.

M1c расширяет мост: обычный Promise/Effect-плагин может из своего RPC callback
ожидать SDK-операции и обратиться к сервису `opencode.bridge.state`, состояние
и ревизии которого принадлежат Rust. Явные `instance.open/reload/dispose`
изолируют SDK contexts/registrations; reload меняет handle и сохраняет KV,
dispose удаляет его. JS module globals не изолируются. Это временный KV моста,
а не durable PluginStorage или Rust Session Core.

M1c сохраняет FIFO старых default-host запросов и ошибок, включая пакетные
open/RPC/close и EOF. Обратные ответы обслуживаются во время setup/RPC/cleanup.
Новые explicit-instance операции имеют busy-on-contention, отмену и deadline;
close/EOF дожидаются уже начатых lifecycle-операций. Конструктор ограничен 60s,
cleanup — отдельными 5s; отслеживаются поздние завершения и ресурсы. Контракт:
`specs/rust-m1c-public-contract.md`; общий admission:
`specs/rust-m1c-admission.md`. Rust использует закреплённый serde_json 1.0.145
и lockfile; после первоначальной загрузки зависимостей проверки идут offline.

M1c финальная квалификация: 60 tests, 0 failures на неизменном финальном
бинарнике (39 прежних M0/M1a/M1b + 21 новых callback/lifecycle, отдельные
процессы). Отчёт — `logs/m1c-e2e-report.json`; полный состав и фактические
логи групп перечислены в нём. Проверены настоящие Promise/Effect callbacks,
Rust KV/revisions, reload retention, cleanup/finalizers, constructor timeout
60s с отсутствием поздней активации, изоляция здорового instance, некооперативные
обработчики, concurrent close/EOF и границы очереди. Host typecheck, Rust
fmt/check/clippy/test/build и root `bun run check` 35/35 проходят.
Model-path регресс OpenRouter: три успешных stream/tool/cancel вызова,
`logs/m1c-openrouter-live-report.json`; он предшествовал только финальному
исправлению игнорирования пустых строк, проверенному финальными offline suites.
На этапе M1c оставшиеся M1 gates не объявлялись закрытыми; текущий итог указан в акте M1.

M1d добавляет явный `mode: "legacy"` для default host и отдельных instances.
Локальный пакет `@opencode-ai/plugin` сохраняет API custom tools с Zod 4.1.8;
адаптер регистрирует их в настоящем V2 tool registry и предоставляет RPC
`opencode.bridge.legacyTools`. Проверяются аргументы, metadata, отмена,
reload и ожидаемый dispose, включая ошибки активации и очистки. Публичные
имена инструментов сохраняются без нормализации. Фикстуры используют обычное
локальное разрешение пакетов; публикация и установка адаптера ещё не выполнены.
Before/after hooks, старые client/auth/shell API, attachments и permission asks
остаются за рамками этого этапа. Это ограниченный legacy proof, а не полная
совместимость плагинов или перенос Session Core.

Квалификация M1d: 86 passed, 0 failures (60 прежних + 26 legacy), фактические
логи перечислены в `logs/m1d-e2e-report.json`. После усиления проверки порядка
close отдельно повторён затронутый тест: 1 passed. Неизменённый sample plugin
проходит typecheck через обычное разрешение пакетов; host/package typechecks,
Rust fmt/check/clippy/test/release offline и общий `bun run check` 35/35 успешны.
Финальное review затронутых проверок пройдено. Вызовов провайдера не было.

M1e расширяет адаптер hooks `tool.execute.before` и `tool.execute.after` для
собственных legacy tools. Вызовы последовательны в порядке фабрик; hook-only
плагины поддерживаются. Сохранена особенность старого caller: замена
`output.args` видна следующим before-hooks, но executor и after-input удерживают
исходный объект. Zod defaults/stripping применяются только к аргументам executor.
After-hooks изменяют content/title/metadata; некорректный промежуточный результат
останавливает цепочку. Отмена ожидающего hook запрещает запуск следующих стадий.
Контракт — `specs/rust-m1e-tester-brief.md`. Глобальные Session hooks, встроенные
инструменты и старый server-bound client API этим этапом не квалифицируются.

Финальная квалификация M1e: 110 passed (86 прежних + 24 новых), 0 failures на
исправленном хосте. Отчёт и ссылки на фактические логи —
`logs/m1e-e2e-report.json`. Исправлена передача отмены внутрь pending legacy hook:
раньше отменялся внешний RPC-ответ, но могла запускаться следующая стадия.
Сохранены свежие регистрации после reload и повторное использование instance.
Host/package/sample typechecks, formatter/lint, Rust offline checks/build и
общий Bun check 35/35 прошли; финальное review замечаний не оставило.
Новых зависимостей и вызовов провайдера нет.

M1f квалифицирует аварийный надзор: падение прямого host, повреждённые кадры,
заблокированные pipes и Linux SIGINT/SIGTERM/SIGKILL родителя. Штатный close/EOF
сохраняет долгие constructors и ожидаемый dispose. Полный финальный набор:
124 passed, 0 failures (110 прежних + 14 новых),
`logs/m1f-e2e-report.json`; affected review пройдено. Произвольные потомки
плагинов и forced-death на других ОС не квалифицированы. Native embedding и
Workerd решения записаны в `specs/rust-runtime-adr.md`, TS hosts сохраняются.

M1g/M1h: неизменённый корректный TUI-плагин прошёл два размера, F6, palette и
ожидаемую очистку; bootstrap — пять тестов. Исправлен только test harness для
захвата Node stdout/stderr: исходные graph-пробы и все assertions сохранены.
Шесть capture-тестов и все 69 прежних TUI-тестов проходят, как и 35 canonical
задач. CI закреплён и проверен локально; удалённый запуск не заявляется.
Отчёты — `logs/m1g-report.json`, `logs/m1h-report.json`.

M0B: traceability-реестр содержит 954 поверхности и 4,779 явно незакрытых полей,
ноль квалифицированных строк и `enumeration_complete: false`. Семь публичных
CLI-тестов прошли. Реальные трёхсэмпловые CLI/SDK/bridge startup-измерения
проверены независимо; это не Session benchmark и не обещание ускорения.
`logs/m0b-report.json` фиксирует границы и незавершённость полного M0.

M0E принят 9 ноября как частичный R3-корпус admission: десять сценариев,
34 условия на закреплённой V2-базе; независимый набор прошёл 9/9 за 1168 с.
Сопоставлены 20 поддержанных Rust-условий, ещё 14 явно отмечены как неподдержанные.
Проверены реальные SDK/CLI/HTTP, provenance, атомарная публикация и аварийная очистка.
C10 квалифицирует отдельно объявленный профиль хранения событий. Полный M0,
широкий паритет API и performance остаются открытыми; целые домены реестра
автоматически не квалифицируются. [Акт и точные артефакты](rust-m0e-closure.md),
[состояние](rust-m0e-status.md), [публичный контракт](rust-m0e-public-contract.md).

M0F принят 9 ноября как эталонный корпус Instructions выбранного профиля:
семь сценариев, 29 подтверждённых условий и одно обязательное UNPROVEN.
Независимый набор прошёл 8/8 за 332 с; review CLEAR, Bun check 35/35.
Это эталон закреплённой TypeScript-базы, а не нативная реализация Instructions
и не закрытие полного M0/M3. [Акт и артефакты](rust-m0f-closure.md),
[состояние](rust-m0f-status.md), [контракт](rust-m0f-public-contract.md).

Дополнение M0F v1.3 принято 9 ноября: недоступность проектных инструкций
и восстановление того же сообщения подтверждены с полным provenance.
30/30 условий, независимые9/9, review CLEAR. Исторический результат v1.2
сохранён; полный M0 остаётся открыт. [Акт v1.3](rust-m0f-runner-closure.md).

M0H связывает 348 принятых наблюдений с реестром: 282 связаны, 66 явно
не сопоставлены; затронуты 120 из 954 возможностей. Статусы и 4779 открытых
записей реестра сохранены. Индекс прошёл независимые 5/5 и review CLEAR;
это сверка доказательств, а не закрытие M0. [Границы и проверки](rust-m0h-status.md).

Текущий профиль M0I устраняет шесть пропусков извлечения и десять отсутствующих
эффективных идентификаторов HTTP. Все 136 операций сопоставлены точно; 954 ID
возможностей сохранены. Осталось 4773 незакрытых записи; индекс содержит
314 связанных и 34 несопоставленных наблюдения (136 возможностей).
Независимые проверки 21/21, свежие Cargo-тесты 36/36 и Bun check 35/35 прошли.
Исторические цифры M0H сохранены. Полный M0 открыт. [Профиль и доказательства](rust-m0i-status.md).

M0J добавляет инвентарь 43 экспортов провайдеров и 23 медиа-протоколов
(6 синхронных, 8 потоковых, 9 очередных) с 38 явно динамическими полями.
Проверены закреплённые Git-ссылки и независимость от локальной подмены исходников;
независимые тесты 8/8 и Bun check 35/35 прошли. Это декларации, без квалификации
поведения моделей. Реестр 954/4773 сохранён. Далее в M0 — CLI flags/errors.
[Границы и проверки M0J](rust-m0j-status.md).

M0K раскрывает 45 узлов CLI, 121 локальный параметр и глобальный print-logs;
сохранены 44 упорядоченные связи, aliases, явные defaults и ограничения.
Значения из help не считаются defaults парсера. Независимые проверки 9/9,
strict/lint и Bun check 35/35 прошли; прежние девять файлов сохранены.
Это декларации: далее немедленно M0L — help и ошибки неизменённого CLI
в проверенной изоляции. Полный M0 открыт. [Профиль и доказательства](rust-m0k-status.md).

### Security parity

Permissions и sandbox независимы: пользовательское Allow не отменяет deny policy. При запрошенной недоступной изоляции shell и local MCP отклоняются, включая missing/unusable bubblewrap; silent fallback запрещён.

Restricted networking сохраняет broker/HTTP CONNECT, host/port policy, DNS pinning, запрет обхода через неожиданный endpoint и ограничения in-process network tools. Local MCP baseline допускает `none`/`full`, но не заявляет restricted mode для child MCP. Provider и remote MCP имеют отдельный trusted network path. Safe env, proxy filtering и per-destination Telegram proxy проверяются независимо.

PTY, formatter, LSP, backend networking и raw JS plugin API не объявляются покрытыми subprocess sandbox. M0 фиксирует текущие границы и зависимости bubblewrap/Python. Улучшение общей egress policy — отдельное решение: security audit в соседней ветке описывает ограничения и автоматические network calls, но не устраняет их. Перенос не должен выдавать эти существующие ограничения за уже исправленные.

### Команды будущей приёмки

Rust из `rust/`: `cargo fmt --all -- --check`, `cargo check --workspace --all-targets --locked --offline`, `cargo clippy --workspace --all-targets --locked --offline -- -D warnings`, `cargo test --workspace --locked --offline`, release build. M0 начинался как std-only foundation; M1c закрепил serde_json1.0.145 и lockfile. Rust checks/build и Cargo test успешны (0 unit tests); поведенческие проверки находятся в независимых e2e-наборах. Host отдельно проходит typecheck из `rust/bridge-host`; root Bun check проходит 35 задач. M1 bridge readiness принято, полный M0 scenarios/benchmarks остаётся открытым до финального переключения.

Для V2 canonical lint/typecheck — `bun run check` из корня. Тесты запускаются из package directories: Core — через `bun run test` (его wrapper создаёт изолированную среду и фильтрует секреты), CLI/AI/Client/Plugin/SDK/TUI/Simulation — через соответствующие package scripts. Для App — `bun run test` и `bun run test:e2e`. Focused typecheck выполняется из пакетов; прямой `tsc` не используется. Требуемый Bun — `1.4.2`; он доступен по `/home/btnt51/.bun/bin/bun`. Зависимости установлены по frozen lockfile. Общий check и runtime-проверки восьми исправленных Core test files выполнены успешно; это не полный runtime-набор монорепозитория.

После изменения HttpApi: `bun run generate` и `bun run check:generated` из `packages/client`. Текущие generated directories — `src/promise/generated`, `src/effect/generated` и `src/effect/api`; ручное редактирование запрещено. Старый build script legacy SDK из первого плана к этой ветке неприменим. В M0 регистрируются все обязательные suites и их prereqs; M8 выполняет полный набор.

Измеряются startup, RSS/CPU с учётом всех Bun-процессов, DB/history, parallel Sessions, first meaningful event без provider latency, RPC/plugin overhead и recovery time. Численные пределы фиксируются после baseline до M2. Повышение скорости и снижение памяти не объявляются без измерений.

## Схемы и поставка

До паритета существующий Protocol/assembled HttpApi остаётся источником wire-контрактов. Rust сверяется с экспортированным IR/fixtures; OpenAPI дополняется codec/stream/custom transport cases. Перенос schema authority на Rust — отдельный этап решения после совместимости; не меняются одновременно backend, wire shape и генератор клиентов.

Linux — первая среда, поскольку sandbox основан на bubblewrap. Полная OS/arch/libc-матрица фиксируется по V2 CLI/Desktop artifacts в M0. Для macOS/Windows проверяются реальные исходные возможности, а Linux-изоляция не обещается автоматически. Пакет включает Rust binaries, host/runtime, TUI/assets и native dependencies. Проверяются opencode/opencode2 entrypoints, service election, artifact verification, install/update/uninstall и offline start установленных компонентов.

Rollout: отдельные тестовые данные → developer opt-in → canary на согласованных копиях → репетиция миграции/возврата → контролируемые пользовательские данные → Rust default. В одном data profile один backend writer/recovery owner. Активная Session не переключается между backend. TS Core удаляется отдельным PR после устранения runtime-зависимостей в UI, host, SDK и Workerd либо отдельно согласованного изменения объёма.

## Решения до реализации

| Решение | Срок |
| --- | --- |
| Полный API/CLI/plugin/platform inventory и согласование 136 operations с audit | M0 |
| Обязательный корпус плагинов для Linux ARM64 | M0. Закреплены AFT, Magic Context и Direnv. Квалификация хостов открыта. [Версии и исходные тесты](rust-epic1-unchanged-plugin-corpus.json) |
| Транспорт Rust/Bun, snapshots/editors/handles, reentry и lifecycle | M1 proof принят; расширенные runtime-контракты M3/M5/M6 |
| Native embedded bridge и поддерживаемая Workerd архитектура | M1 ADR выбран; квалификация прототипов до M6, TS hosts сохраняются |
| MSRV, версии dependencies, runtime distribution и binary naming | M1 prototype pins/naming приняты; installable distribution и платформы M8 |
| Exact import/reverse-export формат для выбранной V2 схемы | Дизайн по baseline данных; проверка M7 |
| Автоматические network calls и ограничения security audit | Классификация M0; изменения политики отдельным решением |

Срок оценивается по фактическому темпу завершённых Rust-поставок и их сравнению с baseline; число reference-профилей не заменяет скорость реализации. M2 — первый автономный результат, M8 — полная поставка с сохранёнными контрактами.

## Организация работы и первый пакет задач

Каждый этап получает два versioned briefs с requirement IDs, implementation owner, независимый public tester contract и review. Tester начинает со своего плана, получает свежий контекст и не читает production source; общий workspace не объявляется строгой изоляцией. Implementer владеет production, tester — выделенными `tests/`/`e2e/`. Одновременно работают не более двух subagents. Conventional commits и короткие ветки без `/` сохраняются.

Ветка `rust-foundation` создана от исторической базы `v2-port-base@3c50f3a2c0`. 2026-11-23 локальная `v2-port-base` обновлена до merge с OpenCode 2.3.1. Релиз закреплён на `c769de83007e3584b5b395176c9fcde2d3231e88`, локальная база форка на `1b0595e64213f3412ab537805952322dbceaf564`. Следующее обновление локальной базы сделано до OpenCode 2.3.2, upstream `c0ad18b402eb2827fc1ee71c171b1177b3fc02d1`, база форка `ec718a9f9ea590753fd6c88721eff165a9c8a7b7`. Старые акты и инструменты сохраняют привязку к исходной версии. Указание `v2` как default в branch AGENTS не означает существование такого remote ref: при выборе базы `origin/v2` отсутствовал, а выбранная пользователем база имеет приоритет.

2026-11-07: приняты M2A — автономный Rust JSONL-агент с изолированной SQLite, native provider HTTP/SSE и безопасным JS echo через существующий мост, без TS SessionRunner — и M2B, экспериментальный HTTP/SSE-адаптер с локальной токен-авторизацией. M2B прошёл 23 публичных HTTP e2e и 162 регрессионных проверки (129 моста/bootstrap и 33 JSONL). Подробности и ограничения: [M2A](rust-m2a-status.md), [M2B](rust-m2b-status.md). `/experimental/m2` пока не реализует существующий V2 wire-контракт. 2026-11-08 принят [M2C](rust-m2c-status.md): реальный OpenRouter через Rust прошёл поток текста, JS echo с продолжением и прерывание (четыре запроса на `mistralai/mistral-nemo`). Следующие обязательства — оставшийся baseline M0 и паритет V2 API; по новому порядку M2 требует собственного paired corpus, полный M0 — перед переключением. Фактические проверки, открытые обязательства и ограничения фиксируются по каждому этапу; уменьшение паритета не считается завершением.

M2E расширяет экспериментальный Rust inbox командами `session.enqueue` и `session.inbox.cancel`: admit-only во время исполнения, долговечный FIFO, отмена pending и ограничение объёма. `resume` пока доставляет один элемент; автоматический drain, steering, параллельные сессии, полный M0 и V2 wire-паритет остаются открытыми. Контракт и фактические проверки: [M2E](rust-m2e-status.md).

M2F добавляет явный автоматический drain одной Rust-сессии с бюджетом до 32 доставок: успешное завершение запускает следующий FIFO-элемент без нового запроса. Ошибка, interruption, history limit и shutdown прекращают drain; намерение не сохраняется для автозапуска после рестарта. Одноэлементный `resume` сохраняется. Steering и параллельность остаются открытыми. [Контракт M2F](rust-m2f-tester-brief.md).

M2G добавляет пользовательский steering в Rust: `session.steer`, изменение delivery pending-элемента и listing с режимами. Steer-порции атомарно продвигаются только после завершённого шага и полной tool-пары, сбрасывая допуск шагов, но не физические счётчики. Начальная доставка входит в лимит32 продвижений одного исполнения. Полная V2 семантика controls/compaction/move и параллельность остаются открытыми. [Контракт M2G](rust-m2g-tester-brief.md).

M2H добавляет opt-in параллельное выполнение разных Rust-сессий через `--max-active-sessions N` (1–8, по умолчанию 1). Лимит учитывает резервирование сессии между элементами drain; история, бюджеты и прерывание принадлежат отдельной сессии. Общий JS-мост сохраняет последовательные вызовы плагинов. Полный V2 wire-паритет, joining одной сессии и coalesced wake остаются открытыми. [Результаты и ограничения M2H](rust-m2h-status.md).

M3A переносит durable claims и управляемое восстановление после рестарта: незавершённый root, контрольные точки шагов и полный прогресс принадлежащего сессии drain сохраняются вместе с лимитами. Режим `--restart-recovery managed` включается явно; по умолчанию автоматического восстановления нет. Экспериментальный этап прошёл 24 новых и 115 регрессионных проверок, Rust/Bun checks и итоговое ревью. Полный M3 остаётся открытым: [результаты и ограничения M3A](rust-m3a-status.md).

M3B переносит логические Steps и повторы до начала ответа с сохранением номера Step, бюджетов и времени следующей попытки при рестарте. Режим `--step-accounting logical` включается явно. Реализованы полная классификация доступных нативному HTTP/stream ошибок и запрет инструментов на последнем разрешённом Step. Прошли 38 новых и 139 регрессионных тестов, Rust/Bun checks и итоговое ревью: [результаты и ограничения M3B](rust-m3b-status.md).

M3C принят 8 ноября 2026 в рамках экспериментального контракта: объединение запусков одной Session и coalesced wake с сохранением владения во время очистки и завершения, очередью ожидания ёмкости и совместимостью старых профилей. На одной зафиксированной сборке прошли все 364 Python-теста, 16 Rust callback-тестов, Rust/Bun checks и 8 TUI/Node-проверок; итоговое независимое review пройдено. Полный M3 остаётся открытым: [текущее состояние](rust-m3c-status.md). [Публичный контракт v1.2](rust-m3c-public-contract.md), [задание реализации](rust-m3c-implementation-brief.md), [задание тестирования](rust-m3c-tester-brief.md).

M3D принят 9 ноября 2026 в заявленном экспериментальном объёме: общий
Rust run_step, продолжение ответа внутри логического Step, долговечные
контрольные точки и V2 session.retry выбранного instance/Location. На текущей
сборке c976 прошли222 регрессионных проверки,129 моста/bootstrap,9 отмены,
36 Rust-тестов,8 сохранённых TUI/Node-тестов,fmt/Clippy иBun35; итоговое
ревью CLEAR. Старые неуспешные прогоны4ff остаются непринятыми.
[Акт M3D](rust-m3d-closure.md), [публичный контракт](rust-m3d-public-contract.md),
[текущее состояние и ограничения](rust-m3d-status.md). Полный M3, NI07, реальные
стратегии compaction, остальные transports/controls/jobs/plugin domains и
паритет существующего V2 API остаются открытыми. TUI/Node-проверки не доказывают
паритет потребителей с нативным Rust HTTP API.

M0G принят 9 ноября 2026 как воспроизводимый baseline исполнения исходной V2:
обычное завершение и reopen, повтор после503, реальный SIGKILL владельца SDK и
автоматическое восстановление. Полный независимый набор прошёл11/11 тестов,
корпус —10/10 проверок; итоговое ревью принято в заявленном профиле.
[Акт M0G](rust-m0g-closure.md), [оставшиеся требования M0](rust-m0-closure-ledger.md).
Полный M0 и M2/M3 остаются открытыми; следующий обязательный пробел baseline —
интеграция недоступных Instructions с полной проверкой происхождения исходников.

M0L принят для выбранных 28 сценариев исходного CLI: стенд 8/8,
семантические проверки 11/11 без пропусков, обе фазы прошли итоговое ревью CLEAR.
Квалификация привязана к исходному наблюдению и независимым ожиданиям. Полный CLI,
Rust counterpart и полный M0 остаются открытыми; дальнейшая работа остаётся в M0.
[Состояние M0L](rust-m0l-status.md), [акт фазы 2](rust-m0l-phase2-qualification.json).

The accepted M0-R1 CLI reference checkpoint completes the help corpus for45canonical commands
and the update alias, accounting for121local parameters. Combined reference
coverage is46help/44invalid; independent13/13 and canonical Bun35/35 pass. Final
review CLEAR accepts this scoped checkpoint. This does not accept handlers/config/env/defaults/positive
boundaries, other platforms, Rust CLI parity or fullM0. Further work remains
within M0-R1 CLI. [Status](rust-m0r1-cli-status.md),
[qualification](rust-m0r1-cli-qualification.json).

M0-R1 CLI state scoped reference checkpoint accepts78scenarios/117children of local service
configuration and debug paths against the unchanged pinnedCLI. Independent13/13,
old8/11/13, durable replay13/13 and canonical Bun35/35 pass; final review CLEAR.
Service lifecycle, remaining CLI/config/env/default/global-action profiles,
platforms, nativeRust and fullM0 remain open.
[State status](rust-m0r1-state-status.md),
[qualification](rust-m0r1-state-qualification.json).

Следующий незакрытый блок M0-R1 — каналы сервиса, перенос конфигурации и
регистраций, не запускающие сервер операции status/stop. Контракт165сценариев/
207вызовов зафиксирован; static/canonical35/35 и preflight12контролей прошли.
Захват165сценариев/207вызовов завершён; независимые6/6 и повторная проверка
сохранённого отчёта6/6 прошли. Принадлежность64тестовыхPID и очистка833путей/
696поколений подтверждены; финальное ревью CLEAR принимает этот ограниченный
reference-блок R1V01–08. Полный CLI/Rust/M0 остаётся открытым.
[Статус](rust-m0r1-service-status.md), [оставшиеся CLI-обязательства](rust-m0r1-cli-remaining.md).

Принят фиксированный эталонный профиль CLI debug v1.1 после явной активации
плагинов: 21 ожидание на 15 наборах, 26 CLI, 13 серверных запусков, 66 HTTP;
независимые тесты 21/21 и ревью CLEAR. Неуспешные v1.0.1 r1/r2 сохранены отдельно.
Ранний старт, паритет Rust и полный M0 остаются открытыми; число принятых крупных
этапов остаётся 1 из 9 — M1. [Акт debug](rust-m0r1-debug-reference-qualification.json),
[границы и воспроизведение](rust-m0r1-debug-reference-status.md).

## Будущие возможности после завершения переноса

[Совместная работа сессий через сабагентов](agent-collaboration.md) — согласованный
план межсессионных поручений и сообщений, событийных ожиданий, координации
и мастера настройки. Каждое новое поручение выполняет новый сабагент;
уточнения продолжают его сессию. Реализация отложена до завершения
Rust-переноса и не входит в критерии приёмки M0–M8.

[Git-окружение сабагента во вложенном репозитории](subagent-git-workspaces.md) —
отдельный план выбора текущей ветки, новой ветки или нового worktree. При первом
использовании пользователь выбирает режим, который сохраняется для репозитория.
Интеграция JetBrains Air, общего сервера и нескольких репозиториев отмечена
в [дальнейшем развитии совместной работы](agent-collaboration.md#дальнейшее-развитие-jetbrains-air-и-несколько-репозиториев);
она не входит в основную цель взаимодействия сессий и приёмку Rust-переноса.

M0.29.a: [dispatch принят](rust-m0r1-option-dispatch-status.md), ровно2handlerresiduals; родитель M0.29 partial,120parameters/391variants и2profiles остаются. Следующая атомарная группа — M0.29.b; M0:28/65, порядок M0→M2→M3→M4 неизменен.

M0.29.b runtime checkpoint:9/96новых Original CLI captures (`models`) выполнены;87executeостаются,9exact reuseсохранены. [Статус и фактические наблюдения](rust-m0r1-option-readonly-status.md). Root auditPASS,33/33ownedprocessesnonrunning,modelrequests0. Publicchecker/reviewerещё не выполнены; acceptance0, M0:28/65без изменений.

M0.29.b: добавлены9Original `reload` captures с повторной активацией U/V после каждого target. Всего18/96новых executions,78остаются; acceptance0/M0:28/65. [Capture ledger](rust-m0r1-option-readonly-status.md).

M0.29.b: добавлены17Original `session list` captures, подтвержденыdefault100/n1/first-value repeat и сохранность106сессий. Всего35/96новых executions,61остаются; acceptance0/M0:28/65. [Ledger](rust-m0r1-option-readonly-status.md).

M0.29.b: добавлены10Original `auth list` captures с U2/V1/S1credential fixtures, actual401 и сохранностьюcanonicalaccounts. Setup-onlypairedv1.0.4развёл fixture/proxy ports; неудачные0targetattempts сохранены. Всего45/96новых executions; осталось51(`stats`), acceptance0/M0:28/65. [Ledger](rust-m0r1-option-readonly-status.md).

M0.29.b: завершены все96новыхOriginalcaptures(MO9/RE9/SL17/AU10/ST51)+9exactreuse,105rows. Statsprobeдоказалdefault5для7models/6tools; U9/V6/S6истории сохранены,119/119STprocessesnonrunning. [Статус](rust-m0r1-option-readonly-status.md), [pairedschema1.0.5](rust-m0r1-option-readonly-aggregate-schema.md). Aggregate/oracles/coverage/sharedchecker/reviewer ещё требуются; parameteracceptance0/M0:28/65.

M0.29.b: frozenaggregate105rows/76variants/127atoms готов, publicarchive25members проверен, cleanAST-onlytester пишетsharedvalidator; formaltests/reviewer ещёpending. CanonicalBuncheckexit0/35cachedtypechecks. [Gate status](rust-m0r1-option-readonly-status.md). Acceptanceпока0; M0:28/65/matrix846/969не изменены.

M0.29.b: Rootsharedvalidator30/30PASS (exactsourcehash+frozenbundlebindings), canonicalBunPASS. [Gate status](rust-m0r1-option-readonly-status.md). Readonlyreviewerещёpending; no23recordpromotionyet, M0:28/65/matrix846/969.

M0.29.b: firstreviewCHANGES_REQUIRED(6P2test-owned semanticcoverage), несмотрянаhistorical30/30PASS; pairedpublicv1.0.6correctionstarted, no23recordpromotion. [Gate](rust-m0r1-option-readonly-status.md). M0:28/65/matrix846/969 сохраняются.

Текущая зависимость: M0.30.r04 ждёт M0.36; r05 ждёт r04. Следующий исполняемый
M0.31.r06 сверяет принятые r01–r05 и полноту provider/media inventory; весь M0 остаётся открыт.
