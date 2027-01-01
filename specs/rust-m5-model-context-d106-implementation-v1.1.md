# E6-D12 D106 v1.1 · M5.09.r.experimental.generate.text.error

Дельта к specs/rust-m5-model-context-d106-implementation-v1.0.md. Остальные требования и проверки сохранены.

D106-R1/R2. Дополнительно зарегистрировать enabled p/c:chat с package:"@opencode/ai/providers/openai-compatible", settings:{baseURL:"http://127.0.0.1:PORT/v1",apiKey:"fixture"}. POST /v1/chat/completions, Bearer fixture, x-opencode-session начинается с ses_, JSON {model:"c",messages:[{role:"user",content:prompt}],stream:true,stream_options:{include_usage:true}}. Успех text/event-stream с пустой строкой между событиями:
data: {"id":"r","object":"chat.completion.chunk","created":1,"model":"c","choices":[{"index":0,"delta":{"role":"assistant","content":"ok"},"finish_reason":null}]}

data: {"id":"r","object":"chat.completion.chunk","created":1,"model":"c","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}

data: [DONE]

Результат {text:"ok"}. Variant bad даёт Generate.InvalidRequestError, field model.variant, message Variant unavailable for p/c: bad, без HTTP. 401 {error:{message:"fixture denied"}} даёт Generate.ProviderRequestError, providerID p, reason authentication, status 401, message fixture denied. 503 с x-should-retry:false и fixture busy даёт ту же категорию с reason overloaded, status 503, соответствующим message. 503 затем успех даёт два одинаковых POST с одинаковым идентификатором сессии, один результат. После отказов проверить восстановление.

К по 0cb1d0f04eade50562487292f53f5146cb07734d. В packages/core/src/{generate,plugin/host}.ts отдельный путь текста для плагинов. Применить resolutionError(ref,"chat",error), retryOneShot, затем providerError(resolved.ref,error) до потери исходной ошибки в UnavailableError. Сохранить HTTP-контракт. Один x-opencode-session через SessionID.create() на логический вызов. К generate.ts:133–171, model-retry.ts:110–137, plugin/host.ts. Без правок тестов. Запуски у координатора.
