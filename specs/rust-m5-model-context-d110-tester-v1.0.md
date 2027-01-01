# E6-D12 D110 v1.0 · M5.09.r.experimental.generate.image.error

Дельта к specs/rust-m5-model-context-d109-tester-v1.0.md. Сохранить общий контракт, изоляцию M4, проверку RPC, журнала, EOF, exit 0 и маркера владельца. Сценарий заменить следующим.

D110-R1. Promise. Проверить SchemaError при n:0, n:1.5, images:[{mime:"image/png",data:"!!!!"}], aspect:"-1:2" по отдельности. Для существующей модели p/m с отсутствующим variant bad проверить _tag:"Generate.InvalidRequestError", field:"model.variant", message:"Variant unavailable for p/m: bad".
R2. При наличии q/missing:image запрос p/missing отклоняется с _tag:"Generate.ModelNotFoundError", providerID:"p", modelID:"missing", message:"Model not found: p/missing". Для p/T, где id и тип T равны chat, video, decision, _tag:"Generate.UnsupportedModelError", соответствующие ID, capability:"image", message:"p/T is a T model, not a image model" с подстановкой T. Эти отказы без HTTP. Для валидной p/m один POST с ответом 401 {"error":{"message":"fixture denied"}} даёт _tag:"Generate.ProviderRequestError", providerID:"p", reason:"authentication", status:401, message:"fixture denied", без retryAfterMs. После каждого отказа успешный запрос.
R3. Сохранить двойной dispose, проверку каталога и владельца.

Сначала план. Только rust/target/seq-refactor-worktree/rust/e2e/tests/model-context/d110*.ts, test_d110.py. Разрешены принятые публичные тесты, driver, finalizer_markers. Без чтения продукта и зависимостей, без запусков. Координатор запускает из rust/e2e PYTHONPATH=tests/agent-context python3 -m unittest discover -s tests/model-context -p 'test_d110.py' -v и проверяет типы.
