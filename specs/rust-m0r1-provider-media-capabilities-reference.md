# M0.31.r05 — Public provider/media capabilities, publication5

Попытка5/14, briefs v2/v2.1; source-derived контракт К, без нового Original запуска.
197AIentrykeys/196modules +61integration roots;2418export exposures.
870canonical IDs:798callable operations,56callback contracts,13Effect actions,
3Stream actions. 4952declarations и267Effect/Stream candidates проверены по конечной
области; каждый кандидат имеет ID либо traceable disposition, не whitelist имён.

[Операции](evidence/rust-m0r1-provider-media-capabilities/capabilities5.json) ·
[Сигнатуры](evidence/rust-m0r1-provider-media-capabilities/signatures5.json) ·
[Публичные пути/dispositions](evidence/rust-m0r1-provider-media-capabilities/exposures5.json) ·
[Кандидаты Effect/Stream](evidence/rust-m0r1-provider-media-capabilities/value-candidates5.json) ·
[Привязки43providers/23media](evidence/rust-m0r1-provider-media-capabilities/mappings5.json).

| Declared kind | Direct slots per declaration | Optional |
| --- | --- | --- |
| Inline | body.from,response.decode (2) | — |
| Queued | start.prepare,start.body.from,start.decode,status.path/decode,result.path/decode,cancel.path (8) | prepare/cancel, applicability from accepted r02 |
| Streamed | body.from,frames,initial,step,finish (5) | — |

Media declaration counts:9queued+8stream+6inline=23. Их не смешивать с числом slots.
Direct protocol/provider exposure и related type/context/returned contracts разделены;
достижимость по типам не доказывает membership/implemented support/runtime callgraph.

Effect/Stream actions включают Generation lifecycle, credential loading, transport/
channel consumption+acknowledgement, WebSocket messages/close/direct acquisition,
testing gate acquisition/started/release и registration disposal. Ordinary input data,
callback returns, type signatures, Layer/schema configuration не становятся действиями
автоматически. Interface.execute имеет ID именованного публичного callable member;
анонимные input callback signatures привязаны к enclosing owner/signature.

Public aliases ссылаются на канонические IDs; wrappers не объединяются по сходству
сигнатур. PromiseProviderDomain list/get сохраняют Promise signatures/adapts;
это не runtime alias. SDK create/layer/plugin и configcallbacks включены; unrelated
session/workspace/event/client/workerd domains исключены явно. Унаследованные методы
библиотек не разворачиваются.

20механических проверок PASS. Независимые QA/review ожидаются; их semantic scope
остаётся targeted, отдельно от исчерпывающей serialized/candidate сверки координатора.
Нет фактического runtime/auth/wire/model/install/platform/plugincompatibility PASS.
M0.31 partial; после r05 — r06. M029/65,matrix968/1/969,parents42/58/93 неизменны.
