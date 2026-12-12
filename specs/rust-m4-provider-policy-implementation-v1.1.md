# 5-035 / M4.10.r01 — реализация v1.1

Кандидат `f924e6748c06aa57195099f91792cd9688b5467b`. Native JSONL Agent и logical HTTP OpenAI-compatible provider. Флаг `--provider-policy configured|disabled`. Без флага применяется configured.

**PROVIDER01.** Режим configured допускает фактический запрос к единственной локальной модели `policy-model` и возвращает точный ответ `PROVIDER_ALLOWED`. Явный configured и прежний запуск без флага сохраняют normal history/transport behavior.

**PROVIDER02.** Disabled запрещает подготовительные операции провайдера и transport до соединения. Session create и admit-only prompt остаются успешными, `session.resume` возвращает `error.code:"PROVIDER_DISABLED"`. `session.history` сохраняет user input, `lastExecution.status:"failed"` и `lastExecution.error:{"type":"provider.no-route","message":"Model unavailable: native/policy-model"}`. Формировать message с выбранной моделью. Assistant/tool records и retry отсутствуют. Повторный запуск с тем же DB сохраняет terminal outcome. Явный флаг в неподдержанном режиме получить typed startup error до исполнения.

**PROVIDER03.** Контрольный запуск использует synthetic credential, owned listener, отдельные profiles/DB, namespace с loopback без внешних маршрутов. Сохранить подтверждения фактического запроса, нуля accepts/requests при disabled, неизменности fixture и полного cleanup.

Original: pinned `0cb1d0f04e…` в `packages/schema/src/config/sandbox.ts`, `packages/core/src/config/plugin/policy.ts`, `session/runner/model.ts` и `session/to-session-error.ts`. Прямое наблюдение `rust/target/epic5-5-035-a1/original-provider-policy.json` подтверждает configured с одним запросом и assistant text. Disabled исключает модель, допускает create/prompt, сохраняет user и idle failed с точной ошибкой. Assistant отсутствует, соединений 0. Native использует durable lastExecution для эквивалентного idle outcome.

Allowed production paths — `rust/cli/src/agent.rs`, `rust/cli/src/agent/logical.rs`, `rust/cli/src/agent/execution.rs` и необходимый публичный CLI help. Guard до provider preparation/transport. Сохранить ordinary failure path и существующий claim/recovery fingerprint для configured. Не менять shell network owner, MCP, cancel, URL filtering, redirect/proxy или TS SessionRunner.

Обязательны focused public Native, unchanged plugin-instance selection/cleanup и reference-guidance client, logical provider regression, bridge typecheck, Rust fmt/build/test/clippy, canonical check и ревью. Тестовый владелец работает отдельно в `rust/e2e/tests/native-provider-policy/`.
