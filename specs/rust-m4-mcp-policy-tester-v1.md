# 5-036 / M4.10.r02 — публичный контракт v1

Сначала представить план. Изменяемая область — `rust/e2e/tests/native-mcp-policy/`. Документированный public Agent alias и уже существующие public fixture helpers m3-mcp-guidance. Координатор предоставляет fresh project, artifacts и binaries в loopback-only namespace.

**MCPPOLICY01.** Logical Agent с instructions v2. Project config объявляет локальный owned remote `echo` на `http://127.0.0.1:PORT/mcp`, OAuth false, codemode false, protocol legacy, и tool permission явно разрешает `echo_echo`. Передать `--mcp-policy ABS_JSON` вне project с `{"enabled":true,"allow":["echo"]}`. В provider schema и model tool call используется `echo_echo`, в MCP `tools/list` и `tools/call` имя `echo`. Проверить initialize/catalog, один вызов с `{message:"MCP_ALLOWED"}`, `Echo: MCP_ALLOWED` в history/continuation, assistant `MCP_DONE` и закрытие MCP session.

**MCPPOLICY02.** С `{"enabled":true,"allow":[]}` provider нормально завершает prompt ответом `MCP_UNAVAILABLE`. Echo schema, instructions и result отсутствуют. До reap ноль accepts/requests на owned MCP listener. Невалидный либо нечитаемый явный profile даёт INVALID_ARGUMENTS до исполнения. Без флага исходную работу проверяет существующая positive regression.

**MCPPOLICY03.** Только собственные listeners/project, synthetic данные и private net/PID. Capture до assertions, cleanup закрывает Agent, readers/pipes и оба listeners. Проверить unchanged fixture и profile и сохранить primary failure.

Использовать публичные create, admit-only prompt, resume и history. Координатор выполняет runtime и сверяет подтверждённое Original наблюдение. Tester выполняет static/AST. Public status API и cancellation не входят в этот тест.
