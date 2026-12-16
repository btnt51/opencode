# Исполнителю документации 6-007 v1.0

Создать только generate.py и manifest.json.gz внутри каталога результата в управляющем дереве rust-foundation. Другие изменения сохранять. Тесты, входы, reference, приложение и задания не менять. Сначала прочитать три входа из reference.inputs и сверить SHA-256. К. Из принятого M0.34.r05 catalog взять routes, соединить по id с queued.cards (catalog id равен card.identity), проверить равенство selectedCaseProjection и карточки из queued. В au03.mediaResiduals связать original.routeID с id каталога. Индексы определять в первичных массивах до сортировки. Данные и хеши извлекать независимо из исходных актов. Н. Новый Original не нужен для перечня. Исходные свидетельства остаются в своих границах. Из корня выполнить один раз `python3 specs/evidence/rust-m5/6-007/generate.py --output ABS_PATH`. Удобочитаемый многострочный код. При первой ошибке остановиться. Сравнения и запуск тестов выполняет координатор.

## Публичный контракт 6-007 M5.07.r000 v1.0

Каталог — `specs/evidence/rust-m5/6-007/`. Вход reference.json, SHA-256 `769312ccdd973bc73e442dfabfe0ef6de90f52dbb56bc074382890fbbd0d1470`. Выход manifest.json.gz. gzip level 9, mtime 0, без имени, JSON UTF-8 по json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False), один конечный LF. Хеш записи — SHA-256 этих байтов без LF.

Вершина содержит ровно schema_version=1, story="6-007", task="M5.07.r000", evidence_kind="K", runtime_executed=false, rust_qualified=false, revisions, inputs, counts (=expected_counts), routes, cases, operations, applicability. Сортировать все записи по уникальным id, case_ids лексикографически. Все ссылки ref — {input_id,pointer,sha256}, причём sha256 вычислен по каноническому значению поля (ключ field_hashes равен input_id+"#"+pointer). Даже null или [] имеют ссылку с хешем, не заменять ссылку пустым значением.

**Q01.** В routes девять {id,model_id,kind:"queued",case_id,runtime_case_id,contract_ref,runtime_ref,variants_ref}. ID — media:SUFFIX. В таблице приведены SUFFIX, модель, case_id, индекс i в queued и индекс j в catalog. Значения reference.route_models — объекты {model_id,case_id,runtime_case_id}.

```text
assemblyai-transcription universal-2 MQ01 0 0
bfl-images flux-pro-1.1 MQ02 1 1
fal-images fal-ai/flux/schnell MQ03 2 6
fal-video fal-ai/veo3 MQ04 3 7
google-video veo-3.1-generate-preview MQ05 4 11
replicate-images black-forest-labs/flux-schnell MQ06 5 16
runway-video gen4.5 MQ07 6 17
stability-upscale creative MQ08 7 19
xai-video grok-imagine-video MQ09 8 21
```

Контракт — queued /cards/i. Остальные ссылки — catalog /routes/j/runtime и /routes/j/variants. runtime_case_id из runtime.caseID, только у fal-images это MQ-FAL-RESUME-1 (попытка 2), у остальных null. Отмена на стороне провайдера не подтверждена.

**Q02.** 67 cases {id,route_id,field,ref}. 63 записи маршрутов с id=route_id+"#"+field. Поля model/submit/poll/resume/result/cancel/error адресуют соответствующие поля queued /cards/i/ с тем же именем, кроме error→terminalError. В resume входят invalidToken и withoutSecondSubmit. Ещё четыре общих записи имеют route_id=null, id="shared:queued#"+field и ссылку queued /shared/field для полей resume, refresh, result, cancel.

**Q03.** 27 operations {id,route_id,case_ids}. Для каждого SUFFIX три задачи M5.07.r.SUFFIX.OP. Обязательны полные case IDs, включая указанные общие.

```text
submit       model submit
poll-resume  model submit poll resume result + shared resume refresh result
cancel-error model submit cancel error + shared cancel
```

**Q04–Q05.** Все 23 applicability {id,route_id,kind,included,disposition,historical_runtime_transfer:false} дополнены десятью ссылками ниже. Включены все девять queued независимо от disposition. Для assemblyai-transcription и xai-video — current-exact-adapter, для google-video — different-current-wire-route, для остальных шести — historical-adapter-not-shipped-at-current-revision. Исключённые 14 не получают операций и случаев. ID записи — исходный residual ID. Ссылки au03 /mediaResiduals/INDEX/KEY задаются в этом порядке соответствия.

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
