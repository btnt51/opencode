# E6-D12 D111 v1.0 · M5.10.r.experimental.generate.image.scope

Дельта к specs/rust-m5-model-context-d109-tester-v1.0.md. Сохранить общий контракт, изоляцию M4, проверку RPC, журнала, EOF, exit 0 и маркера владельца. Сценарий заменить следующим.

D111-R1. Plugin,Rpc из @opencode/plugin/effect, effect, mode effect. Одна исходная PNG даёт POST /v1/images/edits с image:{type:"image_url",url:"data:image/png;base64,..."} без images. Отдельно вернуть {data:[{url:"http://127.0.0.1:PORT/result"}]}. Проверить GET валидных PNG-байтов и результат ровно {images:[{type:"image",data:BASE64,mime:"image/png"}]}.
R2/R3. Вложенный Effect.scoped меняет m на mapped. После штатного выхода проверить каталог и генерацию m до двойного yield* registration.dispose, затем повторный успех. Один маркер вложенной области после выхода, владелец жив до instance.dispose.

Сначала план. Только rust/target/seq-refactor-worktree/rust/e2e/tests/model-context/d111*.ts, test_d111.py. Разрешены принятые публичные тесты, driver, finalizer_markers. Без чтения продукта и зависимостей, без запусков. Координатор запускает из rust/e2e PYTHONPATH=tests/agent-context python3 -m unittest discover -s tests/model-context -p 'test_d111.py' -v и проверяет типы.
