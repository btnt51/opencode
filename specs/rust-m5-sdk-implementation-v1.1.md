# Документальному исполнителю 6-004, v1.1

В /home/btnt51/ai/opencode (rust-foundation) создать только generate.py и manifest.json.gz в каталоге результата. Дерево общее, сохранить другие изменения. Не менять приложение, тесты, эталоны и задания. Из корня вызвать `python3 specs/evidence/rust-m5/6-004/generate.py --output ABS_PATH` один раз. При первой ошибке остановиться. Генератор читает только указанные 24 inputs и reference, проверяет SHA-256 и git_blob, без сети и установки. Получать данные из актов независимо от хешей записей.

К. Из catalog.normalized считать эффективный пакет model.package с fallback info.package для aisdk: (у aihubmix дополнительно восемь native image). Проверить core/package.json, lock и закреплённые source inputs. Н. Прежние наблюдения не переносить. Новый Original не нужен для перечня.

Каждый ref, включая registry_ref — {role,input_id,pointer}. По умолчанию role=implementation и pointer="". У всех providers ссылки на sdk, core, lock (роль lock). Для семи catalog добавить роль catalog, вход catalog, /normalized/INDEX/info. Для первых шести добавить factory, dynamic (вместо dynamic у SAP — sap), registry_ref (роль registry, вход registry:ID, /versions/VERSION). У GitLab добавить gitlab-hook, у Claude — claude, claude-provider, claude-registration. Пакеты npm извлекать по dist-tags.latest из входов registry, сверять name, version, dist.integrity и requirement.

Handoff refs — роль handoff, protocols, /handoffs/0/cell_ids/INDEX. Для stock взять providers.scenarios, пути evidence.pointer, роль receipt, входы core-tests и provider-tests. Для shared adapter — receipt, adapter-tests, /passingTitles/INDEX. Exclusions {id,owner,target,ref} — 20 пар id→target из PACKAGES, плюс host-specific→"HOSTS", azure-chat→"@opencode/ai/providers/azure/chat", mantle→"mantle", legacy-native-aliases→объект LEGACY_VERTEX из четырёх пар, ref входа native. Единственная boundaries запись {id:"custom",official_unversioned:"@ai-v6",explicit_spec:"preserve",factory:"create*",language:"hook-or-sdk.languageModel",runtime_executed:false,refs} со ссылками dynamic,factory,sdk.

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
