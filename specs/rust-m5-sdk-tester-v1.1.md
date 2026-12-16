# Публичное задание тестировщику 6-004 v1.1

Сначала отправить план, дождаться сигнала. Изменять только tests/ внутри каталога результата. Читать только задание, reference.json и manifest.json.gz. Указатели и имена входов — исключительно публичные метаданные. Другие материалы, код и инструменты создания не читать и не запускать. Только Python stdlib unittest. Из каталога результата координатор запускает `python3 -m unittest discover -s tests -p 'test_*.py' -v`.

Независимо проверить упаковку, хеш эталона и каждой записи, множества, порядок и дубликаты, матрицу, связи, области и ограничения S01–S06. Ref имеет поля role,input_id,pointer. У fixture pin ссылка на registry:ID по /versions/VERSION, integrity формата sha512. Не читать цели. У границы custom проверять official_unversioned="@ai-v6", explicit_spec="preserve", factory="create*", language="hook-or-sdk.languageModel". Среди 24 исключений 20 package ID и host-specific, azure-chat, mantle, legacy-native-aliases. Нет дополнительного провайдера custom. Не печатать записи при ошибке.

## Контракт 6-004 M5.04.r000 v1.1

Каталог — `specs/evidence/rust-m5/6-004/`. Вход reference.json, SHA-256 `64b9e248df81ae217cbd5b82973630e009bff55f3578a42715e9f5277280d0fd`. Выход manifest.json.gz. gzip level 9, mtime 0, без имени. JSON UTF-8 по json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False), один конечный LF. Хеш записи — SHA-256 этих байтов без LF. Верхние поля schema_version=1, document_role="manifest", story="6-004", task="M5.04.r000", evidence_kind="K", runtime_executed=false, rust_qualified=false, revisions, inputs, counts (=expected_counts), семь массивов из record_hashes. Сортировать записи по id, строки лексикографически, refs по (role,input_id,pointer). Все ID уникальны. Метаданные inputs содержат git_blob либо null. Использовать именно commit из revisions.verified_release для pinned blobs.

**S01 и S03.** Ровно восемь providers. Таблица задаёт id, package, catalog_model_count, version для будущего теста и требование @ai-sdk/provider.

```text
aihubmix @aihubmix/ai-sdk-provider 149 2.2.1 ^3.0.0
sap-ai-core @jerome-benoit/sap-ai-provider-v2 46 5.1.2 ^4.0.37
qvac @qvac/ai-sdk-provider 9 0.15.0 ^4.0.10
salad-cloud @saladtechnologies-oss/ai-sdk-provider 1 0.2.0 ^4.0.7
merge-gateway merge-gateway-ai-sdk-provider 201 0.3.0 >=2.0.0
watsonx watsonx-ai-provider 5 2.1.0 ^3.0.8
gitlab gitlab-ai-provider 31 lock:6.24.0
claude-agent @opencode/claude-agent null internal:2.3.2
```

Provider {id,package,category,catalog_model_count,version,version_kind,implementation_identity,dependencies,install_spec,conditions,gaps,refs}. category=catalog, кроме Claude internal. version=null кроме GitLab "6.24.0". version_kind соответственно runtime-resolved, lock, internal. install_spec равен package только у первых шести, иначе null. implementation_identity только для Claude {package:"@opencode/core",version:"2.3.2",revision:verified_release}, иначе null. dependencies — точные строки `@ai-sdk/provider@3.0.19` и только у Claude дополнительно `@anthropic-ai/claude-agent-sdk@0.3.301`. Вторая зависимость — необязательная peer dependency.

Все получают conditions=[runtime-qualification-required] и gaps=[runtime-not-qualified]. Первым шести добавить condition catalog-declared и gap baseline-version-unpinned. При ^4. добавить также gap fixture-provider-major-conflict. GitLab получает дополнительное условие builtin-hook, Claude — implicit-local-location-required и local-spawner-required.

**S02.** 40 operations {id,sdk_id,operation,source_case_ids,handoff_cell_ids,evidence_scope,conditions,gaps,runtime_executed:false,rust_qualified:false,version_ref}. ID M5.04.r.<sdk_id>.<operation>, version_ref="fixture_pins/"+sdk_id для первых шести, иначе "providers/"+sdk_id. conditions и gaps как у провайдера. evidence_scope=shared-contract, кроме gitlab.models provider-specific-contract.

**S05.** models получает source_case_ids provider-stock:69, provider-stock:73, core-stock:180…186, только для GitLab ещё core-stock:244…251. У остальных операций этот список пуст. handoff_cells — 11 записей {id,ref} из protocol:ai-sdk. Для models список handoff_cell_ids пуст. Для abort — stream.cancel, resources — stream.cancel и stream.eof, errors — provider.error, stream — все кроме stream.cancel и provider.error. Везде полные ID protocol:ai-sdk#FACET. cases {id,title,revision,ref,scope} включают 17 указанных сценариев со scope shared-loader или gitlab-hook и ещё 69 aisdk-original8:INDEX (с нуля) со scope native-exclusion при начале заголовка "AISDKNative >", иначе shared-adapter. Последние 69 не распределять между провайдерами. revision=current_characterization.

**S04 и S06.** Только первые шесть имеют fixture_pins {id,package,version,integrity,basis:"registry-latest-capture",captured_date:"2026-12-16",registry_ref,provider_requirement:{field,range},compatibility,runtime_executed:false}. field=dependencies кроме merge-gateway peerDependencies. compatibility=metadata-major-conflict при ^4., иначе runtime-unqualified. Это отдельные тестовые версии. Они не описывают установки прошлого Original. Единственная граница custom. 24 exclusions с owner M5.03. Все записи сверяются по record_hashes, ложная приёмка исполнения исключена.
