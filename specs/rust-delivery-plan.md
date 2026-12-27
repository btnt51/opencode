# Порядок завершения Rust migration

**Активная очередь на 27 декабря 2026 года.** Приняты [OCN-01](evidence/rust-native/OCN-01/attempt-07.json), [OCN-02](evidence/rust-native/OCN-02/attempt-08.json), [OCN-03](evidence/rust-native/OCN-03/attempt-10.json) и обе операции OCN-04, [фоновые задачи](evidence/rust-native/OCN-04/jobs-attempt-05.json) и [статистика](evidence/rust-native/OCN-04/stats-attempt-08.json). [Инвентарь M6.01.r000](evidence/rust-native/OCN-04/inventory.md) закрепляет ключи исходов. Остальной M6 открыт. [Квалификация OCN-05](../_bmad-output/specs/opencode-native/verification-ocn-05.md) принята для GNU/Linux ARM64 с явным --server. Возвращаемся к M5 с [E6-A3](../_bmad-output/specs/epic-6/agents/SPEC.md#e6-a3), первая строка `M5.09.r.editor.agent.get.transform-order`. Сохраняются 726 заданий M5. Промежуточные записи M0 ниже сохранены для истории.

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

[Детальный атомарный план](rust-atomic-plan.md) раскрывает все незавершённые
родительские пункты M0–M8 и отдельные функции после переноса. При исполнении
выбирается конкретный дочерний результат, а не целое семейство возможностей.

Каждый атомарный результат ограничен **14 попытками**. Перед исполнением проверять
[постоянный счётчик](rust-task-attempts.json); правила учёта и остановки указаны
в атомарном плане. M0.29.r01 принят на11/14 по карте источников; goal возобновлён. Q-prompt/Q-form приняты на1/14, Q-prefix на2/14; MCP writer принят на1/14; остаются25runtime-вопросов в3группах. ШестьMCPadd-параметров приняты; MCP name принят; Q-connect-error принят на2/14; Все login route приняты (6случаев;21/21,23/23,25/25PASS); logout-V принят21/21PASS; logout-U принят20/20PASS; logout-private принят23/23PASS; switch-V принят20/20PASS; switch-U принят21/21PASS; switch-private принят23/23PASS; Q-route0, все80вопросов разрешены, далее аудит13auth-параметров/40вариантов, затем приёмка13auth-параметров.

Действующее указание пользователя: **сначала полностью M0, затем M2, M3, M4**.
Оно заменяет прежнюю очередь видимых результатов с приоритетом M4. M1 уже принят.
После M4 действуют обязательства M5–M8 с [уточнённым набором моделей M5](../_bmad-output/specs/epic-6/scope.md). Весь API плагинов сохраняется.

## Активная очередь

26 декабря 2026 года. После E6-A2 приоритет получил отдельный [эпик OCN](../_bmad-output/specs/opencode-native/SPEC.md). Параллельного запуска строк M5 нет. Возврат — E6-A3. Внутренние номера эпиков и бюджеты прежних задач сохраняются.

| Порядок | Этап | Условие перехода |
| --- | --- | --- |
| 1 | M0: baseline-контракты | Приняты все M0.01–64 и итоговая M0.65; полнота подтверждена, обязательные неизвестные границы не скрыты |
| 2 | M2: автономный Rust-агент | После M0: принять M2.01–10 и M2.11, включая paired corpus и live smoke |
| 3 | M3: Session/recovery parity | После M2: принять M3.01–20 и M3.21, включая Instructions/compaction/jobs/replay |
| 4 | M4: инструменты/security | После M3: завершить оставшиеся M4.01–15 и M4.16, используя уже принятую работу |
| 5 — текущий | M5 с E6-A3 после проверки opencode-native, затем M6–M8 | Существующие зависимости, полнота плагинов/потребителей/данных/платформ и переключение сохраняются |

Не переходить к следующему этапу, пока текущий не принят целиком. Внутри этапа
выбирать ближайший незакрытый ID с выполненными зависимостями, доводить один
атомарный результат до приёмки и коммита. Блокирующую зависимость показывать явно;
не менять порядок самостоятельно и не объявлять частичный профиль полным этапом.

**Текущая атомарная задача: M0.31.r06 — итоговая сверка provider/media inventory M0.02.**
[r03 принят](rust-m0r1-combination-reconciliation-status.md); [r02 принят](rust-m0r1-option-reconciliation-status.md); [r01 принят](rust-m0r1-command-reconciliation-status.md):45 canonical/1alias, конечные memberships и scope.
[M0.29 принят](rust-m0r1-option-rules-closeout-status.md); весь M0 остаётся открыт.
[r07 принят](rust-m0r1-option-rule-completeness-status.md):76 записей/250 вариантов/381 вход. Следующий абзац сохраняет checkpoint M0.29.b, не текущие counts.
[M0.29.b принят](rust-m0r1-option-readonly-qualification.json): 23 записи, авторский и независимый прогоны 64/64 PASS, ревью CLEAR; коммит `bcef8310`. Матрица: 869 принятых, 100 открытых, 969 всего. Родитель M0.29 остаётся partial: 97 записей параметров и 2 профиля открыты. Подготовка входных данных M0.29.c ещё не означает приёмку его параметров.
[M0.28 принят](rust-m0r1-framework-globals-status.md):22 captures, versions/completions/wizard/levels/log routing,6residual IDs.
M0.01–29 уже приняты и повторно не реализуются. M0:29 из65 принято,36 остаётся открытыми.
Далее M0.30–65 с учётом зависимостей; [полный перечень](rust-migration-tasks.md).

Для каждой строки [атомарного плана](rust-atomic-plan.md) указан способ получения
эталона: документация → код → тесты → принятые наблюдения → только недостающий запуск.
Результат анализа: ожидаемое поведение, точная версия/ссылка, К/Н, границы и остаток.
Ноль пробелов означает, что новый Original не нужен; это не отменяет проверки Rust.

## Один атомарный цикл

1. Конечный контракт и отдельные implementation/tester briefs со стабильными IDs.
2. Для M0 — [документация, source, существующие тесты и принятые результаты](rust-original-evidence-policy.md).
   Новый Original запуск нужен только для оставшегося конкретного вопроса;
   вывод по исходникам не объявляется наблюдением исполнения.
3. Для M2 и далее — Rust и проверка по установленному эталону; новый запуск
   Original только при пробеле в эталоне. Runtime-эффекты Rust проверяются реально.
4. Требуемые проверки, независимое ревью, акт приёмки, значимый коммит.

Baseline: `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. Принятые доказательства
используются повторно, отсутствующие обязательные случаи остаются открытыми.
Новый код или один успешный тест сами по себе не закрывают задачу.

## Сохранённая работа M4

M4 отложен до принятия M0, M2 и M3. Принятые результаты не отменяются:

- [bash и отдельные pipe](rust-native-shell-status.md);
- [read](rust-native-read-status.md), [glob/grep](rust-native-search-status.md);
- [write/edit](rust-native-write-status.md), [formatter](rust-native-formatter-status.md),
  [patch](rust-native-patch-status.md);
- [file permissions](rust-native-permission-status.md), [Form](rust-native-form-status.md),
  [search permissions](rust-native-search-permission-status.md).

M4.07.c2 не принят. Production checkpoint: `9a1844e885`, docs checkpoint:
`e11978ae05`. Незакоммиченные тесты и уточнения контракта сохранены; их не удалять,
не принимать без проверок и не продолжать как активную очередь. Подробности:
[rust-native-shell-permission-progress.md](rust-native-shell-permission-progress.md).
M4.07.c3, sandbox и прочие незавершённые пункты остаются обязательными.

## Счёт прогресса

193 родительских задачи:42 принято,58 частично,93 открыты. Полностью принят
1 из9 этапов — M1. Изменение очереди не меняет статусы и не увеличивает прогресс.
Дочерние результаты уточняют родительские ID и не прибавляются к193.

## Требование к bash

Сохранить OS subprocess, отдельные stdin/stdout/stderr pipes и принадлежащую
команде process group. Exit/signal/timeout/cancel не должны завершать Rust-агента;
следующий запрос в том же агенте обязан работать. Pipe не объявляется sandbox.

Историческая проверка M0.29.c: входной пакет подготовлен, прогон8/8 PASS; ревью выявило пять пробелов проверяющего кода. По новому правилу сначала сопоставить все вопросы с источниками и выделить необходимый остаток; общий gate подготовки 72 запусков заменён этой сверкой. [Актуальное состояние группы](rust-m0r1-option-auth-mcp-status.md). Принятые M0.29.a/b не переоткрываются.

Текущая зависимость: M0.30.r04 ждёт M0.36; r05 ждёт r04. Следующий исполняемый
M0.31.r06 сверяет принятые r01–r05 и полноту provider/media inventory; весь M0 остаётся открыт.
