# Rust migration: исполняемый план M0–M8

**Итог M4 для Linux ARM64.** Приняты 52 из 52 историй эпика 5. [Итоговый акт](evidence/rust-m4-final/closure-act.json) фиксирует профиль, ограничения и отличия от Original. В [реестре историй](../_bmad-output/implementation-artifacts/epic-5-execution.json) приведены отдельные акты и бюджеты.

**Итог M2 для Linux ARM64.** Приняты все истории эпика 3 (41 из 41), включая сквозную проверку после перезапуска и четыре живых запроса OpenRouter. [Итоговый акт M2](rust-m2-closure.md)

**Итог M0 для Linux ARM64.** Приняты все 174 истории эпика 1. Сборка OpenCode 2.3.2 и границы приёмки приведены в [итоговом акте](rust-m0-linux-arm64-closure.md). Промежуточные отметки ниже отражают состояние на момент их записи.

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


Актуально после [итоговой приёмки M0.29](rust-m0r1-option-rules-closeout-status.md):
**M0 — 29/65**, осталось36 родительских пунктов. Общие правила CLI приняты:
126 исходных ID,120 остаточных параметров/391 вариант,121 локальное объявление,
6 логических globals и оба профиля; проверки PASS/review CLEAR, новых запусков нет.
Матрица **968 принятых /1 открытая /969** не изменена: открыт platforms/M0.36.
Текущий результат — **M0.31.r06**, итоговая сверка provider/media inventory; [r03 принят](rust-m0r1-combination-reconciliation-status.md); [r02 принят](rust-m0r1-option-reconciliation-status.md); [r01 принят](rust-m0r1-command-reconciliation-status.md). M0.30 и весь M0 открыты;
платформенная полнота M0.30 зависит от M0.36. Прежние акты/counts сохранены как история.

**Детализация от 13 ноября:** [атомарная очередь всех оставшихся задач](rust-atomic-plan.md).
Ниже сохранены 193 родительских результата и их статусы; для исполнения берётся
конкретный дочерний пункт из новой детализации. Незавершённых родительских задач —151;
они подлежат покрытию, принятые результаты повторно не выполняются.

**Действующий порядок пользователя: полностью M0 → M2 → M3 → M4.** M1 принят.
Текущий дочерний ID — M0.31.r06: итоговая сверка provider/media inventory; [r03 принят](rust-m0r1-combination-reconciliation-status.md); [r02 принят](rust-m0r1-option-reconciliation-status.md); [r01 принят](rust-m0r1-command-reconciliation-status.md); [M0.29 принят](rust-m0r1-option-rules-closeout-status.md); [r07 принят](rust-m0r1-option-rule-completeness-status.md); [connections принят](rust-m0r1-connections-profile-status.md); [option-rules принят](rust-m0r1-option-rules-profile-status.md); upgrade method принят в попытке12; [upgrade method принят12](rust-m0r1-option-upgrade-method-parameter-status.md); [upgrade target принят](rust-m0r1-option-upgrade-target-parameter-status.md); [uninstall force принят](rust-m0r1-option-uninstall-force-parameter-status.md); [uninstall dryRun принят](rust-m0r1-option-uninstall-dry-run-parameter-status.md); [uninstall keepData принят](rust-m0r1-option-uninstall-keep-data-parameter-status.md); [uninstall keepConfig принят](rust-m0r1-option-uninstall-keep-config-parameter-status.md); [serve stdio принят](rust-m0r1-option-serve-stdio-parameter-status.md); [serve service принят](rust-m0r1-option-serve-service-parameter-status.md); [serve CORS принят](rust-m0r1-option-serve-cors-parameter-status.md); [serve port принят](rust-m0r1-option-serve-port-parameter-status.md); [serve hostname принят](rust-m0r1-option-serve-hostname-parameter-status.md); [plugin update target принят](rust-m0r1-option-plugin-update-parameter-status.md); [plugin remove package принят](rust-m0r1-option-plugin-remove-parameter-status.md); [plugin list builtin принят](rust-m0r1-option-plugin-list-parameter-status.md); [plugin check target принят](rust-m0r1-option-plugin-check-parameter-status.md); [plugin add package принят](rust-m0r1-option-plugin-add-parameter-status.md); [pair URL принят](rust-m0r1-option-pair-parameter-status.md); [15run-параметров приняты](rust-m0r1-option-run-parameter-status.md); [11mini-параметров приняты](rust-m0r1-option-mini-parameter-status.md); [9TUI-параметров приняты](rust-m0r1-option-tui-parameter-status.md); [11session-параметров приняты](rust-m0r1-option-session-parameter-status.md); [6API-параметров приняты](rust-m0r1-option-api-parameter-status.md); [7service-параметров приняты](rust-m0r1-option-service-parameter-status.md). [M0.29.r04 принят](rust-m0r1-option-def-inventory.md): конечные76параметров/250вариантов с конкретными входами и кандидатами доказательств. [M0.29.b принят](rust-m0r1-option-readonly-qualification.json): 23 записи; матрица 869/100/969. Родитель M0.29 принят; M0 —29/65. Числа прежних дочерних актов выше являются историческими.
Принятые M0.01–28 и результаты M4 сохраняются; M4.07.c2 отложен, не принят.
[Очередь и gate перехода между этапами](rust-delivery-plan.md).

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

ID родителей постоянны. Строка этого реестра объединяет дочерние результаты;
единица исполнения — отдельная строка [атомарной детализации](rust-atomic-plan.md).
Новые дочерние ID `.rNN` не конфликтуют с существующими `.a/.b/.c`.
Для семейств операций и платформ конечные конкретные ID берутся из baseline
inventory до исполнения соответствующих листьев. Родитель закрывается после всех
обязательных дочерних задач. Найденный пробел записывается в соответствующий
дочерний пункт, без бесконечного расширения текущей работы.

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
и контракт не изменились. Перед приёмкой проверяется полнота обязательного эталона К/Н;
новые Original-прогоны закрывают только пробелы. Полный обязательный набор проверок
Rust-кандидата выполняется перед его приёмкой.

## Очередь и зависимости

Текущее указание пользователя отменяет прежний приоритет видимых M4-поставок.
Работать последовательно: закрыть весь M0, затем весь M2, затем M3, затем M4.
Внутри M0 использовать существующие акты и закрывать только оставшиеся ID.
M0 фиксирует Original reference; Rust-паритет принимается в соответствующих этапах.
Метод Rust → проверка по эталону → ревью/коммит сохраняется. [Эталон Original](rust-original-evidence-policy.md) сначала устанавливается по документации, исходникам, существующим тестам и принятым результатам; новое исполнение требуется только для неизвестных и противоречий.

| Этап | Состояние | Порядок завершения |
| --- | --- | --- |
| M0 | Частично | Сейчас: M0.29, затем незакрытые M0.30–65 по зависимостям |
| M1 | Принято | Переиспользовать, повторно не делать |
| M2 | Частично | Следующий этап только после принятия полного M0 |
| M3 | Частично | После принятия полного M2 |
| M4 | Частично | После принятия полного M3; текущий checkpoint сохранить |
| M5–M8 | Не завершены | После предыдущих этапов по исходным зависимостям |

Следующие зависимости определяют порядок внутри этапов. Переход между этапами
подчинён очереди M0 → M2 → M3 → M4; старое разрешение переходить раньше отменено.
Исходные связи:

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

