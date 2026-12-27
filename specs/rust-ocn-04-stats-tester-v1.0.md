# OCN04-STATS v1.0 · Публичные проверки

Сначала отправь план и дождись ответа. Запуски и сборки выполняет координатор. Только новые Python standard-library tests в `/home/btnt51/ai/opencode/rust/target/seq-refactor-worktree/rust/e2e/tests/native-client-stats/`. Не читать production, чужие тесты, helpers или таблицы. Без introspection и подделки дат или БД. Допустима проверка AST своих тестов.

Отдельные HOME/XDG, БД вне Git-проекта. Только loopback. OPENCODE_DISABLE_FREE_MODELS=1. OPENCODE_RUST_HTTP_TOKEN из 40 случайных букв/цифр. Basic opencode:TOKEN. Готовность stdout JSON event=ready,url не более 90 с. HTTP до 20 с. POST /experimental/m2/command с Bearer token и {"id":"close","op":"close"}. Штатный выход до 10 с, всегда очищать процессы, каналы, каталоги.

```text
$OPENCODE_RUST_BIN serve --port 0 --db TMP/state.sqlite
--directory TMP/project --base-url http://127.0.0.1:PORT/v1 --model fixture
--bun $OPENCODE_BUN --host $OPENCODE_BRIDGE_HOST --tui-compat on
--model-route openai-chat --step-accounting logical --instructions v2
--instruction-config TMP/empty-dir --tool-policy read
--permission-config TMP/permissions.json --max-steps 4
```

Permissions {"projectID":"stats","agentRules":[{"action":"read","resource":"*","effect":"allow"}]}. Пустой каталог инструкций. Основные проверки повторить с --tui-compat coding --tool-policy coding.

- OS01. GET /api/experimental/session/stats?from=F&to=T&project=P&timezone=UTC&tools=detail →200 {data:StatsInfo}. Все query необязательны. Поля range:{from,to}, sessions, subagents, prompts, steps, tokens:{input,output,reasoning,cache:{read,write}}, cost, tools, activeDays, streak, activity, models.
- OS02–03. POST /api/session {location:{directory:ABS_PROJECT}} →200 {data:session}. POST /api/session/{S}/prompt {text,resume:true}, дождаться POST /api/experimental/session/{S}/wait →204. Читать GET /api/session/{S}/message?order=asc&limit=200. Свой /v1/chat/completions отдаёт SSE chunks, finish_reason, usage frame и [DONE]. Пример usage успешного вызова
```json
{"prompt_tokens":10,"completion_tokens":4,"total_tokens":14,"prompt_tokens_details":{"cached_tokens":3,"cache_write_tokens":1},"completion_tokens_details":{"reasoning_tokens":2},"cost":0.25}
```
Один шаг даёт 6/2/2/read3/write1 и стоимость 0.25. Отдельно reported cost=0, отсутствующие usage и стоимость. Цены каталога только для предоставленной координатором доступной модели. Создать две сессии с read {path:"file.txt"} существующего и отсутствующего файла, каждая с последующим ответом. 2 sessions, 2 prompts, 4 assistant steps, 2 вызова инструмента, один succeeded, другой failed. При четырёх одинаковых usage ожидается 24/8/8/read12/write4. Пустая сессия и пустой child через {parentID:ROOT} счётчики не увеличивают.
- OS04–05. Интервал [from,to) выбирает message.time.created. Реальные публичные timestamps. Проверить включение нижней и исключение верхней границы, включающий и заведомо исключающий интервал. Default from — earliest подходящее сообщение, пустой default from=to. UTC и IANA сдвиг меняют только календарную группировку. Activity отсортирована, activeDays и максимальный streak соответствуют дням assistant. Models — provider/id/variant, суммы и сортировка по total tokens. Tools none без totals, summary с totals, detail также usage по убыванию calls. P50 — медиана completed−(ran??created), без длительностей отсутствует.
- OS06–07. Проверить неизвестный project, реальный project, неизменность GET и равенство после restart. Неверный диапазон from≥to, число, timezone, tools дают 400, без авторизации 401. Python из rust/ посредством python3 -B -m unittest discover -v -f -s e2e/tests/native-client-stats -p 'test_*.py'. Настоящий CLI запускает координатор.

### Формат строк отчёта OS04–05

- activity содержит объекты {date:"YYYY-MM-DD",steps:2}.
- models содержит {model:{providerID:"rust",id:"fixture"},steps:2,tokens:{input:12,output:4,reasoning:4,cache:{read:6,write:2}},cost:0.5}. У model необязательное поле variant.
- tools с mode:"none" не содержит других полей. При mode:"summary" добавлены totals вида {calls:2,succeeded:1,failed:1,unfinished:0}. При mode:"detail" есть также массив usage с записями {name:"read",calls:2,succeeded:1,failed:1,unfinished:0,durationP50:17.5}. Это примеры формы. Длительности получать из фактических времён. Без наблюдений durationP50 у инструмента отсутствует.

### Операционное уточнение OS02–05

В GET message массив data содержит сообщения с type, id и time.created в мс. У assistant в content инструмент вида {type:"tool",id:"read-ok",name:"read",state:{status:"completed",input:{path:"value.txt"}},time:{created:1000,completed:1025}}. У отсутствующего файла статус error. Создать value.txt с одной строкой в проекте, оставить отсутствующим missing-UNIQUE.txt. Одинаковое правило read для обоих путей.

Первый поток ответа включает choices[0].delta.tool_calls с index, id, type "function", function.name "read" и function.arguments в виде строки JSON с path. Затем finish_reason "tool_calls", отдельный кадр с choices:[] и usage из примера, [DONE] и закрытие потока. Следующий HTTP-запрос включает tool_call_id. Завершить его ответом с текстом, finish_reason "stop" и собственным usage. Каждую запись SSE заканчивать пустой строкой. Пустая дочерняя сессия не считается. После доставки prompt и одного ответа в ней subagents и steps увеличиваются на один, prompts не меняется.

### Формат периода OS01–02

Оба входных параметра from, to и обе границы в ответе — Unix epoch milliseconds. В JSON это числа. При неявном from он равен min(message.time.created) подходящих user/assistant строго раньше to с учётом project. На пустом профиле запрос без from даёт 200 и range.from = range.to. Переданные явно from ≥ to дают 400.

### Чтение при активном шаге OS02–03

В coding удерживать локальный поток после первой дельты, опубликовать session.step.started и проверить GET stats с timezone=Europe/Moscow до завершения поставщика. Один дополнительный шаг без дополнительного расхода. Затем POST /api/experimental/session/{sid}/interrupt с {} даёт 200. Освободить провайдера, дождаться wait 204, проверить доступность истории и следующего prompt. Ограничить ожидание, всегда освобождать поставщика при cleanup.

### Завершённый вызов до ожидания инструмента OS02–03

В отдельном профиле coding с ask для read завершить полный SSE-ответ поставщика с tool_call, расходом из примера, [DONE] и EOF. Дождаться GET /api/session/{S}/permission с ожидающим запросом. POST /api/session/{S}/interrupt?resume=false возвращает 200 и interrupted:true. После wait 204 в истории должен сохраниться соответствующий инструмент со статусом error и ошибкой aborted. Учитывается 1 шаг, 6/2/2/read3/write1 и 0,25 USD, без второго вызова модели. После штатного restart повторить GET истории и stats за тот же фиксированный период. Проверить идентичность ID, времени и сумм. Старую БД OCN-03 проверяет координатор.
