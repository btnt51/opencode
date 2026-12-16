# Исполнителю 6-003, v1.1

Изменять только `specs/evidence/rust-m5/6-003/generate.py` и `manifest.json.gz` рядом в управляющем дереве rust-foundation. Другие изменения сохранять. Тесты, reference, продукт, счётчик и задания не менять. Из корня выполнить `python3 specs/evidence/rust-m5/6-003/generate.py --output ABS_PATH` для записи результата. Сообщить о первой ошибке без исправлений. Проверки проводит координатор.

К. Взять 13 inputs из публичного перечня, независимо извлекать данные из принятых артефактов, проверив SHA-256. В M0.33.r07 catalog cells брать sourceCell и sourceRef, selectedWitness целиком, residualID. Для literal cases извлекать /case из refs, в cancel-observation его нет. В scope_refs для route_aliases, variants, provider_bindings, media_handoffs и auxiliary_dispositions взять sourceSections и длины разделов publication1. В AU03-PM-v1.0 protocols.json.gz связать protocolResiduals по original.cellID. Поля current — id, disposition, requiredUnknown, independentSourceAssociatedScenarios, independentSharedComponentScenarios, runtimeTransferToHistorical, facetExecutionCreditFromNavigation, nativeHTTPCompositionScope, limits. Из namedCasePool брать только key, title, source.revision, receipt, boundary, liveCloud. Не копировать text, assertions, losslessCurrentSourcePool. Данные не восстанавливать из хешей. Историческая версия, последующее уточнение и сборка 2.3.2 различны. Н. Публикация перечня не расширяет прежние свидетельства исполнения. Новый Original не нужен.

## Публичный контракт 6-003, M5.03.r000, v1.1

Каталог результата — `specs/evidence/rust-m5/6-003/`. Вход `reference.json` заморожен, SHA-256 `7ff179b2d3900899dc94cd4a48dcdee45d3c6e320e5aba872daa7cd69b03e87b`. Результат — `manifest.json.gz`. Один документ UTF-8, canonical(value) = json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8"). Хеш записи — SHA-256 canonical без LF в нижнем регистре. Документ заканчивается одним LF. gzip level 9, mtime 0, пустое filename.

**P01.** Ровно 20 protocol IDs с префиксом protocol: и суффиксами ai-sdk, alibaba-chat, alibaba-messages, alibaba-responses, anthropic-messages, bedrock-converse, gemini, groq-chat, meta-messages, meta-responses, minimax-chat, mistral-chat, moonshot-chat, open-responses, openai-chat, openai-responses, openrouter-chat, xai-responses, zai-chat, zai-messages. Только ai-sdk имеет kind delegated, прочие native. 220 уникальных ячеек protocol:SUFFIX#FACET. Порядок facets — text.request, text.response, tools.call, tools.result, usage, cache, reasoning, provider.error, continuation, stream.eof, stream.cancel.

**P02.** Сохранить accepted cell ID первым в source_case_ids, затем буквальные case IDs. OpenAI Chat — TX01 для обоих text, TC01 для обоих tools, SC01.EOF для stream.eof и SC01.CANCEL для stream.cancel. Для gemini usage/cache/reasoning — GEMINI_USAGE_CACHE_REASONING_1. Для openai-responses provider.error/continuation — EC01. Только эти 11 ячеек получают literal_case_refs с pointer /case. Старые null сохраняются.

**P03.** Для этих 11 current=null. Для 209 остальных обязательны версии, ограничения и ссылки на именованные случаи, без переноса runtime-результата. Никакого зачёта исполнения по навигации. Все ссылки на случаи и наследование разрешимы. В named_cases ровно объединение двух списков текущих случаев.

**P04.** 95 групп M5.03.r.SUFFIX.GROUP, по пять на каждый native. text включает оба text и stream.eof, tools — оба tools, usage-cache — usage и cache, reasoning-continuation — reasoning и continuation, errors — provider.error и stream.cancel. Ровно одно назначение для каждой из 209 native-ячеек. Единственный handoff передаёт 11 ячеек protocol:ai-sdk владельцу M5.04.

**P05.** Точные ключи и данные. Вершина schema_version=1, document_role="manifest", story="6-003", task="M5.03.r000", evidence_kind="K", runtime_executed=false, rust_qualified=false, revisions, inputs, counts (равно expected_counts), facets, protocols, cells, named_cases, scope_refs, groups, handoffs. Сохранять три версии раздельно. Списки объектов по id, inputs по path, cell_ids и source/shared lists внутри current лексикографически. Остальные вложенные массивы в исходном порядке.

```text
protocols[] = {id,kind}
groups[] = {id,protocol_id,cell_ids}
handoffs[] = {owner,protocol_id,cell_ids}
cells[] = {id,protocol_id,facet,historical,source_case_ids,literal_case_refs,current}
historical = {status,derivation,conditions,reason,inherits_from,owner,source_ref,selected_witness,residual_id}
literal_case_refs[] = {case_id,path,sha256,pointer}
current = null | {residual_id,disposition,required_unknown,source_case_ids,shared_case_ids,runtime_transfer_to_historical,facet_execution_credit_from_navigation,native_http_composition_scope,limits}
named_cases[] = {id,title,revision,receipt,boundary,live_cloud}
scope_refs[section] = {count,ref}
```

Сверить множества ключей и хеши всех protocols, cells, named_cases и записей scope_refs по record_hashes. Дубликаты недопустимы. Никаких исходных текстов или тел тестов.

## Уточнение связей P02 и P03

historical.conditions может быть пустым массивом, historical.reason и current.required_unknown могут быть null. Точные значения проверяются по хешам записей. У каждой ячейки source_case_ids равен [cell.id] или [cell.id, literalCaseID] для выбранной. Буквальный ID разрешается через literal_case_refs этой ячейки. Для SC01.CANCEL это cancel-expectation.json#/case. В named_cases входят исключительно ссылки из current.source_case_ids и current.shared_case_ids. Наследование ссылается на cells. Это три отдельных вида ссылок. Числа selected и delegated равны случайно, так же как числа native и current. Каждую классификацию считать независимо.