Все строки M0 относятся к исходной версии, кроме сверки трассировки. Для всех незавершённых строк формулировки «reference/случай/зафиксировать» означают доказательство нужного вида К/Н по новой политике, а не обязательный новый runtime-прогон. Для performance, restart, cleanup, внешних эффектов и реальных интеграций нужен подходящий фактический результат; сначала переиспользуется принятый. Rust-реализация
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
| M0.22 | Принято | Зафиксировать `uninstall` | [Акт](rust-m0r1-uninstall-status.md):8 isolated Original calls,1/1 test, keep/export/restart/removal/sibling/error, checks/review CLEAR;4 flag residuals M0.29 |
| M0.23 | Принято | Закрыть недостающие service-профили | [Акт](rust-m0r1-service-residual-status.md): accepted STATE/SERVICE/lifecycle+a/b/c, genuine channels/legacy/host failures,16cell reconciliation,7param residuals M0.29, review CLEAR |
| M0.24 | Принято | Закрыть недостающие auth-профили CLI | [Акт](rust-m0r1-auth-residual-status.md):17 новых наблюдений и v1.5 reuse, config/env/eight genuine channels;16 parameters → M0.29, provider/platform → M0.32/.36, review CLEAR |
| M0.25 | Принято | Зафиксировать холодную инвентаризацию plugin CLI | [Cold plugin reference](rust-m0r1-plugin-cold-status.md):7 captures, cold empty counterexamples, settled S complete, replay и CLEAR review |
| M0.26 | Принято | Зафиксировать удалённое разрешение plugin CLI | [Remote plugin reference](rust-m0r1-plugin-remote-status.md):20 Original captures, genuine registry/HTTP Git, versions/errors/removal, replay PASS, CLEAR |
| M0.27 | Принято | Закрыть оставшиеся debug-профили | [Debug residual reference](rust-m0r1-debug-residual-status.md):6 captures, XDG config/agents, upward/explicit TUI, stable selector/env scopes; replay PASS, CLEAR |
| M0.28 | Принято | Зафиксировать framework globals | [Framework reference](rust-m0r1-framework-globals-status.md):22 captures, versions/scripts/wizard/levels/log routing,8genuine artifact identities; replay PASS,CLEAR |
| M0.29 | Принято | Зафиксировать общие правила CLI options | [Акт](rust-m0r1-option-rules-closeout-status.md):9 clause cards,126 ID/391 variant joins,config/env K/N sufficiency,public PASS/CLEAR. Inheritance, aliases, negation, defaults, permitted cardinalities (включая quoted-empty/missing values) и config/env precedence имеют конечную таблицу случаев Эталон: [источники и условие запуска — CLI и полнота](rust-original-evidence-policy.md#cli). |
| M0.30 | Частично | Сверить полноту CLI reference | Все клетки M0.02 закрыты доказательством или явно обоснованной неприменимостью; отсутствующие платформы остаются блокерами, а Rust-паритет отнесён к M6.12 Эталон: [источники и условие запуска — CLI и полнота](rust-original-evidence-policy.md#cli). |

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

### M0-R1: оставшийся инвентарь активного этапа M0

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M0.31 | Принято | Закрыть публичный provider/media inventory | Помимо 43 exports/23 declarations перечислены wildcard subpaths, dynamic boundaries и отдельные IDs всех публичных операций Эталон: [источники и условие запуска — Provider и media](rust-original-evidence-policy.md#provider). |
| M0.32 | Частично | Зафиксировать provider configuration/auth/model selection | Defaults, credentials/refresh, model metadata и ошибки разрешения имеют публичные reference-случаи Эталон: [источники и условие запуска — Provider и media](rust-original-evidence-policy.md#provider). |
| M0.33 | Открыто | Зафиксировать LLM wire-профили | Для каждого baseline-протокола есть text/tools/usage/cache/error/continuation/stream-cancel fixtures без скрытой нормализации Эталон: [источники и условие запуска — Provider и media](rust-original-evidence-policy.md#provider). |
| M0.34 | Открыто | Зафиксировать media-профили | Для inline/stream/queued протоколов перечислены body/decoder/model-specific варианты и подтверждены submit/poll/resume/cancel/errors Эталон: [источники и условие запуска — Provider и media](rust-original-evidence-policy.md#provider). |
| M0.35 | Частично | Выделить legacy-контракты | Зафиксирован источник прежней `dev`, отдельные IDs API/plugin/import/auth/shell контрактов и целевые адаптеры; V2 и legacy не смешаны Эталон: [источники и условие запуска — Legacy](rust-original-evidence-policy.md#legacy). |
| M0.36 | Открыто | Зафиксировать платформенную матрицу | Для каждого поддерживаемого OS/arch/runtime указаны требуемые возможности, средства проверки и известные ограничения Эталон: [источники и условие запуска — Платформы](rust-original-evidence-policy.md#platform). |
| M0.37 | [Эталон принят на Linux ARM64](rust-m0-37-versioned-enumeration-qualification.json) | Завершить каталог возможностей | У каждого capability ID есть точная операция, current/target owner, этап и публичный сценарий; 4 773 unresolved записи разобраны, enumeration_complete подтверждён полнотой, а не сменой флага Эталон: [источники и условие запуска — Сверка покрытия](rust-original-evidence-policy.md#inventory). |

### M0-R2: публичные транспорты; после инвентаря

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M0.38 | Частично | Дополнить HTTP reference результатами доменов | Каждая операция связана с success/error/defaults, auth/CORS/Location; расхождения OpenAPI и исходников объяснены Эталон: [источники и условие запуска — HTTP, transports и потребители](rust-original-evidence-policy.md#transport). |
| M0.39 | Частично | Зафиксировать SSE/replay | Cursor, порядок, replay→live, Unicode/framing, disconnect/cancel/backpressure наблюдаются через публичный transport Эталон: [источники и условие запуска — HTTP, transports и потребители](rust-original-evidence-policy.md#transport). |
| M0.40 | Открыто | Зафиксировать WebSocket/RPC | Handshake, запрос/ответ/ошибка, correlation и закрытие соединения закреплены Эталон: [источники и условие запуска — HTTP, transports и потребители](rust-original-evidence-policy.md#transport). |
| M0.41 | Открыто | Зафиксировать forms | Создание, ответ, отклонение, отмена и исчезновение потребителя имеют reference-контракт Эталон: [источники и условие запуска — HTTP, transports и потребители](rust-original-evidence-policy.md#transport). |
| M0.42 | Открыто | Зафиксировать PTY/persistent PTY | Create/read/write/resize/attach/detach/restart/exit проверены отдельно для обоих lifecycle Эталон: [источники и условие запуска — HTTP, transports и потребители](rust-original-evidence-policy.md#transport). |
| M0.43 | Открыто | Зафиксировать потребительские протоколы | Конечные сценарии существующих web/TUI/desktop/SDK/ACP потребителей связаны с реальными вызовами; декларации клиента не заменяют запуск Эталон: [источники и условие запуска — HTTP, transports и потребители](rust-original-evidence-policy.md#transport). |

### M0-R3: сессии; после транспортных контрактов

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M0.44 | Частично | Завершить admission/delivery reference | Принятые 34 clauses дополнены отсутствующими control/conflict/cancel/steer случаями; закреплены атомарность доставки и first-admission semantics Эталон: [источники и условие запуска — Session и Instructions](rust-original-evidence-policy.md#session). |
| M0.45 | Частично | Завершить execution/retry/restart reference | Дополнены существующие 10 clauses: Step/Attempt, allowance, continuation, interrupt, claims, crash boundaries и durable limit accounting Эталон: [источники и условие запуска — Session и Instructions](rust-original-evidence-policy.md#session). |
| M0.46 | Частично | Завершить Instructions reference | К принятым 30 clauses добавлены недостающие producers и fork/move/revert/epoch/unavailable-source профили Эталон: [источники и условие запуска — Session и Instructions](rust-original-evidence-policy.md#session). |
| M0.47 | Открыто | Зафиксировать compaction | Plugin strategy selection, prepared request, replacement window, overflow/rejection, usage и checkpoint имеют случаи Эталон: [источники и условие запуска — Session и Instructions](rust-original-evidence-policy.md#session). |
| M0.48 | Открыто | Зафиксировать controls/jobs | Pending move/compaction, порядок controls, background jobs и их восстановление имеют публичные сценарии Эталон: [источники и условие запуска — Session и Instructions](rust-original-evidence-policy.md#session). |

### M0-R4: данные; reference, без реализации Rust-мигратора

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M0.49 | Частично | Подготовить versioned datasets | Поддерживаемые schema versions представлены обезличенными данными с sessions/events/instructions/plugin state/claims/jobs и ожидаемыми связями Эталон: [источники и условие запуска — Данные и rollback](rust-original-evidence-policy.md#data). |
| M0.50 | Открыто | Зафиксировать import/export и отказ схем | Форматы и поведение unknown/corrupt schema подтверждены на копиях Эталон: [источники и условие запуска — Данные и rollback](rust-original-evidence-policy.md#data). |
| M0.51 | Открыто | Зафиксировать WAL-consistent backup | Полученная согласованная копия открывается и проходит сверку IDs/relationships/event order Эталон: [источники и условие запуска — Данные и rollback](rust-original-evidence-policy.md#data). |
| M0.52 | Открыто | Определить проверяемый rollback-контракт | На TS fixtures зафиксирован набор подтверждённых записей и проверка их сохранения после обратного импорта; Rust reverse export принимается только в M7 Эталон: [источники и условие запуска — Данные и rollback](rust-original-evidence-policy.md#data). |

### M0-R5: плагины и SDK

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M0.53 | [Принято на Linux ARM64](rust-m0r5-plugin-reconciliation-qualification.json) | Собрать corpus текущих плагинов | Каждый публичный V2 domain/method связан с unchanged fixture, ошибками, ordering и side effects; пользовательские плагины включены при наличии, недоступные отмечены блокерами Эталон: [источники и условие запуска — Плагины и embedding](rust-original-evidence-policy.md#plugin). |
| M0.54 | Частично | Собрать corpus legacy-плагинов | Старые package entrypoints/hooks/options/tools/auth/shell/SDK/TUI имеют неизменённые fixtures, отдельно от V2 Эталон: [источники и условие запуска — Плагины и embedding](rust-original-evidence-policy.md#plugin). |
| M0.55 | [Принято на Linux ARM64](rust-m0-55-r05-instance-storage-qualification.json) | Зафиксировать instance/scope lifecycle | Setup, selected instances, reload, dispose/finalizers, reentrant SDK, storage и RPC наблюдаются вне ограниченного M1 proof Эталон: [источники и условие запуска — Плагины и embedding](rust-original-evidence-policy.md#plugin). |
| M0.56 | [Эталон и ограничения приняты](rust-m0-56-r04-embedding-runtime-limits-qualification.json), [исправление проверено](evidence/rust-m0r4-workerd-limits/candidate-verification.json) | Зафиксировать embedding/Workerd baseline | Existing Promise/Effect embedded apps и Workerd entrypoints имеют повторяемые runtime-сценарии и явно перечисленные ограничения Эталон: [источники и условие запуска — Плагины и embedding](rust-original-evidence-policy.md#plugin). |

### M0-R6: security и доработки форка

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M0.57 | Открыто | Зафиксировать sandbox/files/process policy | Allow/deny, symlinks, cwd, env, output bounds и owned-process cleanup имеют отрицательные и положительные случаи Эталон: [источники и условие запуска — Policy, goal и уведомления](rust-original-evidence-policy.md#policy). |
| M0.58 | Открыто | Зафиксировать network policy | Restricted relay и provider/MCP networking дают ожидаемые allow/deny/proxy результаты на controlled endpoints Эталон: [источники и условие запуска — Policy, goal и уведомления](rust-original-evidence-policy.md#policy). |
| M0.59 | [Принято на Linux ARM64](rust-m0-59-r03-goal-continuation-limits-qualification.json) | Зафиксировать `/goal` | Complete и sandbox-blocked fixtures воспроизводят статус и инструкции; общий бесконечный scheduler не обещается Эталон: [источники и условие запуска — Policy, goal и уведомления](rust-original-evidence-policy.md#policy). |
| M0.60 | Открыто | Зафиксировать Telegram/proxy | Уведомления, ошибки доставки и per-destination proxy проверены с изолированным endpoint Эталон: [источники и условие запуска — Policy, goal и уведомления](rust-original-evidence-policy.md#policy). |

### M0-R7: измерения и поставка

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M0.61 | Частично | Записать baseline производительности | К четырём basic lanes добавлены latency/throughput/cancel/recovery/memory с фиксированными входами, окружением и статистикой Эталон: [источники и условие запуска — Производительность](rust-original-evidence-policy.md#performance). |
| M0.62 | Открыто | Установить численные performance gates | Для каждой метрики задан предел и метод сравнения до измерения Rust-кандидата; нет произвольного «достаточно быстро» Эталон: [источники и условие запуска — Производительность](rust-original-evidence-policy.md#performance). |
| M0.63 | Открыто | Зафиксировать жизненный цикл поставки | Install/update/start/stop/uninstall/rollback покрывают M0.36 на отдельных установках; CLI-результаты M0.21–22 переиспользованы Эталон: [источники и условие запуска — Поставка](rust-original-evidence-policy.md#delivery). |

### M0-R8: трассировка и приёмка

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M0.64 | [Сверка принята](rust-m0-64-r03-epic-accounting-qualification.json) | Связать capability → scenario → evidence | Дополнены текущие 314 mapped/34 unmapped claims и 136 linked/818 unlinked features; relation-only links не повышают статус возможности Эталон: [источники и условие запуска — Сверка покрытия](rust-original-evidence-policy.md#inventory). |
| M0.65 | [Эталон принят на Linux ARM64](rust-m0-linux-arm64-closure.md) | Принять полный M0 | M0.01–64 закрыты, обязательный reference corpus воспроизводим, все R1–R8 и численные gates проверены, итоговый акт перечисляет доказательства без неизвестных обязательных границ Эталон: [источники и условие запуска — Сверка покрытия](rust-original-evidence-policy.md#inventory). |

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

Вход: принятые полный M0 и M1, существующий native runtime. Для приёмки M2
также нужен M2-specific corpus: фактические проверки Rust по установленному эталону,
с новым Original-запуском только для конкретного пробела. По текущему порядку M2 начинается после M0.
Имеющиеся доказательства: [M2A](rust-m2a-status.md), [M2B](rust-m2b-status.md),
[M2C](rust-m2c-status.md). [Реестр эпика 3](../_bmad-output/implementation-artifacts/epic-3-execution.json) связывает статусы с актами проверок. Экспериментальный `/experimental/m2` не выдаётся за V2 API.

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M2.01 | Принято (Linux ARM64) | Сопоставить экспериментальный агент с baseline его операций | Составлен конечный список расхождений минимального агента и M0; full V2 consumers оставлены в M6 Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M2.02 | Принято (Linux ARM64) | Изолированное durable-хранилище агента | Create/open, atomic writes, schema ошибок и повторное открытие проходят M2-specific corpus; нет TS writer Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M2.03 | Принято (Linux ARM64) | Native model request/stream | Один нативный протокол проходит text/tool/error/usage/cancel fixtures без TS SessionRunner Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M2.04 | Принято (Linux ARM64) | Prompt → assistant response | Создание сессии, prompt, stream и terminal state связаны одним публичным ID и сохраняются Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M2.05 | Принято (Linux ARM64) | JS transform в native запросе | Неизменённый plugin изменяет подготовленный запрос в ожидаемой фазе через принятый мост Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M2.06 | Принято (Linux ARM64) | Безопасный JS tool → continuation | Детерминированный tool без shell/произвольной записи возвращает связанный результат, модель продолжает ответ Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M2.07 | Принято (Linux ARM64) | Interrupt автономного агента | Публичная отмена останавливает stream/tool в границах M2 и не оставляет активную работу Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M2.08 | Принято (Linux ARM64) | Reopen history | После рестарта видны подтверждённые сообщения и tool results; нет неявного запуска TS runner Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M2.09 | Принято (Linux ARM64) | CLI и HTTP/SSE входы агента | Одинаковые M2 операции проходят через оба входа с auth/errors/закрытием соединения Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M2.10 | Принято (Linux ARM64) | Финальный M2 deterministic и live smoke | Замороженный кандидат проходит обязательный corpus и отдельный OpenRouter stream/tool/cancel smoke; выбор самой дешёвой пригодной модели проверяется на момент запуска, секреты не логируются Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M2.11 | Принято (Linux ARM64) | Принять M2 | M1 и M2-specific baseline приняты; M2.01–10 выполнены на согласованном кандидате, exit gate prompt→tool→answer→reopen подтверждён актом Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |

## M3 — Session Core и восстановление

Вход: принятый M2. Уже подготовлены [FIFO M2E](rust-m2e-status.md),
[drain M2F](rust-m2f-status.md), [steering M2G](rust-m2g-status.md),
[concurrency M2H](rust-m2h-status.md), [claims M3A](rust-m3a-status.md),
[Steps M3B](rust-m3b-status.md), [coordinator M3C](rust-m3c-status.md),
[shared Step M3D](rust-m3d-closure.md). Это части реализации, не полный M3.

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M3.01 | Частично | Durable admission/delivery | Enqueue публикуется до wake; consume inbox и visible message атомарны, resume:false остаётся admit-only Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M3.02 | Частично | Idempotency ID | Pending/delivered user и synthetic соблюдают first admission wins; cross-Session/type конфликтуют Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M3.03 | Частично | Pending cancel/update | До доставки можно отменять и менять queue/steer; публичные результаты совпадают с M0 Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M3.04 | Частично | Порядок queue/steer | Safe/idle boundaries, compaction priority до move, FIFO и один queued item дают baseline порядок Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M3.05 | Частично | Process-local coordinator | Same-Session join/coalesced wake и параллельные разные Sessions проходят corpus; coordinator принимает Session ID без Location layer Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M3.06 | Частично | Logical Step/Physical Attempt accounting | Один stream на Attempt, pre-output retry не расходует новый Step; allowances сбрасываются при продвижении нового ввода по baseline Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M3.07 | Частично | Durable continuation | Перед продолжением перечитывается история; incomplete stream и один full-context retry после rejection сохраняют counters и checkpoints Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M3.08 | Частично | Claims lifecycle | Completion/failure/user interrupt снимают claim, shutdown/death сохраняют; takeover живого владельца запрещён Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M3.09 | Частично | Managed restart | Claimed top-level Sessions восстанавливаются с точным durable attempt accounting/limit и terminalization; нет обещания exactly-once Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M3.10 | Частично | Session interruption | Active local chain отменяется; known idle/unowned — no-op, unknown Session — публичная ошибка Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M3.11 | Частично | Location и selected plugin instance | Runner/model/tools/permissions привязаны к Location; выбранный instance сохраняет cache key, isolation и cleanup Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M3.12 | Частично | Instructions assembly/persistence | Built-ins/discovery/guidance/entries и blobs/state/changed hashes формируют запрос и хронологические updates; guidance/skills/MCP/reference/plugin producers из NI07 подключены по baseline Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M3.13 | Частично | Instructions unavailable sources | Сохраняется последнее значение; только initial complete delta блокируется по baseline; отказ и восстановление проверены публичным corpus Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M3.14 | Открыто | Instructions epochs | Compaction/move/revert/fork интеграции NI07 дают правильные baseline/current значения и chronological text, включая ранний fork cutoff Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M3.15 | Открыто | Native compaction strategy bridge | Plugin registry выбирает последнюю стратегию и преобразует prepared request в replacement window; Core сохраняет policy/accounting Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M3.16 | Открыто | Overflow-compaction recovery | Единственный rebuild, rejection/interruption/usage и durable checkpoint проходят reference cases Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M3.17 | Открыто | Move/compaction controls | Control conflicts, pending delivery и порядок выполняются по M0, без подмены user idempotency Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M3.18 | Открыто | Background jobs persistence | Состояние, отмена, restart и связь с Session сохраняются по baseline Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M3.19 | Открыто | Event projections/replay | Durable events содержат новые факты; производное состояние строится проекциями, replay ownership отделено от execution Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M3.20 | Частично | Crash-boundary qualification | Матрица до/после admission/delivery/claim/provider/tool/job/host crash проходит; допустимые повторные эффекты явно записаны Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M3.21 | Открыто | Принять M3 | Все R3 reference cases, оставшиеся Instructions/compaction/controls/jobs, physical/default profiles и включение по умолчанию квалифицированы; обязательный regression и итоговое ревью пройдены Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |

## M4 — инструменты и security

Входные условия — M3 и готовые контракты M0-R6. Действует [порядок проверки Rust](rust-original-evidence-policy.md#rust-parity). Policy-задачи M4.08–12
обязательны до выполнения tools/MCP с побочными эффектами вне изолированных тестов.

Границы приёмки заданы [историями 5-001–052](rust-atomic-plan-m0-m4.md) и [картой зависимостей](evidence/rust-m4-final/dependencies.json). Более широкие дочерние задачи ниже сохраняют собственный статус. В частности, истории 5-001–004 проверяют каталог, ошибку пути, UTF-8 и страницы. Профиль `--step-accounting logical --tool-policy coding` включается явно в доверенной среде и несовместим с `--filesystem-policy`, `--shell-network-policy`, `--formatter-config` и `--tui-compat on`. Проверки файловой изоляции охватывают запись в отдельном профиле.

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M4.01 | Принято в объёме эпика 5 | File read/list | Проверены порядок списка каталога, ошибка отсутствующего файла, один случай UTF-8 и ограничения чтения. |
| M4.02 | Принято | Search | [Native glob/grep](rust-native-search-status.md):19 случаев,17 registered-original comparisons, порядок/exclusions/truncation, checks и SEARCH01–06 review CLEAR |
| M4.03 | Принято | Edit/write | [M4.03.a](rust-native-write-status.md):20 Native/18 Original; [M4.03.b](rust-native-formatter-status.md):10 Native/10 Original с реальным formatter, checks/review CLEAR |
| M4.04 | Принято | Apply patch | [Native patch](rust-native-patch-status.md):21 Native/20 Original, multi-file/move/context/BOM/format, preparation-atomic и application/post-read partial effects, checks/review CLEAR |
| M4.05 | Принято в объёме эпика 5 | Shell execution | Проверены рабочий каталог, окружение, ввод и оба потока вывода, код завершения, сигнал, таймаут, отмена и передача вывода при работающей команде. |
| M4.06 | Принято в объёме эпика 5 | Background process tools | Проверены запуск, состояние, чтение вывода и остановка фоновой команды в пределах группы принадлежащих ей процессов. |
| M4.07 | Частично, объём эпика 5 принят | Permission decisions/forms | Приняты [решения по файлам](rust-native-permission-status.md) и [формы](rust-native-form-status.md). Границы остальных инструментов указаны в M4.07.c. |
| M4.08 | Принято в объёме эпика 5 | Filesystem sandbox | Подтверждены запись внутри разрешённого корня и отказ при выходе через `..` или символическую ссылку. |
| M4.09 | Принято в объёме эпика 5 | Restricted networking/relay | Проверены разрешённые и запрещённые адреса, прокси, перенаправление и [отмена открытого туннеля](evidence/rust-m4-final/relay-cancel.json). |
| M4.10 | Принято в объёме эпика 5 | Provider/MCP network policy | Проверены разрешение и отказ для провайдера и MCP, закрытие активных соединений при отмене. |
| M4.11 | Принято в объёме эпика 5 | Environment/credential boundary | Дочерняя команда получает только разрешённые переменные. Служебная диагностика скрывает ключи. Для данных, явно напечатанных командой, сохраняется [поведение Original 2.3.2 по решению пользователя](../_bmad-output/implementation-artifacts/spec-epic-5.md#spec-change-log), включая историю, события и запрос модели. [Порядок проверки Rust](rust-original-evidence-policy.md#rust-parity). |
| M4.12 | Принято в объёме эпика 5 | Resource/output limits | Проверены таймаут, отмена, лимит Linux для команды и признак усечения. Rust сохраняет префикс, Original возвращает хвост. |
| M4.13 | Принято в объёме эпика 5 | Snapshot | Проверены отслеживаемые изменения, исключение закрытых данных из снимка и разница после одной правки. |
| M4.14 | Принято в объёме эпика 5 | Revert | Откат восстанавливает файлы, историю и инструкции. Проверен отказ при активном запросе. |
| M4.15 | Принято | Реальная задача изменения проекта | Rust-агент читает, меняет и проверяет проект. При отказе файл сохраняется. В обоих случаях принадлежащие агенту процессы завершаются. |
| M4.16 | Принято | Принять M4 | [Сверка M0-R6](evidence/rust-m4-final/coverage.json), M4.15 и прерывание открытого соединения прошли. Границы для JavaScript и процессов указаны в [акте](evidence/rust-m4-final/closure-act.json). |

### Разрешения и формы — дочерние задачи M4.07

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M4.07.a | Принято | Permission decisions для read/write/edit/patch и публичный pending/saved API | [Результат](rust-native-permission-status.md):17 Native/17 Original flow IDs, restart/cancel/close, canonical model content, HTTP/SSE, checks и review CLEAR |
| M4.07.b | Принято | Question/Form API | [Результат](rust-native-form-status.md):18 Native tests/14 paired groups, ответы/отмена/history/restart, HTTP/SSE и реальная retention, permission16/TUI10, checks/review CLEAR |
| M4.07.c | Частично | Permission-границы остальных tools | Проверены shell, поиск и отдельный отказ для внешнего каталога. Остальные внешние пути не квалифицированы этим актом. |

Последовательные атомарные поставки внутри M4.07.c (не новые родительские задачи):

| ID | Статус | Результат |
| --- | --- | --- |
| M4.07.c1 | Принято | [Результат](rust-native-search-permission-status.md):14 Native tests/25 calls,23 Original internal calls, HTTP/SSE, lifecycle, checks и review CLEAR; external guard cases Native-only |
| M4.07.c2 | Принято | [5-012](evidence/rust-m4-shell-permission/attempt-12.json) подтверждает проверку разрешения shell до запуска команды и передачу отказа. |
| M4.07.c3 | Частично | [5-013](evidence/rust-m4-external-glob-deny/attempt-02.json) подтверждает отказ `external_directory` для `glob` по абсолютному внешнему пути. Другие операции требуют отдельной проверки. |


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
Применять [состав эпика 6](../_bmad-output/specs/epic-6/scope.md) до выбора задач и при приёмке M5.22. Из 958 строк обязательны 782, исторических 55, отложенных 121. Исходные перечни и бюджеты сохраняются.

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M5.01 | Принято на Linux ARM64. [r01](evidence/rust-m5/6-001/attempt-10.json), [r02](evidence/rust-m5/6-024/attempt-03.json), [r03](evidence/rust-m5/6-043/attempt-04.json), [r04 и общая проверка](evidence/rust-m5/6-056/attempt-01.json), [границы](evidence/rust-m5/6-056/verification.md) | Provider config/catalog/model resolution | Metadata, defaults, model selection и ошибки совпадают с M0.32 Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M5.02 | Принято на Linux ARM64. [r01](evidence/rust-m5/6-002/attempt-02.json), [r02](evidence/rust-m5/6-025/attempt-02.json), [r03](evidence/rust-m5/6-044/attempt-05.json), [r04](evidence/rust-m5/6-045/attempt-03.json), [r05 и общая проверка](evidence/rust-m5/6-046/attempt-04.json) | Provider credentials/auth refresh | Login/token/refresh/logout hooks сохраняют существующие контракты и policy M4 Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M5.03 | [Перечень r000](evidence/rust-m5/6-003/attempt-06.json), [OpenAI Chat 5/5](evidence/rust-m5/6-003.openai-chat.errors/attempt-04.json), [Alibaba Chat 5/5](evidence/rust-m5/6-003.alibaba-chat.errors/attempt-02.json), [Groq Chat 5/5](evidence/rust-m5/6-003.groq-chat.errors/attempt-03.json), [MiniMax Chat 5/5](evidence/rust-m5/6-003.minimax-chat.errors/attempt-01.json), [Moonshot Chat 5/5](evidence/rust-m5/6-003.moonshot-chat.errors/attempt-03.json), [Z.AI Chat 5/5](evidence/rust-m5/6-003.zai-chat.errors/attempt-01.json), [Mistral Chat 5/5](evidence/rust-m5/6-003.mistral-chat.errors/attempt-02.json), [OpenRouter Chat 5/5](evidence/rust-m5/6-003.openrouter-chat.errors/attempt-02.json), [Anthropic Messages 5/5](evidence/rust-m5/6-003.anthropic-messages.errors/attempt-02.json), [Alibaba Messages 5/5](evidence/rust-m5/6-003.alibaba-messages.errors/attempt-01.json), [Z.AI Messages 5/5](evidence/rust-m5/6-003.zai-messages.errors/attempt-01.json), [Meta Messages 5/5](evidence/rust-m5/6-003.meta-messages.errors/attempt-01.json), [OpenAI Responses 5/5](evidence/rust-m5/6-003.openai-responses.errors/attempt-01.json), [xAI Responses 5/5](evidence/rust-m5/6-003.xai-responses.errors/attempt-02.json), [Open Responses 5/5](evidence/rust-m5/6-003.open-responses.errors/attempt-01.json), [Meta Responses 5/5](evidence/rust-m5/6-003.meta-responses.errors/attempt-01.json), принято [80 из 95](evidence/rust-m5/6-003.meta-responses.errors/attempt-01.json). Из них 25 входят в текущий состав, 55 сохранены для истории. | Native LLM protocol adapters | Для Anthropic Messages, OpenAI Chat, Open Responses, OpenAI Responses и OpenRouter Chat подтверждены текст, инструменты, токены и кеш, рассуждения и продолжение, ошибки и отмена. Сквозная проверка кандидата остаётся в M5.22. [Правила проверки](rust-original-evidence-policy.md#rust-parity). |
| M5.04 | Claude Agent 5/5, ещё 35 строк отложены. [Перечень r000](evidence/rust-m5/6-004/attempt-05.json) · [models](evidence/rust-m5/6-004.claude-agent.models/attempt-05.json) · [stream](evidence/rust-m5/6-004.claude-agent.stream/attempt-03.json) · [abort](evidence/rust-m5/6-004.claude-agent.abort/attempt-01.json) · [resources](evidence/rust-m5/6-004.claude-agent.resources/attempt-04.json) · [errors](evidence/rust-m5/6-004.claude-agent.errors/attempt-01.json) | JS AI SDK providers | Для Claude Agent SDK через Bun подтверждены выбор модели, поток, отмена, освобождение ресурсов и передача ошибок клиенту Rust. [Правила проверки](rust-original-evidence-policy.md#rust-parity). |
| M5.05 | Маршруты отложены. [Принят перечень r000](evidence/rust-m5/6-005/attempt-02.json) | Inline media protocols | В M5 требуется только принятый перечень. При возврате маршрутов в план действуют исходные критерии из [атомарного реестра](rust-atomic-plan-m5-m8.md). [Правила проверки](rust-original-evidence-policy.md#rust-parity). |
| M5.06 | Маршруты отложены. [Принят перечень r000](evidence/rust-m5/6-006/attempt-02.json) | Streaming media protocols | В M5 требуется только принятый перечень. При возврате маршрутов в план действуют исходные критерии из [атомарного реестра](rust-atomic-plan-m5-m8.md). [Правила проверки](rust-original-evidence-policy.md#rust-parity). |
| M5.07 | Маршруты отложены. [Принят перечень r000](evidence/rust-m5/6-007/attempt-01.json) | Queued media protocols | В M5 требуется только принятый перечень. При возврате маршрутов в план действуют исходные критерии из [атомарного реестра](rust-atomic-plan-m5-m8.md). [Правила проверки](rust-original-evidence-policy.md#rust-parity). |
| M5.08 | Принято на Linux ARM64. [r01](evidence/rust-m5/6-008/attempt-03.json), [r02](evidence/rust-m5/6-009/attempt-01.json), [r03](evidence/rust-m5/6-010/attempt-01.json), [r04](evidence/rust-m5/6-026/attempt-01.json), [r05](evidence/rust-m5/6-027/attempt-02.json), [r06 и общая проверка](evidence/rust-m5/6-047/attempt-03.json) | Plugin source/options loading | Package/local/git sources, dependency resolution, options и ошибки проходят unchanged fixtures Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M5.09 | [Частично, принят перечень](evidence/rust-m5/6-011/attempt-02.json) · [E6-A1 6/6](../_bmad-output/specs/epic-6/agents/stories/E6-A1-chtenie-i-obnovlenie-spiska-agentov.md#акты-e6-a1) · [E6-A2 4/4](../_bmad-output/specs/epic-6/agents/stories/E6-A2-preobrazovanie-agentov-i-vybor-po-umolchaniyu.md#акты-e6-a2) · [E6-A3 4/4](../_bmad-output/specs/epic-6/agents/stories/E6-A3-poisk-i-spisok-agentov-v-redaktore.md#акты-e6-a3) · [E6-A4 4/4](../_bmad-output/specs/epic-6/agents/stories/E6-A4-izmenenie-i-udalenie-agenta.md#акты-e6-a4) · [E6-A5 4/4](../_bmad-output/specs/epic-6/agents/stories/E6-A5-spisok-i-perezagruzka-komand.md#акты-e6-a5) · [E6-A6 4/4](../_bmad-output/specs/epic-6/agents/stories/E6-A6-preobrazovanie-i-dobavlenie-komand.md#акты-e6-a6) · [E6-A7 6/6](../_bmad-output/specs/epic-6/agents/stories/E6-A7-chtenie-i-preobrazovanie-navykov.md#акты-e6-a7) · [E6-A8 6/6](../_bmad-output/specs/epic-6/agents/stories/E6-A8-dobavlenie-i-chtenie-navykov-v-redaktore.md#акты-e6-a8) · [E6-A9 4/4](../_bmad-output/specs/epic-6/agents/stories/E6-A9-izmenenie-i-udalenie-navykov.md#акты-e6-a9) · [E6-D1 6/6](../_bmad-output/specs/epic-6/models/stories/E6-D1-prosmotr-i-perezagruzka-provayderov.md#акты-e6-d1) · [E6-D2 4/4](../_bmad-output/specs/epic-6/models/stories/E6-D2-preobrazovanie-kataloga-i-dobavlenie-provaydera.md#акты-e6-d2) · [E6-D3 4/4](../_bmad-output/specs/epic-6/models/stories/E6-D3-chtenie-provayderov-v-redaktore.md#акты-e6-d3) · [E6-D4 4/4](../_bmad-output/specs/epic-6/models/stories/E6-D4-izmenenie-i-udalenie-provaydera.md#акты-e6-d4) · [E6-D5 6/6](../_bmad-output/specs/epic-6/models/stories/E6-D5-izmenenie-spiska-modeley-provaydera.md#акты-e6-d5) · [E6-D6 6/6](../_bmad-output/specs/epic-6/models/stories/E6-D6-spisok-perezagruzka-i-vybor-modeli.md#акты-e6-d6) · [E6-D7 6/6](../_bmad-output/specs/epic-6/models/stories/E6-D7-preobrazovanie-i-chtenie-modeley.md#акты-e6-d7) · [E6-D8 4/4](../_bmad-output/specs/epic-6/models/stories/E6-D8-provaydery-modeli-v-redaktore.md#акты-e6-d8) · [E6-D9 4/4](../_bmad-output/specs/epic-6/models/stories/E6-D9-vybor-modeli-po-umolchaniyu-v-redaktore.md#акты-e6-d9) · [E6-D10 4/4](../_bmad-output/specs/epic-6/models/stories/E6-D10-izmenenie-i-udalenie-modeli.md#акты-e6-d10) · [E6-D11 4/4](../_bmad-output/specs/epic-6/models/stories/E6-D11-obrabotchik-ai-sdk-i-generatsiya-teksta.md#акты-e6-d11) · [E6-D12 6/6](../_bmad-output/specs/epic-6/models/stories/E6-D12-eksperimentalnaya-generatsiya-teksta-izobrazheniy-i-resheniy.md#акты-e6-d12) | Promise plugin domains | Каждый Promise domain/method M0.53 проходит transforms/hooks/order/errors без изменения плагина Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M5.10 | [Частично, принят перечень](evidence/rust-m5/6-012/attempt-03.json) · [E6-A1 6/6](../_bmad-output/specs/epic-6/agents/stories/E6-A1-chtenie-i-obnovlenie-spiska-agentov.md#акты-e6-a1) · [E6-A2 4/4](../_bmad-output/specs/epic-6/agents/stories/E6-A2-preobrazovanie-agentov-i-vybor-po-umolchaniyu.md#акты-e6-a2) · [E6-A3 4/4](../_bmad-output/specs/epic-6/agents/stories/E6-A3-poisk-i-spisok-agentov-v-redaktore.md#акты-e6-a3) · [E6-A4 4/4](../_bmad-output/specs/epic-6/agents/stories/E6-A4-izmenenie-i-udalenie-agenta.md#акты-e6-a4) · [E6-A5 4/4](../_bmad-output/specs/epic-6/agents/stories/E6-A5-spisok-i-perezagruzka-komand.md#акты-e6-a5) · [E6-A6 4/4](../_bmad-output/specs/epic-6/agents/stories/E6-A6-preobrazovanie-i-dobavlenie-komand.md#акты-e6-a6) · [E6-A7 6/6](../_bmad-output/specs/epic-6/agents/stories/E6-A7-chtenie-i-preobrazovanie-navykov.md#акты-e6-a7) · [E6-A8 6/6](../_bmad-output/specs/epic-6/agents/stories/E6-A8-dobavlenie-i-chtenie-navykov-v-redaktore.md#акты-e6-a8) · [E6-A9 4/4](../_bmad-output/specs/epic-6/agents/stories/E6-A9-izmenenie-i-udalenie-navykov.md#акты-e6-a9) · [E6-D1 6/6](../_bmad-output/specs/epic-6/models/stories/E6-D1-prosmotr-i-perezagruzka-provayderov.md#акты-e6-d1) · [E6-D2 4/4](../_bmad-output/specs/epic-6/models/stories/E6-D2-preobrazovanie-kataloga-i-dobavlenie-provaydera.md#акты-e6-d2) · [E6-D3 4/4](../_bmad-output/specs/epic-6/models/stories/E6-D3-chtenie-provayderov-v-redaktore.md#акты-e6-d3) · [E6-D4 4/4](../_bmad-output/specs/epic-6/models/stories/E6-D4-izmenenie-i-udalenie-provaydera.md#акты-e6-d4) · [E6-D5 6/6](../_bmad-output/specs/epic-6/models/stories/E6-D5-izmenenie-spiska-modeley-provaydera.md#акты-e6-d5) · [E6-D6 6/6](../_bmad-output/specs/epic-6/models/stories/E6-D6-spisok-perezagruzka-i-vybor-modeli.md#акты-e6-d6) · [E6-D7 6/6](../_bmad-output/specs/epic-6/models/stories/E6-D7-preobrazovanie-i-chtenie-modeley.md#акты-e6-d7) · [E6-D8 4/4](../_bmad-output/specs/epic-6/models/stories/E6-D8-provaydery-modeli-v-redaktore.md#акты-e6-d8) · [E6-D9 4/4](../_bmad-output/specs/epic-6/models/stories/E6-D9-vybor-modeli-po-umolchaniyu-v-redaktore.md#акты-e6-d9) · [E6-D10 4/4](../_bmad-output/specs/epic-6/models/stories/E6-D10-izmenenie-i-udalenie-modeli.md#акты-e6-d10) · [E6-D11 4/4](../_bmad-output/specs/epic-6/models/stories/E6-D11-obrabotchik-ai-sdk-i-generatsiya-teksta.md#акты-e6-d11) · [E6-D12 6/6](../_bmad-output/specs/epic-6/models/stories/E6-D12-eksperimentalnaya-generatsiya-teksta-izobrazheniy-i-resheniy.md#акты-e6-d12) | Effect plugin domains | Каждый Effect domain/method и scopes/finalizers проходит unchanged corpus Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M5.11 | Принято на Linux ARM64. [r01](evidence/rust-m5/6-057/attempt-02.json), [r02](evidence/rust-m5/6-058/attempt-01.json), [r03](evidence/rust-m5/6-059/attempt-02.json), [r04 и общая проверка](evidence/rust-m5/6-060/attempt-05.json), [границы](evidence/rust-m5/6-060/verification.md) | Public host API/lifecycle | Source/open/reload/dispose, registration cleanup и failure имеют baseline результат Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M5.12 | Принято на Linux ARM64. [r01](evidence/rust-m5/6-013/attempt-03.json), [r02](evidence/rust-m5/6-028/attempt-03.json), [r03](evidence/rust-m5/6-029/attempt-02.json), [r04 и общая проверка](evidence/rust-m5/6-030/attempt-01.json), [границы](evidence/rust-m5/6-030/verification.md) | Durable plugin storage | Read/write/scan/revision и restart используют Rust storage через RPC, без прямого доступа host к продуктовой БД Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M5.13 | Принято на Linux ARM64. [r01](evidence/rust-m5/6-014/attempt-01.json), [r02](evidence/rust-m5/6-031/attempt-01.json), [r03](evidence/rust-m5/6-032/attempt-01.json), [r04 и общая проверка](evidence/rust-m5/6-033/attempt-01.json) | Plugin RPC/reentrant SDK | Callback/отмена/error/correlation и обратные SDK вызовы проходят без lock deadlock Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M5.14 | [Частично, принят перечень](evidence/rust-m5/6-015/attempt-02.json) | Legacy plugin adapters | Старые entrypoints, hooks/options/tools/BunShell/auth/SDK callbacks работают на неизменённых M0.54 fixtures Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M5.15 | [Принято на Linux ARM64, 9 из 9](../_bmad-output/implementation-artifacts/epic-6-execution.json) · [перечень](evidence/rust-m5/6-016/attempt-02.json) · [проверка всех операций](evidence/rust-m5/6-016.client-websocket.cancel-disconnect/attempt-03.json) | MCP transport lifecycle | Baseline transports выполняют connect/list/call/cancel/disconnect по M4 policy Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M5.16 | Принято на Linux ARM64. [r01](evidence/rust-m5/6-034/attempt-03.json), [r02](evidence/rust-m5/6-048/attempt-07.json), [r03](evidence/rust-m5/6-049/attempt-02.json), [r04](evidence/rust-m5/6-050/attempt-11.json), [r05 и общая проверка](evidence/rust-m5/6-051/attempt-03.json), [границы](evidence/rust-m5/6-051/verification.md) | MCP authentication | Auth/refresh/logout/reconnect и отказ проходят controlled provider corpus Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M5.17 | Принято на Linux ARM64. [r01 с поправкой](evidence/rust-m5/6-017/attempt-09.json), [r02](evidence/rust-m5/6-035/attempt-04.json), [r03](evidence/rust-m5/6-036/attempt-03.json), [r04 и общая проверка](evidence/rust-m5/6-052/attempt-07.json), [r05](evidence/rust-m5/6-037/attempt-03.json), [границы](evidence/rust-m5/6-052/verification.md) | Skills/commands | Discovery, parameters, rendering/invocation и priority совпадают с baseline Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M5.18 | Принято на Linux ARM64. [r01](evidence/rust-m5/6-018/attempt-05.json), [r02](evidence/rust-m5/6-038/attempt-03.json), [r03 и общая проверка](evidence/rust-m5/6-053/attempt-04.json), [r04 с поправкой](evidence/rust-m5/6-039/attempt-05.json), [r05](evidence/rust-m5/6-040/attempt-02.json), [границы](evidence/rust-m5/6-053/verification.md) | VCS/worktree callbacks | Creation/selection/diff/cleanup и plugin callbacks проходят на отдельных Git fixtures Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M5.19 | Принято на Linux ARM64. [r01](evidence/rust-m5/6-019/attempt-02.json), [r02](evidence/rust-m5/6-020/attempt-01.json), [r03](evidence/rust-m5/6-021/attempt-01.json), [r04 и общая проверка](evidence/rust-m5/6-041/attempt-03.json) | Workspace/instance operations | Existing placement, move и cleanup соблюдают M3; omitted workspaceID остаётся implicit-local, новая кластеризация не добавляется Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M5.20 | [Частично, принят перечень](evidence/rust-m5/6-022/attempt-03.json) | Websearch/codemode/reference extensions | Публичные операции и ошибки этих доменов проходят corpus и ограничения M4 Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M5.21 | Принято на Linux ARM64. [r01](evidence/rust-m5/6-023/attempt-02.json), [r02](evidence/rust-m5/6-042/attempt-08.json), [r03](evidence/rust-m5/6-054/attempt-05.json), [r04 и общая проверка](evidence/rust-m5/6-055/attempt-05.json), [границы](evidence/rust-m5/6-055/verification.md) | `/goal` | Регистрация, инструкции, complete и blocked поведение совпадают с M0.59 Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M5.22 | Открыто | Принять M5 | На одном кандидате проверены выбранные модели, весь API V2 и legacy, неизменённые клиенты и плагины. Пропуск обязательного примера блокирует приёмку. [Правила проверки](rust-original-evidence-policy.md#rust-parity). |

## M6 — API, CLI и существующие потребители

Вход: M4 и M5. Цель — публичный V2/legacy паритет; experimental M2 API его
не заменяет. При изменении Protocol/Server HttpApi клиент генерируется штатным
`bun run generate` из `packages/client`, generated files вручную не правятся.

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M6.01 | Частично | V2 HTTP schemas/routes | Все M0.38 success/errors/defaults и OpenAPI tuples совпадают, включая config/migration/generate Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M6.02 | Частично | HTTP auth/CORS/Location | Вся матрица доступа и routing проходит существующим клиентом Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M6.03 | Частично | SSE/replay/live | Cursor/order/framing/reconnect/backpressure/cancel проходят M0.39 без скрытых retries Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M6.04 | Открыто | WebSocket/RPC transport | Existing clients проходят M0.40, включая disconnect и pending operations Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M6.05 | Открыто | Forms API | Existing consumer проходит M0.41 совместно с M4.07 Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M6.06 | Открыто | Обычный PTY | Create/read/write/resize/exit/cleanup совпадают с M0.42 Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M6.07 | Открыто | Persistent terminals | Attach/detach/reconnect/restart, retention и exit проходят baseline lifecycle Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M6.08 | Открыто | LSP | Startup, diagnostics, запросы, cancellation и shutdown проходят через публичные операции Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M6.09 | Открыто | File watchers | Подписка, изменения, удаления/rename и cleanup совпадают с baseline Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M6.10 | Открыто | ACP adapter | Existing ACP client проходит handshake/session/prompt/cancel/errors Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M6.11 | Открыто | Service supervisor | Election/discovery/credentials/channel/update/replacement/stop совпадают с service reference Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M6.12 | Частично | Полный Rust CLI | Каждая команда/flag/env/default M0.02–30 проходит тот же corpus с эквивалентными outputs/exits; Rust запускает сохранённый TUI. Открыт [RUN09: полное JSON-завершение](rust-m0r1-run-status.md#run09): каждая успешная JSON-ветвь выдаёт step_start/text/step_finish, provider failure — step_start/error; дефект исходного CLI не переносится в target  Также открыт [MODELS06](rust-m0r1-models-status.md#models06): configured standalone всегда выдаёт полный отсортированный каталог после инициализации без private endpoint discovery. Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M6.13 | Открыто | Web consumer | Существующий Solid app проходит M0.43 на Rust server, включая stream/forms/terminal Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M6.14 | Частично | TUI consumer/plugins | Production TUI и unchanged TUI plugins проходят запуск/session/render/actions/reconnect/dispose на Rust server Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M6.15 | Открыто | Desktop consumer | Существующий Electron app проходит startup/server lifecycle/session/terminal/update integration Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M6.16 | Частично | Promise/Effect client SDK | Публичные clients проходят V2 corpus; runtime dependencies не тянут Core/Server в Client Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M6.17 | Открыто | Same-process embedded SDK | Existing embedding app проходит router/callbacks/plugin registration/asyncDispose с выбранным native bridge, без скрытой HTTP-подмены Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M6.18 | Открыто | Workerd runtime | Подготовленный для Workerd артефакт проходит existing entrypoints без локального Bun subprocess; переходный TS host сохраняется до этого gate Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M6.19 | Открыто | Legacy API lane | Старые client calls M0.35 проходят выделенные адаптеры отдельно от V2 Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M6.20 | Открыто | Telegram/per-destination proxy | Уведомления, failure и маршрутизация совпадают с M0.60 и network policy Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M6.21 | Открыто | Остальные integration consumers | Simulation/plugin-browser/util/theme/codemode и обращения console/billing/stats/sites/infra к заменяемым API проверены; сами продукты не переписываются Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M6.22 | Открыто | Принять M6 | HTTP/SSE/RPC/CLI/UI/SDK/ACP/terminal/legacy обязательный corpus и итоговое ревью проходят на одном согласованном кандидате Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |

## M7 — пользовательские данные и обратный переход

Вход для реализации после исследования: результаты M0-R4; финальная приёмка
только после M6. Используются копии данных. TS и Rust не пишут одну БД одновременно;
две recovery-копии не запускаются с реальными provider/tool credentials.

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M7.01 | Открыто | Migration manifest/version routing | Каждая поддерживаемая source schema M0.49 имеет target mapping, version и reproducible manifest Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M7.02 | Открыто | Backup перед миграцией | Остановка старого writer и WAL-consistent backup подтверждены проверкой целостности, оригинал сохранён Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M7.03 | Открыто | Dry-run validator | Не меняя источник, показывает совместимость/объём/ошибки и отклоняет unknown/corrupt schema Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M7.04 | Открыто | Sessions/messages/events importer | IDs, relations, order и подтверждённые сообщения совпадают после импорта Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M7.05 | Открыто | Instructions importer | Blobs/state/entries/epochs и history rendering совпадают Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M7.06 | Открыто | Plugin state importer | Durable storage/options/связи instance переносятся без потери Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M7.07 | Открыто | Pending inbox/controls importer | Недоставленные элементы, conflicts/delivery mode и controls сохраняют семантику Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M7.08 | Открыто | Claims/jobs importer | Recovery markers, attempts и jobs переносятся без двойного выполнения при переключении Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M7.09 | Открыто | Проверка результата миграции | Публичные запросы TS/Rust к эквивалентным копиям подтверждают весь dataset manifest Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M7.10 | Открыто | Forward export | Rust выгружает документированный переносимый результат с проверкой полноты Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M7.11 | Открыто | Reverse export в TS schema | После новых Rust-записей TS читает результат и видит все подтверждённые записи Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M7.12 | Открыто | Rehearsal миграции и возврата | Backup→dry-run→import→Rust writes→reverse export→TS запуск проходит на versioned datasets; неопределённые внешние эффекты явно учитываются Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M7.13 | Открыто | Принять M7 | Весь data corpus и failure/rollback cases зелёные; возврат старого backup с потерей новых записей не засчитывается Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |

## M8 — поставка и переключение

Вход: принятые M6 и M7. До M7 rollout использует только отдельные тестовые данные.
Проверки платформ обязательны по M0.36; настроенный CI не равен выполненному CI.

| ID | Статус | Атомарный результат | Готово, когда |
| --- | --- | --- | --- |
| M8.01 | Открыто | Platform build matrix | Для каждого OS/arch из M0.36 собраны артефакты и выполнены runtime checks на целевой среде Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M8.02 | Открыто | Bun host/runtime packaging | Установка получает совместимый Bun и JS assets; запуск не зависит от dev checkout Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M8.03 | Открыто | Native addons/UI assets packaging | OpenTUI/Electron/native dependencies и retained assets присутствуют и запускаются Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M8.04 | Открыто | Install | Чистая установка, пути/права/channels и offline installed start проходят delivery corpus Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M8.05 | Открыто | Update | Обновление бинарника/host/assets согласовано с service lifecycle и schema policy; сбой оставляет рабочий путь возврата Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M8.06 | Открыто | Uninstall | Сервис и собственные артефакты удаляются, пользовательские данные сохраняются согласно baseline Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M8.07 | Открыто | Release rollback | Артефакты и данные возвращаются по M7 после новых записей; процедура воспроизводима из установленного пакета Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M8.08 | Открыто | Performance qualification | Все метрики проходят заранее заданные M0.62 пределы в сравнимом окружении; результаты сохранены Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M8.09 | Открыто | Полный release regression/CI | Обязательные deterministic, plugin, transport, consumer, migration и platform suites проходят; отдельный live smoke записан. Устранено сохранённое в M4.07.a cleanup-исключение тестового TUI HTTP proxy Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M8.10 | Открыто | Документация установки/эксплуатации | Описаны запуск, плагины, миграция, возврат, ограничения, диагностика и сохранённый Bun runtime Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M8.11 | Открыто | Canary | Ограниченный rollout по готовому manifest проходит заранее заданные success/stop критерии и проверку возврата Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M8.12 | Открыто | Rust default и акт M8 | Все M0–M7 приняты, M8.01–11 закрыты, переключение и rollback подтверждены; статус всего переноса обновлён Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |
| M8.13 | Открыто | Отдельный PR удаления TS backend | После M8.12 выявлены и удалены только заменённые backend paths; сохраняются UI/Bun и ещё нужные совместимые компоненты; regression пройден Эталон и исполнение: [проверка Rust; новый Original только для пробела](rust-original-evidence-policy.md#rust-parity). |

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

При возобновлении goal соблюдать порядок [этапов](rust-delivery-plan.md): полностью M0, затем M2, M3, M4. Продолжить с M0.31.r06; r01 принят; M0.29 принят по итоговому акту; M4.07.c2 сохранить отложенным и не продолжать до закрытия предшествующих этапов. За один цикл закрывать один проверяемый результат: конечные briefs, Rust-реализация, проверка против установленного эталона Original, ревью и значимый коммит. Для эталона использовать документацию/source/тесты/принятые результаты; новый Original-запуск — только для конкретного оставшегося пробела. После приёмки переходить к следующей открытой задаче с учётом зависимостей. Не расширять текущую задачу новым аудитом; обнаруженные пробелы относить к соответствующим ID. Сохранять текущую работу и совместимость плагинов. В отчёте указывать закрытый ID, проверяемое поведение, проверки, коммит и следующий ID. Текущую цель «сделай M0» завершать только после приёмки всех M0.01–65. Полный перенос остаётся отдельным объёмом M0–M8; M2/M3/M4 не продолжаются в рамках цели M0.

[M0.29.c: auth и MCP принят](rust-m0r1-option-auth-mcp-parameter-closeout.json):21параметр/65вариантов/80сценариев. [M0.29.r04 принят](rust-m0r1-option-def-inventory.md):76параметров/250вариантов d/e/f; [7service-параметров приняты](rust-m0r1-option-service-parameter-status.md); [6API-параметров приняты](rust-m0r1-option-api-parameter-status.md); [11session-параметров приняты](rust-m0r1-option-session-parameter-status.md); [9TUI-параметров приняты](rust-m0r1-option-tui-parameter-status.md); [11mini-параметров приняты](rust-m0r1-option-mini-parameter-status.md); [15run-параметров приняты](rust-m0r1-option-run-parameter-status.md); [pair URL принят](rust-m0r1-option-pair-parameter-status.md); [plugin add package принят](rust-m0r1-option-plugin-add-parameter-status.md); [plugin check target принят](rust-m0r1-option-plugin-check-parameter-status.md); [plugin list builtin принят](rust-m0r1-option-plugin-list-parameter-status.md); [plugin remove package принят](rust-m0r1-option-plugin-remove-parameter-status.md); [plugin update target принят](rust-m0r1-option-plugin-update-parameter-status.md); [serve hostname принят](rust-m0r1-option-serve-hostname-parameter-status.md); [serve port принят](rust-m0r1-option-serve-port-parameter-status.md); [serve CORS принят](rust-m0r1-option-serve-cors-parameter-status.md); [serve service принят](rust-m0r1-option-serve-service-parameter-status.md); [serve stdio принят](rust-m0r1-option-serve-stdio-parameter-status.md); [uninstall keepConfig принят](rust-m0r1-option-uninstall-keep-config-parameter-status.md); [uninstall keepData принят](rust-m0r1-option-uninstall-keep-data-parameter-status.md); [uninstall dryRun принят](rust-m0r1-option-uninstall-dry-run-parameter-status.md); [uninstall force принят](rust-m0r1-option-uninstall-force-parameter-status.md); [upgrade target принят](rust-m0r1-option-upgrade-target-parameter-status.md); upgrade method принят12 (source publication10; projection applied once):5вариантов/11входов/55измерений; [option-rules принят](rust-m0r1-option-rules-profile-status.md):127строк/16контрастов; [connections принят](rust-m0r1-connections-profile-status.md); [r07 принят](rust-m0r1-option-rule-completeness-status.md); [M0.29 принят](rust-m0r1-option-rules-closeout-status.md), остаток0. M0.29.a/b сохраняются. M0:29/65; порядок M0→M2→M3→M4 неизменен.

Текущая зависимость: M0.30.r04 ждёт M0.36; r05 ждёт r04. Следующий исполняемый
M0.31.r06 сверяет принятые r01–r05 и полноту provider/media inventory; весь M0 остаётся открыт.
