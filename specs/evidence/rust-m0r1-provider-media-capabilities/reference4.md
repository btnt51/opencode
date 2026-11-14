# M0.31.r05 — Public provider/media capability IDs

Попытка4/14; неизменённые данные publication3 и15проверок переиспользованы по SHA256. Исходный контракт К; новый Original не нужен для этого inventory.
197AIentrykeys/196modules +61integrationroots. Полные API SDK/session не включаются.
856canonical IDs;4952declaration dispositions;795shared signatures;2418export exposures.

[Операции](evidence/rust-m0r1-provider-media-capabilities/capabilities3.json) ·
[Сигнатуры](evidence/rust-m0r1-provider-media-capabilities/signatures3.json) ·
[Публичные пути и dispositions](evidence/rust-m0r1-provider-media-capabilities/exposures3.json) ·
[Привязки43providers/23media](evidence/rust-m0r1-provider-media-capabilities/mappings3.json).

| Media kind | Прямые contract slots | Optional |
| --- | --- | --- |
| Inline | body.from, response.decode (2) | — |
| Queued | start.prepare, start.body.from, start.decode, status.path/decode, result.path/decode, cancel.path (8) | prepare/cancel; наличие в конкретном adapter по принятому r02 |
| Streamed | body.from, frames, initial, step, finish (5) | — |

Прямые действия отделены от related type/returned/context contracts. Связь по типам
не означает membership, исполнение или implemented support. Для провайдера direct
module/namespace exposures и related contracts раздельны; алиасы ведут к каноническому
ID, отдельные wrappers не объединяются по сходству сигнатур.

Generation constructor/refresh/result/await/cancel/events — callable operations;
Route.status/result/optional cancel — effect-actions; pollHint — callback-contract.
PromiseProviderDomain list/get имеют Promise-сигнатуры и adapts-связь с ProviderApi,
не runtime alias. SDK plugin/create/layer и callback key/configure учтены; session/
workspace/event/client и workerd façade исключены явно.

Схемы/config/data constructors, type aliases, обычные значения и namespace containers
имеют dispositions. Унаследованные dependency/Object/Effect методы не разворачиваются.
Static TypeScript library читала декларации; Original-модули не импортировались.
Никакого runtime/auth/wire/model/install/platform/plugincompatibility PASS нет.
15механических проверок PASS — отдельное доказательство; независимые QA/review ещё
нужны и остаются targeted semantic review, не all-source manual proof.
M0.31 partial; после приёмки r05 — r06. M029/65, matrix968/1/969, parents42/58/93.
