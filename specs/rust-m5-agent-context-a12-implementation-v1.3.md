# A12 · реализация v1.3

Контракт A01–A12 не меняется. Единственный разрешённый файл — rust/target/seq-refactor-worktree/rust/README.md в ветке epic-six.

Рядом с описанием M1a указать отдельную обязательную команду E6-A1. Обычный discovery из e2e пропускает вложенный каталог. Из продуктового rust/e2e выполнить

```sh
python3 -m unittest discover -s tests/agent-context -p 'test_a*.py' -v
```

Указать зависимости Python 3 со стандартным unittest, собранный Rust binary, Bun, bridge-host и установленные совместимые зависимости SDK, @opencode/plugin, @opencode/schema и Effect. Описать приоритет OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST. Отличать команду от отчёта о результате. Исполнение и проверки ведёт координатор.
