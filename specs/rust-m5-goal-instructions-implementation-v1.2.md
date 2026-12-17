# Реализация 6-042 / M5.21.r02 v1.2

Зависимость M5.21.r01 принята. Реализовать фактическую передачу инструкций цели модели через существующие публичные Session/command API. Rust владеет состоянием цели и порядком контекста.

**GI01.** В [публичном образце](evidence/rust-m5/6-042/public.json) сохранены последовательности запросов. Полные сообщения без system сравниваются с учётом ролей, пробелов, экранирования и LF. Отдельный запрос на сжатие из Н исключён из этих пяти, поскольку Native получает ту же сводку через реальный hook.

В GI01 использовать URL с суффиксом /v1. Ожидаемые 4, 5 и 6 запросов модели включают 2, 3 и 3 основных вызова соответственно. Проверка цели не считается дополнительным шагом основного исполнения. Не добавлять искусственные resume или новые Session для обхода лимита. Для штатного M2 close использовать Bearer.

**GI02.** Последовательность первой сессии — выполнение, проверка, продолжение и проверка. Удалять пробелы по краям и парные кавычки. Экранировать &, <, >, сохранять буквальное `${feedback}` внутри цели. Проверяющий получает текущую переписку и собственное последнее сообщение user. Его инструкция и ответ не попадают в последующие запросы исполнителя или историю.

**GI03.** При удержанном первом ответе принять compact и пользовательский ввод, оба steer. Применяется неизменённый Effect-плагин. Следующий запрос на выполнение содержит сводку, напоминание и Carry on в этом порядке. Во время проверки цели временное напоминание отсутствует. Новое продолжение возвращает блок цели, поэтому напоминание больше не нужно.

**GI04.** Хранить состояние активной цели и две инструкции synthetic с согласованным goalID. Описание есть только у первой. Сохранять обычные ответы и историю сжатия.

