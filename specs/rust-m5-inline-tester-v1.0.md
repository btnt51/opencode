# Публичное задание тестировщику 6-005 v1.0

Сначала отправить план, дождаться сигнала. Изменять только tests/ внутри каталога результата. Читать только задание, reference.json и manifest.json.gz. Все пути и указатели внутри — исключительно метаданные. Другие файлы, приложение и инструменты создания не читать и не запускать. Только Python stdlib unittest. Из каталога результата координатор запускает `python3 -m unittest discover -s tests -p 'test_*.py' -v`.

Независимо проверить I01–I05, упаковку, хеш эталона и всех record_hashes и field_hashes, точные множества, порядок, дубликаты, распределение между операциями и применимость по selection. Для исторического состояния проверить хеш указанного объекта. Не печатать тела записей. Скрытых ожиданий сверх контракта нет.

## Публичный контракт 6-005 M5.05.r000 v1.0

Каталог — `specs/evidence/rust-m5/6-005/`. Вход reference.json, SHA-256 `7aeb2b527754f440258d0047c370c5324b870c8886dcb06d810d284c77cf9275`. Выход manifest.json.gz. gzip level 9, mtime 0, без имени, JSON UTF-8 по json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False), один конечный LF. Хеш записи — SHA-256 этих байтов без LF.

Вершина содержит ровно schema_version=1, story="6-005", task="M5.05.r000", evidence_kind="K", runtime_executed=false, rust_qualified=false, revisions, inputs, counts (=expected_counts), routes, cases, operations, applicability. Сортировать все записи по уникальным id, case_ids лексикографически. Все ссылки ref — {input_id,pointer,sha256}, причём sha256 вычислен по каноническому значению поля (ключ field_hashes равен input_id+"#"+pointer). Даже null или [] имеют ссылку с хешем, не заменять ссылку пустым значением.

**I01.** В routes ровно шесть {id,model_id,kind:"inline",contract_ref,runtime_ref,variants_ref}. Полные ID — media:SUFFIX. В таблице приведены SUFFIX, модель, индекс i в inline, индекс j в catalog.

```text
deepgram-transcription nova-3 0 4
google-images gemini-3.1-flash-image 1 8
meta-images muse-image-1.0 2 12
stability-images core 3 18
xai-images grok-imagine-image 4 20
zai-images glm-image 5 22
```

Контракт — inline /routes/i, две другие ссылки — catalog /routes/j/runtime и /routes/j/variants. Для всех шести исторический runtime равен {"disposition":"source-only","caseID":null,"runtimeAttempt":null,"evidenceRefs":[]}.

**I02.** 30 cases {id,route_id,field,ref}. ID = route_id+"#"+field. Поля model/input/body/result/error указывают соответственно на inline /routes/i/{public_model,input,request,success,error}. В body входит весь запрос, в result и error — полные результаты. Это адреса данных, не новые наблюдения.

**I03.** 12 operations {id,route_id,case_ids}. Для каждого SUFFIX две задачи M5.05.r.SUFFIX.body-result и M5.05.r.SUFFIX.errors. Обе включают model/input/body и соответственно result либо error. Использовать полные case IDs.

**I04–I05.** Все 23 applicability {id,route_id,kind,included,disposition,historical_runtime_transfer:false} дополнены десятью ссылками ниже. Включены только шесть inline. Для Stability disposition historical-adapter-not-shipped-at-current-revision, для остальных пяти current-exact-adapter. Исключённые 17 не получают операций и случаев. ID записи — исходный residual ID. Ссылки au03 /mediaResiduals/INDEX/KEY задаются в этом порядке соответствия.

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
