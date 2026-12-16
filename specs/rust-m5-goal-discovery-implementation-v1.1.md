# Реализация 6-023 v1.1

Изменять исключительно rust/cli/src в rust/target/seq-refactor-worktree. Сохранять чужие правки. Тесты, брифы и настройки не изменять. Выполнить rustfmt затронутых файлов. Проверки запускает координатор.

Q01–Q02. В 2.3.2 packages/core/src/plugin/goal.ts:41–59,347–445 и plugin/internal.ts определяют отдельную команду и RPC, независимые от состояния цели. Реализовать условия в текущем каталоге. В config/plugin/source.ts и plugin/supervisor.ts порядок документов и записей значим. Строка с минусом выключает, положительное совпадение включает. Объект package добавляет. Селектор точный, * либо префикс с .* на конце. opencode.command владеет init/review, opencode.goal — goal. Поздний opencode.config.command управляет пользовательскими командами, включая замещение.

Q03–Q04. Использовать текущие serve --tui-compat и HTTP. Формы в packages/schema/src/goal.ts, protocol и server handlers RPC. Зарегистрированный get читает существующий Rust-owned KV через родной агент, у него основная БД в EXCLUSIVE. pluginID opencode.goal, ключ session: плюс S. Валидный Goal.State возвращается вместо null. Не открывать второе соединение, не использовать .tui.sqlite для цели и не публиковать служебный способ записи. Никаких заглушек исполнения команды или ожиданий загрузки на сервере. Полный каталог /api/plugin вне этой задачи. Положительные чтения состояний принадлежат следующим результатам. Основания M0.59 r01–03, историческая форма отказа rust-m0r3-rpc-errors/runtime-attempt3/result.json и закреплённый код 0cb1d0f04eade50562487292f53f5146cb07734d. Новый Original не нужен.

## Публичный контракт 6-023 / M5.21.r01 v1.1

**Q01.** В новой сессии без цели видна команда goal с описанием `keep working until an objective is met [pause|resume|clear]` при включённом плагине. Собственного инструмента модели goal нет. Переходы состояния цели, выполнение команды и отрисовка TUI вне этой проверки.

**Q02.** Для каждой строки отдельный ROOT/opencode.json. Прочерк означает отсутствие поля или команды. В столбце commands значение CUSTOM означает {"goal":{"template":"CUSTOM_GOAL\n","description":"CUSTOM_GOAL"}}. Штатное описание из Q01 обозначено builtin.

| plugins | commands | goal | RPC |
|---|---|---|---|
| — | — | builtin | да |
| ["-opencode.goal"] | — | — | нет |
| ["-opencode.goal","opencode.goal"] | — | builtin | да |
| ["opencode.goal","-opencode.goal"] | — | — | нет |
| ["-*"] | — | — | нет |
| ["-*","opencode.goal"] | — | builtin | да |
| ["-opencode.*","opencode.goal"] | — | builtin | да |
| ["-opencode.goal","-opencode.command"] | CUSTOM | CUSTOM_GOAL | нет |
| ["-opencode.config.command"] | CUSTOM | builtin | да |
| — | CUSTOM | CUSTOM_GOAL | да |

GET /api/command возвращает 200, {location:{directory:ROOT,…},data:[…]}. Проверить отсутствие либо ровно одну команду по name=goal и точное описание. Доступность RPC проверяется отдельно.

**Q03.** POST /api/session с {"id":"goal-discovery-session","title":"goal discovery","location":{"directory":"ROOT"}} должен вернуть 200 и data.id равный заданному S. В POST /api/rpc/opencode.goal/get передать {"input":{"sessionID":S}}. При включённом плагине ожидается 200 и ровно {"output":null}. Повторное чтение также пусто. Для {} и {"input":{}} ответ 400 с _tag=RpcError, type=rpc.invalid_input и непустым message. POST /api/rpc/opencode.goal/missing с {"input":{}} даёт 400 и {"_tag":"RpcError","type":"rpc.method_not_found","message":"Unknown RPC method: opencode.goal.missing"}. При выключенном плагине все эти запросы дают 400 и {"_tag":"RpcError","type":"rpc.unavailable","message":"RPC is unavailable: opencode.goal"}. Чтение не создаёт цель и не вызывает модель.

**Q04.** Только в базовом профиле один обычный запрос через POST /experimental/m2/command с Bearer TOKEN. Подставить S и уникальный I. Ответ 200, тот же id и ok=true.

```json
{"id":"p","op":"session.prompt","sessionID":"S","itemID":"I","text":"Reply GOAL_DISCOVERY_OK"}
{"id":"idle","op":"session.awaitIdle","sessionID":"S"}
```

Первый result содержит sessionID=S,itemID=I. Второй null. Собственный loopback-провайдер принимает POST /v1/chat/completions, отвечает текстовым SSE Chat Completions с GOAL_DISCOVERY_OK, finish_reason=stop и [DONE]. В присланных tools присутствует read, отсутствует goal.

**Q05.** Изолированные HOME, XDG, TMPDIR, проект и БД. Пустой ABS_CONFIG_DIR создать заранее. Координатор предоставляет пустой /etc/opencode, абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN и OPENCODE_BRIDGE_HOST. Синтетический OPENCODE_RUST_HTTP_TOKEN из 32–128 букв или цифр. Все пути абсолютные.

```text
BIN serve --db ABS_DB --directory ROOT --base-url http://127.0.0.1:PORT/v1 --model fixture-default --bun BUN --host HOST --port 0 --step-accounting logical --model-route openai-chat --instructions v2 --instruction-config ABS_CONFIG_DIR --tool-policy read --max-steps 1 --timeout-ms 15000 --tui-compat on
```

Дождаться JSON event=ready с url до 70 с. Для /api/* использовать Basic base64(opencode:TOKEN). Клиенту отводится общее окно до 10 с для появления регистрации с опросом каталога и RPC. Возможен временный rpc.unavailable. Закрыть через M2 с Bearer TOKEN и {"id":"close","op":"close"}. Подтверждение {"id":"close","ok":true,"result":null}, выход 0 и отсутствие детей за 10 с до уборки профиля.
