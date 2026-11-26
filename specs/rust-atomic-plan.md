# Атомарный план оставшейся работы

**Итог M0 для Linux ARM64.** Приняты все 174 истории эпика 1. Сборка OpenCode 2.3.2 и границы приёмки приведены в [итоговом акте](rust-m0-linux-arm64-closure.md). Промежуточные отметки ниже отражают состояние на момент их записи.

**Текущий checkpoint:** [начальный M0.32.r02 принят](rust-m0r2-initial-closeout-reference.md):
12 принятых актов, 18 строк покрытия, пять закрытых residual N-вопросов; 20 broader
owners сохранены. Сводка не потребовала нового Original. M0.32 и эпик остаются
открытыми; M0 30/65, родители 43/58/92, CLI 968/1/969. Далее — r03 provider lifecycle.
Предыдущие checkpoints ниже — история.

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

**Уточнение анализа Original, 14 ноября:** предметная инструкция записана в каждой
из 738 строк двух атомарных таблиц (685 M0–M8 и 53 AC/GW/AIR). Родительские пункты
этого документа наследуют инструкции своих дочерних ID; новые стадии/задачи не
добавляются. Использовать [карточку результата анализа](rust-original-evidence-policy.md#analysis-card):
документы версии → закреплённый код → существующие тесты → принятые наблюдения;
новый Original только для названного недоказанного факта. Достаточное доказательство
завершает поиск. Изменение плана не повышает готовность и не меняет историю попыток.


Обновление: 14 ноября 2026 года. Детализация всех незавершённых пунктов
[основного плана](rust-migration-tasks.md), без изменения объёма и статусов приёмки.
Goal M0 возобновлён пользователем; действуют новый подход к источникам и лимит14попыток.

## Где брать следующую задачу

| Область | Исполняемая детализация |
| --- | --- |
| M0, M2, M3, M4 | [Оставшиеся baseline, агент, сессии и инструменты](rust-atomic-plan-m0-m4.md) |
| M5, M6, M7, M8 | [Расширения, потребители, данные и поставка](rust-atomic-plan-m5-m8.md) |
| После переноса | Отдельный backlog совместной работы агентов и Git-окружений в конце второго документа |

Порядок: **полностью M0 → M2 → M3 → M4**, затем M5–M8 по зависимостям
исходного плана. M1 принят. Незавершённая работа M4 сохранена и ждёт своей очереди.
Внутри этапа выбирается ближайший незавершённый результат с выполненными
зависимостями. [M0.29.c принят](rust-m0r1-option-auth-mcp-parameter-closeout.json):
21параметр/65вариантов/80сценариев. [M0.29.r04 принят](rust-m0r1-option-def-inventory.md):
остаток76параметров/250вариантов на его checkpoint сопоставлен с381ограниченным
входом и кандидатами. [M0.29.r04.service-parameters принят](rust-m0r1-option-service-parameter-status.md):
7параметров/21вариант; [M0.29.r04.api-parameters принят](rust-m0r1-option-api-parameter-status.md):
6параметров/22варианта/37входов; [M0.29.r04.session-parameters принят](rust-m0r1-option-session-parameter-status.md):
11параметров/33варианта/48входов; [M0.29.r04.tui-parameters принят](rust-m0r1-option-tui-parameter-status.md):
9параметров/29вариантов/43входа; [M0.29.r04.mini-parameters принят](rust-m0r1-option-mini-parameter-status.md):
11параметров/36вариантов/54входа; [M0.29.r04.run-parameters принят](rust-m0r1-option-run-parameter-status.md):
15параметров/52варианта/81вход; [pair URL принят](rust-m0r1-option-pair-parameter-status.md):
1параметр/3варианта/4входа; [plugin add package принят](rust-m0r1-option-plugin-add-parameter-status.md):
1параметр/3варианта/4входа; [plugin check target принят](rust-m0r1-option-plugin-check-parameter-status.md):
1параметр/3варианта/4входа; [plugin list builtin принят](rust-m0r1-option-plugin-list-parameter-status.md):
1параметр/3варианта/5входов; [plugin remove package принят](rust-m0r1-option-plugin-remove-parameter-status.md):
1параметр/3варианта/4входа; [plugin update target принят](rust-m0r1-option-plugin-update-parameter-status.md):
1параметр/3варианта/4входа; [serve hostname принят](rust-m0r1-option-serve-hostname-parameter-status.md):
1параметр/3варианта/4входа, одна новая native запись из попытки1 и её фазовый разбор;
[serve port принят](rust-m0r1-option-serve-port-parameter-status.md):1параметр/3варианта/6входов,
3native captures и9supportCLI, port0reuse/parserK сохранены; [serve CORS принят](rust-m0r1-option-serve-cors-parameter-status.md):
1параметр/4варианта/7входов/0newcalls; [serve service принят](rust-m0r1-option-serve-service-parameter-status.md):
1параметр/3варианта/5входов/0newcalls; [serve stdio принят](rust-m0r1-option-serve-stdio-parameter-status.md):
1параметр/3варианта/5входов/0newcalls; [uninstall keepConfig принят](rust-m0r1-option-uninstall-keep-config-parameter-status.md):
1параметр/4варианта/6входов/0newcalls; [uninstall keepData принят](rust-m0r1-option-uninstall-keep-data-parameter-status.md):
1параметр/4варианта/6входов/0newcalls; [uninstall dryRun принят](rust-m0r1-option-uninstall-dry-run-parameter-status.md):
1параметр/3варианта/5входов/0newcalls; [uninstall force принят](rust-m0r1-option-uninstall-force-parameter-status.md):
1параметр/4варианта/6входов/0newcalls; [upgrade target принят](rust-m0r1-option-upgrade-target-parameter-status.md):
1параметр/3варианта/4входа/1newtarget+2probes. [upgrade method принят12; source publication10](rust-m0r1-option-upgrade-method-parameter-status.md):
1параметр/5вариантов/11входов/55измерений, полная QA PASS/review CLEAR. Сейчас
0параметров/0вариантов/0профилей M0.29; [option-rules принят](rust-m0r1-option-rules-profile-status.md):
127строк/16контрастов/0newcalls; [connections принят](rust-m0r1-connections-profile-status.md):
15владельцев/30объявлений/11групп/0newcalls. [r07 принят](rust-m0r1-option-rule-completeness-status.md):76/250/381 точных ID-связей; [M0.29 принят](rust-m0r1-option-rules-closeout-status.md); [M0.30.r03 принят](rust-m0r1-combination-reconciliation-status.md); [M0.30.r02 принят](rust-m0r1-option-reconciliation-status.md); [M0.30.r01 принят](rust-m0r1-command-reconciliation-status.md); далее M0.31.r06.
Матрица968/1/969: открыт platforms/M0.36; M0.29 принят, M029/65 (36 родителей остаются).
Новый Original-запуск выбирается только по доказанному
пробелу, а не автоматически из прежней маски execute.

В каждой строке атомарных таблиц теперь указан способ получения эталона и условие
нового запуска. [Инструкция и источники по предмету](rust-original-evidence-policy.md#contract)
применяются также к развёрнутым шаблонам. Анализ заканчивается точным контрактом
со ссылкой и перечнем остатка; пустой остаток означает отсутствие новых Original-запусков.
Для будущих AC/GW/AIR отдельно проверяются существующая граница и новая спецификация.

## Размер задачи и завершение

Один исполняемый пункт имеет один наблюдаемый результат: одну операцию,
один вариант ошибки, один переход состояния либо один ограниченный набор
неразделимых действий. Например, отмена shell и следующий успешный запрос к тому
же агенту — один результат, доказывающий, что сбой команды не завершил агента.

Для каждого пункта используются указанные в таблице ID, результат, зависимости
и критерий приёмки. Перед началом к нему добавляются точные case IDs, затрагиваемые
пути и команда проверки. Если это невозможно без исследования, отдельная
ограниченная задача исследования возвращает конечный список; реализация всего
неизвестного семейства под одним ID не начинается.

Пункты с параметром протокола, платформы, метода или исходного case ID — шаблоны
развёртывания. После получения соответствующего inventory каждый элемент получает
собственный конкретный ID и строку. Шаблон сам не считается выполненной задачей;
родитель не закрывается до обработки всех обязательных элементов. Число таких
элементов заранее не выдумывается. Это правило сохраняет полноту будущего объёма.

Для всех задач действует [порядок получения эталона Original](rust-original-evidence-policy.md):
документация → закреплённые исходники → существующие тесты → принятые результаты →
точечный запуск только для неизвестного или противоречия. Для M0 принимается
доказанный контракт (К) либо наблюдение исполнения (Н), по виду утверждения.
Для M2–M8 Rust реально проверяется против установленного эталона; новый Original
запуск для каждого Rust-изменения не обязателен. Проверки runtime-эффектов,
ошибок и cleanup, ревью и коммит сохраняются. Подготовка данных не равна runtime PASS.

Тесты, ревью и коммит входят в результат каждой задачи. Они не умножают каждый
пункт на одинаковые формальные стадии. Отдельные задачи инфраструктуры допустимы
только для конкретной недостающей возможности запуска или проверки и имеют
конечный выход. Обнаруженная новая граница относится к соответствующему следующему
пункту; текущий пункт не расширяется бесконечно.

## Контроль исполнения

**Лимит: 14 попыток на одну атомарную задачу.** Постоянный счётчик и история:
[rust-task-attempts.json](rust-task-attempts.json). Это правило работы над планом;
счётчик Step/Attempt внутри OpenCode не меняется.

Попытка — один цикл работы или исправления до результата проверки и ревью.
Перед началом координатор записывает новый номер, увеличивает `attempts_used`
и ставит `active_attempt`. Все сабагенты участвуют в этом же цикле. Первая
неуспешная проверка, ошибка подготовки запуска или требование исправлений после
ревью завершает попытку как `unsuccessful`; следующий цикл получает следующий номер.
Если через 60 минут нет результата, пригодного для проверки, попытка также
завершается неуспешно с записанной причиной. Чтение файлов, отдельные команды
редактирования, ожидание процесса и повторное чтение его вывода не являются
отдельными попытками. При успехе обязательных проверок и ревью фиксируется
`accepted`; один PASS промежуточного теста не завершает приёмку.

На паузе активный номер сохраняется; возобновление продолжает ту же попытку.
Прерванный или потерянный процесс сначала сверяется с сохранённым состоянием.
При неизвестном исходе он не объявляется успешным и не запускается повторно
под прежним номером. Одна попытка не может оставаться открытой через несколько
неуспешных циклов исправлений.

После резервирования попытки 14 она может закончить проверки, ревью и cleanup.
Если результат не принят, состояние становится `exhausted`: следующая попытка
запрещена. Координатор сообщает ID, **14/14**, последнюю ошибку, сохранённую работу
и предлагаемое решение. Зависимые задачи и следующий этап не обходят этот предел.
Изменить лимит или обнулить историю может только явное указание пользователя;
обычное «продолжай» этого не означает.

`budget_id` сохраняется при переименовании задачи, её дроблении для исправления
того же результата, смене агента, модели, worktree или версии brief. Такие дочерние
пункты ссылаются на один бюджет. Независимый следующий результат получает собственный
бюджет. Один цикл с несколькими совместными проверками не списывается несколько раз,
но повтор исправлений после провала всегда расходует следующую попытку.

Перед первым исполнением новый конкретный ID получает запись со счётчиком 0;
шаблоны inventory не получают бюджет до развёртывания. Для существующей работы
сначала импортируются подтверждённые предыдущие циклы. Отсутствующая запись
не означает ноль: неизвестная история отмечается `history_unreconciled`, до её
сверки новую попытку не начинать. Счётчик один для обоих рабочих деревьев;
координатор обновляет основную запись и переносит её копию, а не складывает их.

Для M0.29.r01 исходные9попыток сохранены. Карта источников принята на
**попытке11/14** после исправления замечаний ревью. Актуальные состояния
и история всегда берутся из JSON-счётчика; M0.29 принят по [итоговому акту r08](rust-m0r1-option-rules-closeout-status.md); история r01 сохранена.

- Одновременно исполняется один атомарный результат. Implementer и независимый
  tester могут работать над ним параллельно по правилам AGENTS.md.
- В начале фиксируются объём и критерий завершения. Через 30–60 минут работы
  без наблюдаемого результата фиксируются причина и следующий конкретный шаг;
  слишком крупный пункт дробится до продолжения. Это контрольная точка, не обещание
  уложить любую задачу в час и не основание ослабить проверку.
- После двух неудачных исправлений одной проблемы — разбор причины и контракта;
  дальнейшие одинаковые прогоны без нового решения не выполняются.
- После значимого принятого результата — отдельный коммит. Промежуточный checkpoint
  явно помечается как непринятый и не увеличивает счёт готовности.
- Короткий отчёт: ID, проверенное поведение, фактические проверки, коммит,
  **попытка N/14**, оставшийся бюджет, следующий ID. Подготовка, фактический запуск
  и приёмка различаются явно.

## Статусы и сохранение сделанного

Основной реестр сохраняет **193 родительских пункта: 42 принято, 58 частично,
93 открыто**. Детализация охватывает 151 текущую незавершённую родительскую задачу. Новые дочерние ID
не прибавляются к 193 и не увеличивают процент готовности. M0 —29/65;
M0.29 и его a/b/c/r04–r08 приняты в объёме соответствующих актов.

По умолчанию все новые дочерние пункты — **запланированы, приёмка не подтверждена**.
Это не утверждение об отсутствии кода. При исполнении сначала используется уже
имеющийся код и доказательства; принятые дочерние результаты сохраняются со своими
историческими ID. Новые `.rNN` не переименовывают старые `.a/.b/.c` и не отменяют их.
У частично выполненного родителя закрывается только остаток сверх принятых актов.

Родитель принимается после всех его обязательных дочерних результатов и исходного
критерия из основного реестра. Контроль покрытия плана должен проверять каждый
из 151 текущего незавершённого родительского ID, уникальность дочерних ID, ссылки и зависимости.
Документационная детализация не является новым актом приёмки продукта.

## Проверка детализации 13 ноября

Проверены все **152 из 152** незавершённых родительских ID; статусы исходных
193 родителей сохранены. В двух таблицах **685 строк M0–M8**, включая шаблоны
семейств, и **53 строки будущих возможностей** AC/GW/AIR. Эти числа не являются
оценкой количества оставшихся запусков: шаблоны ещё разворачиваются по inventory.
Все 72 case IDs прежнего плана запусков M0.29.c сохранены из frozen execution mask;
теперь это вопросы для выбора доказательства, не требование выполнить 72 запуска.
8 исторических reuse сохраняются. Уникальность ID,
полнота покрытия родителей и локальные ссылки проверены скриптом.

Текущая зависимость: M0.30.r04 ждёт M0.36; r05 ждёт r04. Следующий исполняемый
M0.31.r06 сверяет принятые r01–r05 и полноту provider/media inventory; весь M0 остаётся открыт.

## Текущий платформенный этап Linux

Текущий платформенный этап ограничен Linux ARM64. Пользователь отложил
macOS, Windows и проверки Linux x86/x64. Для `M0.36.r02–r04` и зависимых
платформенных проверок берём четыре нативных ARM64-профиля из исходной матрицы,
сохраняя их рантаймы и варианты сборки. Измерения и пороги текущего этапа
привязываются к соответствующим ARM64-профилям.

- В текущем этапе Linux ARM64 `B01`, `B04`, `N01` и `D06`.
- Отложен Linux x64 `B02`, `B03`, `B05`, `B06`, `N02` и `D05`.
- Отложены macOS (`B07–B09`, `N03`, `D01–D02`) и Windows
  (`B10–B12`, `N04–N05`, `D03–D04`).
- `W01` относится к отдельной проверке управляемого Workerd. Прежняя
  квалификация локального Workerd сохраняет собственный объём.

Исходная матрица и доказательства сохраняются для последующих этапов. Статусы
историй и счётчики попыток меняются по результатам проверок и правилам учёта.
Принятые свидетельства для совпадающих Linux-профилей используются повторно.
Текущие результаты и блокеры отражены в
[журнале эпика 1](../_bmad-output/implementation-artifacts/epic-1-execution.json).
