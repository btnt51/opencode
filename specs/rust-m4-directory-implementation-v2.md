# Задание на реализацию 5-001, версия 2

Исправить `M4.01.r01` в чистой базе `a8233046c3630aacb21fc35dc6f68269ffa990d1`. Рабочий checkout для результата — `rust/target/seq-refactor-worktree`. Владение только `rust/cli/src/agent/read.rs`, `rust/cli/Cargo.toml` и `rust/Cargo.lock` этого checkout. Сохранять работу других участников и передать результаты координатору. Исходники Original и публичные тесты доступны только для чтения.

- **DIR01**. Сортировать каталоги перед прочими элементами. Сохранить `/`, типы, смещение, лимит и продолжение после отсортированной страницы. Две сверенные страницы — `a.txt`, `b.txt`, затем `link`.
- **DIR02**. Сохранить весь публичный путь результата, call ID, модельный текст, продолжение сессии и отсутствие файловых эффектов.
- **DIR03**. Сохранить штатную очистку после завершения заявки. Новый код сортировки не запускает процессы и не совершает ввод-вывод.
- **DIR04**. Эталон OpenCode 2.3.2 для Linux ARM64, `C.UTF-8` и default `en-US` дал `d/`, `.hidden`, `a.txt`, `A.txt`, `ä.txt`, `z.txt`. Rust сортирует lowercase/codepoint и переставляет пары регистра и акцента. [Результаты попытки 6](evidence/rust-m4-directory-list/attempt-06.json).

Использовать Unicode collation из `icu_collator = "=2.1.1"` с готовыми данными и `icu_locale_core = "=2.1.1"`. Конструировать один collator для directory-list с `en-US` и default options. Стабильный `sort_by` сравнивает признак каталога, затем подготовленные имена через collator. Равные ключи сохраняют порядок перечисления. Обработать ошибку конструктора без прежнего comparator. Сохранить workspace MSRV 1.85.1 и ограничить lockfile новыми прямыми и необходимыми транзитивными зависимостями. Приёмка относится к закреплённому профилю и трем наблюдавшимся случаям. [Cargo metadata](https://docs.rs/crate/icu_collator/2.1.1/source/Cargo.toml), [Collator API](https://docs.rs/icu_collator/2.1.1/icu_collator/struct.Collator.html).

Проверки — `cargo fmt --all -- --check`, `cargo build --release --locked --offline`, `cargo test --release --workspace --locked --offline`, `cargo clippy --release --workspace --all-targets --locked --offline -- -D warnings`, публичный JSONL DIR01A/B и DIR04, канонический `bun run check` и независимое ревью. Координатор привязывает проверки к SHA кандидата, бинарника и host. Подтверждённое наблюдение Original применимо к неизменившимся fixtures.
