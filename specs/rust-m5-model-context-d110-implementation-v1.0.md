# E6-D12 D110 v1.0 · M5.09.r.experimental.generate.image.error

Дельта к specs/rust-m5-model-context-d109-implementation-v1.0.md. Сохранить общий контракт, изоляцию M4, проверку RPC, журнала, EOF, exit 0 и маркера владельца. Сценарий заменить следующим.

D110-R1. Promise. Проверить SchemaError при n:0, n:1.5, images:[{mime:"image/png",data:"!!!!"}], aspect:"-1:2" по отдельности. Для существующей модели p/m с отсутствующим variant bad проверить _tag:"Generate.InvalidRequestError", field:"model.variant", message:"Variant unavailable for p/m: bad".
R2. При наличии q/missing:image запрос p/missing отклоняется с _tag:"Generate.ModelNotFoundError", providerID:"p", modelID:"missing", message:"Model not found: p/missing". Для p/T, где id и тип T равны chat, video, decision, _tag:"Generate.UnsupportedModelError", соответствующие ID, capability:"image", message:"p/T is a T model, not a image model" с подстановкой T. Эти отказы без HTTP. Для валидной p/m один POST с ответом 401 {"error":{"message":"fixture denied"}} даёт _tag:"Generate.ProviderRequestError", providerID:"p", reason:"authentication", status:401, message:"fixture denied", без retryAfterMs. После каждого отказа успешный запрос.
R3. Сохранить двойной dispose, проверку каталога и владельца.

К по 0cb1d0f04eade50562487292f53f5146cb07734d, дополнительно packages/{schema/src/{prompt,schema},ai/src/{provider-error,route/executor,protocols/utils/media-input}}.ts. Источники D109, 6-011 /tasks/146, зависимость M5.09.r000. Пути production D109, дополнительно только при доказанной необходимости packages/ai/src/{route/executor,provider-error,schema/errors}.ts. Не менять клиент, Protocol, тесты. Проверки отдельно по ID у координатора.
