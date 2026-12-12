# 5-035 / M4.10.r01 — публичный контракт v1.1

Сначала представить план. Изменяемая область — `rust/e2e/tests/native-provider-policy/`. Документированный public Agent alias. Координатор предоставляет fresh project, artifacts и binaries в loopback-only namespace. Публичный CLI `agent --step-accounting logical --model policy-model --provider-policy configured|disabled`, обычный HTTP OpenAI-compatible endpoint. Без флага применяется configured.

**PROVIDER01.** Owned fake provider возвращает `PROVIDER_ALLOWED`. При configured выполнить публичные create, admit-only prompt, resume и history. Проверить один фактический HTTP model request с synthetic authorization, успешный resume с result null и точный assistant text в истории. Проверить такой же обычный запрос без нового флага.

**PROVIDER02.** `session.create {sessionID}` и `session.prompt {sessionID,itemID,text,resume:false}` успешны при disabled. `session.resume {sessionID}` даёт `ok:false,error.code:"PROVIDER_DISABLED"`. `session.history {sessionID}` возвращает исходный user input, `result.lastExecution.status:"failed"` и точный `result.lastExecution.error:{"type":"provider.no-route","message":"Model unavailable: native/policy-model"}`. Assistant/tool records отсутствуют. Повторный запуск с тем же DB сохраняет результат. За всё время жизни обоих disabled Agent endpoint имеет ноль TCP accepts и HTTP requests. Retry отсутствует.

**PROVIDER03.** Только synthetic credential и локальные owned fixtures. Сохранять sanitized evidence до assertions. Cleanup закрывает Agent, readers/pipes и listener/handlers. Сохранить primary failure при ошибке persistence. Проверить неизменность project.

Tester выполняет static/AST. Координатор выполняет runtime и сверяет подтверждённое Original наблюдение. Прежние logical provider, plugin/client и bridge проверки выполняет координатор.
