# D105 v1.1 · M5.09.r.experimental.generate.text.transform-order

Дельта к specs/rust-m5-model-context-d105-tester-v1.0.md. Все требования и проверки сохраняются.

D105-R1–R3. Обязательный experimental.generate.text возвращает в Effect объект с полем text. Пользователь явно разрешил также обновить тестовую фикстуру rust/target/seq-refactor-worktree/packages/core/test/plugin/host.ts. Обновить только её тестовый Effect-контекст, сохранить переопределение experimental и terminal.read. Незапрошенная операция в базовой фикстуре завершается ошибкой по существующему соглашению. Сначала план, перед правкой фикстуры прочитать .opencode/skills/unit-tests/SKILL.md управляющего дерева. Без запусков.
