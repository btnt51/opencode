# Исполнителю документации 6-006 v1.0

Создать только generate.py и manifest.json.gz внутри каталога результата в управляющем дереве rust-foundation. Другие изменения сохранять. Тесты, входы, reference, приложение и задания не менять. Сначала прочитать три входа из reference.inputs и сверить SHA-256. К. Из принятого M0.34.r05 catalog взять routes, соединить по id с stream.cards (catalog id равен card.identity), проверить равенство selectedCaseProjection и карточки из stream. В au03.mediaResiduals связать original.routeID с id каталога. Индексы определять в первичных массивах до сортировки. Данные и хеши извлекать независимо из исходных актов. Н. Новый Original не нужен для перечня. Исходные свидетельства остаются в своих границах. Из корня выполнить один раз `python3 specs/evidence/rust-m5/6-006/generate.py --output ABS_PATH`. Удобочитаемый многострочный код. При первой ошибке остановиться. Сравнения и запуск тестов выполняет координатор.

## Публичный контракт 6-006 M5.06.r000 v1.0

Каталог — `specs/evidence/rust-m5/6-006/`. Вход reference.json, SHA-256 `0c7a6473ea1d51502f979e47753a6e33f4f99f5ea52c10a4b02ef18e79034d05`. Выход manifest.json.gz. gzip level 9, mtime 0, без имени, JSON UTF-8 по json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False), один конечный LF. Хеш записи — SHA-256 этих байтов без LF.

Вершина содержит ровно schema_version=1, story="6-006", task="M5.06.r000", evidence_kind="K", runtime_executed=false, rust_qualified=false, revisions, inputs, counts (=expected_counts), routes, cases, operations, applicability. Сортировать все записи по уникальным id, case_ids лексикографически. Все ссылки ref — {input_id,pointer,sha256}, причём sha256 вычислен по каноническому значению поля (ключ field_hashes равен input_id+"#"+pointer). Даже null или [] имеют ссылку с хешем, не заменять ссылку пустым значением.

**S01.** В routes ровно восемь {id,model_id,kind:"stream",case_id,runtime_case_id,contract_ref,runtime_ref,variants_ref}. Полные ID — media:SUFFIX. В таблице приведены SUFFIX, модель, case_id, индекс i в stream и индекс j в catalog.

```text
cartesia-speech sonic-3 MS01 0 2
deepgram-speech aura-2-thalia-en MS02 1 3
elevenlabs-speech eleven_flash_v2_5 MS03 2 5
google-speech gemini-3.1-flash-tts-preview MS04 3 9
google-transcription gemini-3.5-transcribe MS05 4 10
openai-images gpt-image-1.5 MS06 5 13
openai-speech gpt-4o-mini-tts MS07 6 14
openai-transcription gpt-4o-mini-transcribe MS08 7 15
```

Контракт — stream /cards/i. Остальные две ссылки — catalog /routes/j/runtime и /routes/j/variants. runtime_case_id из runtime.caseID, только у openai-speech это MS07.CANCEL (попытка 3), у остальных null. Общий механизм отмены не расширяет это наблюдение.

**S02.** 64 cases {id,route_id,field,ref}. ID = route_id+"#"+field. Ссылки полей model/request/framing/decoder/result/end/error/cancel указывают соответственно на stream /cards/i/{model,request,response,events,result,normalEnd,negative,cancellation}. В framing и error сохраняется целый объект, включая полное условие отрицательного сценария.

**S03.** 32 operations {id,route_id,case_ids}. Для каждого SUFFIX четыре операции M5.06.r.SUFFIX.OP. Обязательны полные case IDs.

```text
frames model request framing decoder result
termination model request framing decoder result end error
cancel model request framing cancel
errors model request framing error
```

**S04–S05.** Все 23 applicability {id,route_id,kind,included,disposition,historical_runtime_transfer:false} дополнены десятью ссылками ниже. Включены только восемь stream с disposition current-exact-adapter. Исключённые 15 не получают операций и случаев. ID записи — исходный residual ID. Ссылки au03 /mediaResiduals/INDEX/KEY задаются в этом порядке соответствия.

```text
historical_runtime_ref historicalRuntime
current_source_ref currentSource
replacement_source_ref replacementSource
current_provider_binding_ref currentProviderBinding
named_cases_ref currentNamedCases
physical_stream_ref physicalStreamEvidence
physical_finite_ref physicalFiniteEvidence
physical_queued_ref physicalQueuedEvidence
physical_semantics_ref physicalSemantics
required_unknown_ref requiredUnknown
```

Сохранить версии по revisions. Никакого переноса наблюдений на другие версии, заявлений о работе Rust или копирования тел исходников.
