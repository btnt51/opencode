# A15-1,2 · дополнение v1.1 · Original

План сначала. На этом этапе только rust/target/seq-refactor-worktree/rust/e2e/tests/agent-context/original-scope.test.ts. Не читать исходники продукта и тестового окружения. Два Bun case с точными названиями
- Effect agent transform and default restore after normal scope
- Effect agent transform and default restore after failed and interrupted scopes

Разрешённый интерфейс тестового окружения
```ts
import { expect } from "bun:test"
import { Effect } from "effect"
import { testEffect } from "../../../packages/core/test/lib/effect"
import { Plugin } from "@opencode/core/plugin"
import { PluginHost } from "@opencode/core/plugin/host"
import { PluginTestLayer } from "../../../packages/core/test/plugin/fixture"

const test = testEffect(PluginTestLayer).live
```
Каждый case возвращает Effect.gen. Внутри const plugins = yield* Plugin.Service и const ctx = yield* PluginHost.make(plugins, "fixture.a15.original-scope"). Использовать публичные Effect, ctx.agent.transform/list/reload и синхронный AgentEditor. Постоянный transform создаёт видимых primary first/second через editor.update и выбирает first через editor.default. В отдельной области временный transform создаёт temp и выбирает second. Внутри проверить наличие temp и second первым в (yield* ctx.agent.list()).data. Считать вызовы временного callback.
Первый case закрывает область нормальным выходом. Второй по отдельности проверяет ошибку "A15 observed scope failure" с перехватом и прерывание ожидающей fiber после подтверждения регистрации. После каждого закрытия проверить отсутствие temp, first первым, сохранность обоих постоянных агентов и возможность reload. Счётчик временного callback после закрытия и reload не увеличивается. Контрольный финализатор области один раз. Проверить текст ошибки и дождаться interrupt. Без ручного dispose. Не запускать, staging и выполнение неизменённого файла у координатора.