**GI05.** Изменять только rust/cli/src/**, необходимое в rust/bridge-host/ и точные копии четырёх шаблонов в rust/cli/assets/goal/*.txt. Рабочее дерево rust/target/seq-refactor-worktree. Runtime не читает evidence. Использовать текущую модель и механизм сжатия, без второго Core backend, ручной записи стартовых данных в БД или диагностических API. Нужна обработка continue/done для получения эталонной последовательности. Полная приёмка durable complete/blocked/error, лимитов, watchdog и restart остаётся 6-054/055. Сохранить M4 и goal-discovery.

К задаётся ревизией `0cb1d0f04eade50562487292f53f5146cb07734d`, packages/core/src/plugin/goal.ts и goal/*.txt, тестами и M0.59. [Полное наблюдение](evidence/rust-m5/6-042/reference.json.gz) уже получено. Тесты, сборку и финальные проверки координирует основной агент. Проверить формат изменённых файлов.

**Уточнение GI03, GI04 и GI06.** См. публичные требования к порядку двух элементов и видимой истории ниже. Ограничить продолжение цели по исходным MAX_STALLS, MAX_ROUNDS и usedTools в goal.ts. Отдельные запуски сбрасывают счётчик шагов исполнения. Без общей границы серия continue не остановится. Три последовательных раунда без вызовов инструментов приводят к остановке продолжения, общий предел цели равен 50 продолжениям. Основание — [M0.59.r03](rust-m0-59-r03-goal-continuation-limits-qualification.json) и исходный тест pauses when rounds keep passing without tool calls. Новое наблюдение Original не требуется.

Соблюдать диапазон 1–4 согласно [M2G](rust-m2g-tester-brief.md). Бюджет самой цели и ограничение GI06 сохраняются.

## Публичный контракт 6-042 / M5.21.r02 v1.2

Новые тесты только `rust/e2e/tests/goal-instructions/`. Использовать публичные HTTP/CLI, локальную модель и безопасный JSON `OPENCODE_TEST_GOAL_INSTRUCTIONS`, SHA-256 `821d0ec27837eda13931e8a7c2ab4af4753a34e9ed53b7a92e38dd5143cc8b9e`.

**GI01. Запуск.** Все переменные путей абсолютные. Предоставлены `OPENCODE_RUST_BIN`, `OPENCODE_BUN`, `OPENCODE_BRIDGE_HOST`, `OPENCODE_TEST_PLUGIN_ROOT`, `OPENCODE_TEST_EFFECT_ROOT`. Свежие ROOT, DB, HOME/XDG/TMPDIR. EMPTY_DIR существует. В ROOT/opencode.json записать

```json
{"compaction":{"auto":false,"background":false,"keep":{"tokens":0}}}
```

```text
BIN serve --port 0 --db DB --directory ROOT --base-url LOOPBACK_V1_URL --model goal-model --bun BUN --host HOST --tui-compat on --model-route openai-chat --tool-policy none --max-steps 4 --step-accounting logical --instructions v2 --instruction-config EMPTY_DIR
```

Токен OPENCODE_RUST_HTTP_TOKEN — 32–128 букв/цифр. Ready ≤70 с, HTTP timeout 10 с. Для `/api/*` использовать Basic `opencode:TOKEN`, без Origin. Локальный `/v1/chat/completions` сохраняет реальные JSON-запросы и выдаёт `requests[].response` как текст SSE, finish `stop`, `[DONE]`.

В GI01 использовать URL с суффиксом /v1. Ожидаемые 4, 5 и 6 запросов модели включают 2, 3 и 3 основных вызова соответственно. Проверка цели не считается дополнительным шагом основного исполнения. Не добавлять искусственные resume или новые Session для обхода лимита. Для штатного M2 close использовать Bearer.

**GI02. Первый сценарий.** POST `/api/session` с собственным title → 200, SID из `data.id`. Дождаться регистрации команды goal. POST `/api/session/{sid}/command`

```json
{"name":"goal","text":"CASE.text"}
```

Подставить значение из fixture. Ответ 204, нулевое тело. Удержать первый ответ для GI04. Ожидать ровно четыре запроса. Для каждого удалить только сообщения `role:"system"` и спроецировать остальные на `{role,content}`. Массив должен точно равняться `CASE.requests[i].messages`. Сохранить пробелы, границы сообщений и порядок.

**GI03. Второй сценарий.** Свежая Session. Дополнить argv

```text
--plugin-mode effect --plugin ABS_ACCOUNTING_PLUGIN
```

Использовать неизменённый публичный `rust/e2e/tests/m3-compaction-accounting/accounting-effect.ts`, SHA-256 `ceaa1d506623b4faca5575294d706643205bb0d7353506987b03987509b5ad33`. Разрешено копирование с проверкой SHA и подготовка импортов через предоставленные plugin/effect roots. В ROOT/.accounting-config.json записать

```json
{"observations":"ABS_OWN_LOG","supply":true,"result":{"summary":"CASE.summary"}}
```

Удержать первый ответ SSE. POST `/api/session/{sid}/compact` с `{"delivery":"steer"}` → 200. Затем POST `/api/session/{sid}/prompt` с `{"text":"Carry on","delivery":"steer","resume":false}` → 200. Проверить GET `/api/session/{sid}/inbox`. В data два элемента с разными непустыми id в порядке compaction → user. У обоих sessionID равен SID и delivery=steer, у user поле payload.text равно Carry on. Только затем закончить первый ответ. Ожидать ровно пять запросов, сравнение полное, как GI02. Отдельного запроса summary к модели не ожидается.

**GI04. Наблюдения.** При удержанном ответе POST `/api/rpc/opencode.goal/get` с `{"input":{"sessionID":SID}}` → 200, `output.objective=CASE.objective`, `output.status="active"`. Перед финальным чтением истории дождаться всех ответов и `/api/session/active` с `data:{}`. GET `/api/session/{sid}/message?order=asc&limit=100` содержит две `type:"synthetic"` записи цели. Их `{text,description?}` точно равны `CASE.synthetic`. Поле description у продолжения отсутствует. `metadata.source="goal"` и одинаковый непустой goalID. Напоминание, запросы проверки цели и ответы на них в формате JSON в истории отсутствуют. Во втором сценарии проверить Carry on и завершённое сжатие. Первоначальная инструкция остаётся в HTTP-истории после сжатия, хотя в новом контексте модели её нет.

**GI05. Завершение.** Watchdog каждого сценария 35 с. Штатный Native close ≤10 с, exit 0, удаление созданного профиля до внешней уборки. Не квалифицировать жизненный цикл complete/blocked или выполнять инструменты.

Из `rust/e2e`

```text
python3 -m unittest discover -s tests/goal-instructions -p 'test_*.py' -v
```

**GI06. Конечный сценарий без инструментов.** В новой Session запустить goal с собственным коротким текстом. Модель выдаёт ровно шесть ответов, чередуя выполнение и проверку цели.

| Выполнение | Проверка |
|---|---|
| `STALL_WORK_1` | `{"verdict":"continue","reason":"Two tests fail."}` |
| `STALL_WORK_2` | `{"verdict":"continue","reason":"One test fails."}` |
| `STALL_WORK_3` | `{"verdict":"continue","reason":"The lint step fails."}` |

После третьей проверки требуются idle, пустой inbox и отсутствие четвёртого раунда. Публичный goal/get возвращает `status:"paused"` и `reason:"Not making progress: The lint step fails."`. В истории остаются начальная инструкция и два продолжения. Третье продолжение и сообщения проверяющего отсутствуют. Любой дополнительный запрос считается ошибкой. Сохраняются watchdog 35 с и штатный cleanup. Исходные два сценария и их эталонный файл не менять. Другие условия жизненного цикла здесь не квалифицируются.
