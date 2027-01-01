# E6-D12 D114 v1.0 · M5.09.r.experimental.generate.decisions.error

Рабочее дерево rust/target/seq-refactor-worktree. Дельта к specs/rust-m5-model-context-d113-tester-v1.0.md. Наследовать контракт и изоляцию, заменить сценарий.

D114-R1. Promise, пустые questions/choices/levels отдельно дают SchemaError. Дублированное имя у p/m даёт _tag:"Generate.InvalidRequestError", message содержит Decision question names must be unique.
R2. Без HTTP проверить p/missing при q/missing:decision, Generate.ModelNotFoundError, providerID p, modelID missing, Model not found: p/missing. Для p/T, где id и тип T равны chat, image или video, Generate.UnsupportedModelError, соответствующие ID, capability decision, p/T is a T model, not a decision model. Variant bad у p/m даёт Generate.InvalidRequestError, field model.variant, Variant unavailable for p/m: bad. Проверить 401 и оба 503 по D110 v1.1 с запросами decisions. HTTP 200 {model:"served",answers:{}} для непустых вопросов даёт Generate.ProviderRequestError, providerID p, reason provider, message System One answers do not match the requested questions. После каждого отказа успех.
R3. Очистка D113.

Сначала план, без запусков. Только rust/e2e/tests/model-context/d114*.ts, test_d114.py. Разрешены публичные тесты, driver, finalizer_markers. Продукт и зависимости не читать. CLI и driver как D109, координатор запускает из rust/e2e PYTHONPATH=tests/agent-context python3 -m unittest discover -s tests/model-context -p 'test_d114.py' -v и проверяет типы.
