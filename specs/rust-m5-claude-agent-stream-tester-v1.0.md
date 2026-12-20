# Claude Agent · поток · tester v1.0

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

Сначала план. Рабочий путь только rust/target/seq-refactor-worktree/rust/e2e/tests/claude-agent-stream/. Только публичный CLI, не читать производство. OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST задаст координатор. Открытие до 70 с. Разрешены публичные записи /tmp/e6s2-public-recordings/{text,tools,utility}.jsonl и публичный драйвер rust/e2e/test_m1b_bridge.py. Сохранить входы в своей тестовой папке. Собственный executable воспроизводит Claude JSONL после соответствующих входов SDK. Пропускать metadata/spawn, привязать request/session/hook callback IDs к текущему initialize. Проверить mcp_response и результаты tools/call до продолжения. На interrupt отвечать success, на EOF завершаться. Команда из rust/e2e — python3 -m unittest discover -s tests/claude-agent-stream -p 'test_*.py' -v. Не запускать кандидата.

## Операционные уточнения

Продукт /home/btnt51/ai/opencode/rust/target/seq-refactor-worktree. Перенести собственные черновики тестов из /home/btnt51/ai/opencode/rust/e2e/tests/claude-agent-stream/ в каталог продукта rust/e2e/tests/claude-agent-stream/, если они остались по старому адресу. Это единственный дополнительный путь к тестам. Единственный разрешённый общий публичный драйвер — продуктовый rust/e2e/test_m1b_bridge.py. Проверки написанных тестов с кандидатом выполняет координатор. Тесты должны запускать BIN bridge с BUN и HOST, создавать локальную программу с путём к выбранной записи внутри своего профиля (нет отдельной переменной выбора записи). Сверять полученные JSONL-события CLI, включая фактический обмен результатами инструментов, а не только правильность записей. CS05 — в копию text перед текстом вставить блок thinking с отдельным индексом, thinking_delta.thinking="FIXTURE_REASONING", затем закрытие блока. Для обрыва завершить программу до finish, для таймаута отложить ответ. Собственные проверки синтаксиса и воспроизведения разрешены.
