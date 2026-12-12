# Бриф реализации v1.0 — REF-SEQ-CAP1

Рабочее дерево /home/btnt51/ai/opencode/rust/target/seq-refactor-worktree, база 62518460624485be0fe2e5da290526b54f6ba187. Владение кодом ограничено rust/cli/src/agent/projection.rs и rust/cli/src/job.rs. Правки других участников сохранять.

- SEQ-R01. Следующий seq учитывает все события одной сессии из обеих таблиц, включая usage и архив. Для пустого журнала результат 1. Сохранить max(next, minimum), текущую транзакцию и savepoint.
- SEQ-R02. Session и Job используют одну внутреннюю операцию с прежними ошибками STORAGE_FAILED и JobError::Storage. В Job можно обратиться к crate::session_storage::projection::sequence.
- SEQ-R03. Получить максимум над двумя nullable индексными максимумами, сохранив COALESCE после общего MAX, сложение в SQLite и чтение u64. Максимум -1 даёт 0, меньшие значения и i64::MAX остаются ошибками. Не менять watermark, схему, публичный API. Координатор измеряет VM-инструкции и проверяет края на bundled SQLite.
- SEQ-R04. Координатор и tester прогоняют публичный журнал, replay, Job и reopen вместе с Rust workspace checks.

Реализовать только production diff. Тесты и брифы принадлежат другим ролям. Вернуть пути и решение.
