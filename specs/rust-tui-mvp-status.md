# Rust TUI: первый работающий текстовый сценарий

11 ноября 2026. Реализация находится в `rust/target/continuation-worktree`
(branch rust-continuation). Полный Rust-перенос и полный паритет не приняты.

Подтверждено: настоящий сохранённый TUI подключается к Rust, создаёт сессию,
автоматически отправляет --prompt и показывает ответ без Enter. Rust владеет
запросом модели и durable history. Проверка с задержанными agent/model responses
подтверждает одну сессию, одно admission и один provider request.

## Проверки

- Release build, fmt и all-target Clippy с -D warnings: успешно.
- Канонический Bun check: 35/35, включая новый TUI typecheck.
- Текущий публичный MVP corpus: 9/9 за 125.861s на release-бинарнике.
- Регрессия прежних native agent/HTTP путей: 56/56 за 596.661s; запуск
  предшествует последним добавлениям только в opt-in TUI API.
- Read-only review v1.3/v1.4: CLEAR.
- Живой OpenRouter smoke: PASS, реальный TUI показал RUST_TUI_LIVE_OK;
  один text-only prompt на mistralai/mistral-nemo по свежему каталогу.
  [Проверяемый отчёт](evidence/rust-tui-mvp/openrouter-live.json),
  [экран TUI](evidence/rust-tui-mvp/openrouter-live-screen.txt).

Логи сохранены в `rust/target/qualification/rust-tui-*.log` основного дерева.
Предыдущие неуспешные прогоны не объявлены успешными.

## Запуск из основного workspace

```sh
OPENCODE_RUST_BIN=/home/btnt51/ai/opencode/rust/target/release/opencode-rust \
/home/btnt51/.bun/bin/bun --no-env-file \
/home/btnt51/ai/opencode/rust/target/continuation-worktree/rust/tools/tui-mvp.ts \
--demo --db /tmp/opencode-rust-tui.sqlite --directory "$PWD" --prompt "Привет"
```

Без --prompt текст можно вводить вручную. Demo работает без API-ключа.
Не использовать продуктовую БД; вместе с этой отдельной БД сохранять
`<db>.tui.sqlite` с проекциями интерфейса.

## Что ещё не принято

TUI-4 полностью не закрыт: история и продолжение после рестарта проверены через
публичный HTTP, но повторное открытие истории самим TUI требует отдельного
подтверждения. Также остаются пагинация/порядок выборки message history,
аварийное согласование UI-проекций с native history. Файловые инструменты, shell,
MCP и полный набор плагинов не входят в этот первый текстовый сценарий.

Следующая задача: подтвердить повторное открытие сессии в production TUI,
включая правильный порядок сообщений, затем зафиксировать приёмку текстового MVP.
