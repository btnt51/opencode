# Claude Agent · поток · implementation v1.0

## CS01. Набор случаев

M5.04.r.claude-agent.stream, операция 9. Девять ячеек protocol:ai-sdk# — text.request, text.response, reasoning, tools.call, tools.result, continuation, usage, cache, stream.eof. Локальный процесс с OPENCODE_CLAUDE_PATH, настоящий Claude Agent SDK 0.3.301 и provider 3.0.19 в Bun, изоляция M4 и только loopback. Никаких пользовательских секретов.

## CS02. Публичный JSONL

BIN bridge --bun ABS_BUN --host ABS_HOST
{"id":1,"op":"open","mode":"effect","directory":"ABS_ROOT","plugins":[]}
{"id":2,"op":"model.create","provider":"claude-agent","modelID":"haiku","settings":{}}
{"id":3,"op":"stream.start","handle":"HANDLE","prompt":[{"role":"user","content":[{"type":"text","text":"Remember the marker COPPER-OTTER. Reply only with that marker."}]}],"maxTokens":512,"timeoutMs":45000}

Успех {id,ok:true,result}, create даёт {handle}, start даёт {stream} до событий {stream,seq,event} с непрерывным seq от 0. Только Claude принимает строку либо LanguageModelV3Prompt и передаёт части V3. Прежние проекции OpenAI и OpenRouter неизменны.

## CS03. Порядок и значения

text.jsonl. stream-start, response-metadata, text-start, text-delta.delta "COPPER-OTT" и "ER", text-end, finish с finishReason.unified=stop, затем один {type:"end",status:"completed"}. Проверить согласованность ID и доступные метаданные. Второй start передаёт полную историю с assistant text COPPER-OTTER и новым user "What was the marker? Reply only with it." без повтора первого запроса в дочернем процессе. В finish.usage.inputTokens значения total/noCache/cacheRead/cacheWrite равны 2729/2/658/2069 и 2756/4/2413/339, outputTokens.total и text 11, reasoning 0.

## CS04. Инструменты

В tools.jsonl три запроса на одном handle. tools — массив {name,description?,inputSchema}, объекты lookup с обязательным key enum a,b и confirm с обязательным массивом строк markers, additionalProperties=false. Клиент получает tool-call с toolCallId, toolName и input в JSON-строке, finish unified=tool-calls и completed end. Следующий start передаёт полную историю с assistant tool-call частями (разобранный input) и role=tool, content из {type:"tool-result",toolCallId,toolName,output:{type:"text",value}}. Вернуть по ID lookup a,b результаты LILAC-HERON и LEMON-IBIS, затем для confirm этих markers результат COPPER-OTTER. Последний ответ COPPER-OTTER, stop, completed. По шагам input total 3484/3704/3819, output total 107/77/11. Инструменты исполняет только клиент.

## CS05. Рассуждения

Добавить отдельный контролируемый thinking block с FIXTURE_REASONING до text. Ожидать reasoning-start, reasoning-delta.delta, reasoning-end перед текстом, без смешивания. Это пример по контракту, не исходное наблюдение.

## CS06. Границы

Обрыв до finish даёт ровно один end failed с error {code:"STREAM_FAILED",message:"Stream failed"}. maxTokens 1–512 (512), timeoutMs 1–45000 (45000), таймаут даёт end failed с TIMEOUT. model.release и close возвращают null, затем EOF и exit 0.

Продукт rust/target/seq-refactor-worktree, bfc2195299fe9e2b6ecf3618535352c8fca35c04. Только rust/bridge-host/ и при необходимости rust/cli/src/main.rs. Настоящий внутренний адаптер с живой сессией на handle, SDK/MCP для результатов и согласование request/response. Не использовать агрегатор utility. Реальный предел maxTokens передавать Claude. Прежние ограничения M1b, без новых тестовых API или эмуляции SDK. Эталон 0cb1d0f04eade50562487292f53f5146cb07734d, packages/core/src/plugin/provider/claude-agent/{claude,tools,language-model}. @modelcontextprotocol/server 2.4.0 доступен локально. Перезапуск, fork, отдельная квалификация abort/resources/errors за границей. Только производство, тесты пишет tester, сборку и запуск проверок делает координатор.
