# M5.04.r.claude-agent.models · публичное задание v1.1

Сначала отправить план. Писать только rust/target/seq-refactor-worktree/rust/e2e/tests/claude-agent-models/. Использовать только публичные HTTP/CLI, свои локальные исполняемые файлы и разрешённые записи. Не читать производство, не применять интроспекцию, не получать ожидания из кандидата. Координатор выполняет запуск.

**CM01.** Проверить сохранение правильного адаптера, передачу wire model и отсутствие необходимого SDK. core-stock:181,186 и provider-stock:69,73 связываются с этими сценариями. Ошибка отсутствующего SDK не обязана совпадать с ошибкой общего загрузчика. core-stock:180,182–185 относятся к сторонним пакетам и учитываются только как эталонные. Переданных ячеек нет.

**CM02.** Абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST, OPENCODE_TEST_HOST_NO_SDK предоставит координатор. Настоящий SDK 0.3.301 с provider 3.0.19. Использовать отдельные HOME/XDG/TMPDIR/DB/ROOT, только loopback и синтетический OPENCODE_RUST_HTTP_TOKEN (32–128 букв/цифр). Исполняемый файл теста выбирается через OPENCODE_CLAUDE_PATH. Разрешены публичные записи /tmp/e6s2-public-recordings/{startup,startup-logged-out,utility}.jsonl для вывода формата и собственных локальных ответов. Тест должен работать без этой папки. Протокол newline JSON, на control_request отвечать control_response с тем же request_id. Поддержать initialize, set_model, get_context_usage, EOF. Для discovery использовать версию 2.1.302, подписку и модели default, sonnet, haiku, rawMaxTokens:1000000. Не заменять SDK.

BIN serve --db ABS_DB --directory ROOT --base-url http://127.0.0.1:PORT/v1 --model fixture-default --bun BUN --host HOST --port 0 --tool-policy none --timeout-ms 15000 --max-steps 1 --tui-compat on

Ready {event:"ready",url:URL} до 70 секунд. Для /api/* Basic opencode:TOKEN.

**CM03.** Без подключения нет Claude-моделей и запусков executable. POST /api/integration/claude-agent/connect/external {"methodID":"claude-login"} → 204. Опрос GET /api/model до 70 секунд, 200 {location,data}, location.directory=ROOT. Полные записи без default. Входные имена, modelID=id, time.released=0, status=active, enabled=true, limit:{context:1000000,output:0}, capabilities:{tools:true,input:["text","image","pdf"],output:["text"]}, cost:[], haiku family=claude-haiku. Варианты в исходном порядке, например {"id":"high","settings":{"effort":"high"}}. Неизвестный context=200000. Сохранённый context переживает отчёт без context и повторный старт без запуска Claude. Холодные ответы могут быть неполными, не объединять снимки.

**CM04.** Внешний OPENCODE_CONFIG с providers.claude-agent.package="aisdk:@opencode/claude-agent" и models.alias.modelID="wire-model" внутри этого провайдера. POST /api/experimental/generate/text {"prompt":"UNIQUE","model":{"providerID":"claude-agent","id":"alias"}} → 200 {"data":{"text":"OWN_ANSWER"}}. Проверить выбранный wire-model и свой ответ executable. Менять alias, wire-model и ответ во втором сценарии.

**CM05.** GET /api/integration/claude-agent → {location,data}, data.connections[].status.status="needs_auth", поле message точно по сценарию. Секреты исключены.

- Claude Code is not installed. Install it, then run `claude auth login`.
- Claude Agent SDK isn't installed. Install @anthropic-ai/claude-agent-sdk to use Claude Agent.
- Claude Code is not logged in. Run `claude auth login` in a terminal.

Закрытие Bearer TOKEN, POST /experimental/m2/command {"id":"close","op":"close"} → {"id":"close","ok":true,"result":null}, exit до 10 секунд. Из rust/e2e команда python3 -m unittest discover -s tests/claude-agent-models -p 'test_*.py' -v.

## Уточнение запуска O1

Читать ready с LF из stdout BIN. Передавать OPENCODE_CONFIG и OPENCODE_CLAUDE_PATH в окружении BIN. Холодные снимки проверять отдельно и повторно после стабилизации. Для повторного подключения версия 2.1.256 без contextWindow, затем перезапуск с тем же профилем. Сравнить прежние лимиты и новую модель. В сценарии выбора отдельный профиль, argv тестовой программы содержит --model=wire-model или пару --model wire-model. Для отсутствующего Claude исключить его из PATH и не задавать OPENCODE_CLAUDE_PATH. Для отсутствующего SDK использовать рабочую программу и OPENCODE_TEST_HOST_NO_SDK. Для выхода из аккаунта задать tokenSource none без apiKeySource. Локальные записи startup, startup-logged-out и utility воспроизводить с текущими request_id.
