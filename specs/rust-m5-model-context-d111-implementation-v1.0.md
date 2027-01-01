# E6-D12 D111 v1.0 · M5.10.r.experimental.generate.image.scope

Дельта к specs/rust-m5-model-context-d109-implementation-v1.0.md. Сохранить общий контракт, изоляцию M4, проверку RPC, журнала, EOF, exit 0 и маркера владельца. Сценарий заменить следующим.

D111-R1. Plugin,Rpc из @opencode/plugin/effect, effect, mode effect. Одна исходная PNG даёт POST /v1/images/edits с image:{type:"image_url",url:"data:image/png;base64,..."} без images. Отдельно вернуть {data:[{url:"http://127.0.0.1:PORT/result"}]}. Проверить GET валидных PNG-байтов и результат ровно {images:[{type:"image",data:BASE64,mime:"image/png"}]}.
R2/R3. Вложенный Effect.scoped меняет m на mapped. После штатного выхода проверить каталог и генерацию m до двойного yield* registration.dispose, затем повторный успех. Один маркер вложенной области после выхода, владелец жив до instance.dispose.

К по 0cb1d0f04eade50562487292f53f5146cb07734d, дополнительно packages/{schema/src/{prompt,schema},ai/src/{provider-error,route/executor,protocols/utils/media-input}}.ts. Источники D109, 6-012 /tasks/147, зависимость M5.10.r000. Пути production D109, дополнительно только при доказанной необходимости packages/ai/src/{route/executor,provider-error,schema/errors}.ts. Не менять клиент, Protocol, тесты. Проверки отдельно по ID у координатора.
