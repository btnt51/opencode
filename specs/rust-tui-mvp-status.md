# Rust TUI MVP: текстовый сценарий принят

11 ноября 2026. Реализация: `rust/target/continuation-worktree`, branch
`rust-continuation`. Приняты TUI-1–4 для заявленного text-only профиля с отдельной
новой native БД: подключение существующего production TUI, создание сессии,
автоматический prompt/stream, прерывание через публичный API, история после
перезапуска и продолжение в заново открытом TUI.

Полный Rust-перенос и полный паритет остаются открытыми. Из исходных M0–M8
принят только M1; этот MVP не повышает остальные этапы автоматически.

## Доказательства

- Полный текущий public corpus на dev-бинарнике: 10/10 за 179.748s.
- Actual production TUI restart/reopen/continuation на release: PASS, 56.146s.
- Реальный TUI сам отправляет --prompt, без Enter. Delayed-bootstrap scenario
  подтверждает ровно одну сессию, одно admission и один provider request.
- Release build, fmt, all-target Clippy -D warnings: успешно. Bun check: 35/35.
- Affected read-only review: CLEAR.
- Прежние native agent/HTTP interfaces: 56/56 за 596.661s; этот прогон предшествует
  последним изменениям только opt-in TUI API, прежние runtime-пути не менялись.
- OpenRouter live: PASS, production TUI показал RUST_TUI_LIVE_OK; один короткий
  text-only prompt на mistralai/mistral-nemo по свежему каталогу.
  [Отчёт](evidence/rust-tui-mvp/openrouter-live.json),
  [экран](evidence/rust-tui-mvp/openrouter-live-screen.txt).

Release SHA256: `a342b86ca215be346f96c6fc16751a96a1abdfac1490c01e7b69772cb0a445cb`.
Frozen binary, source/test hashes и проверяемые логи сохранены в основном дереве:
`rust/target/qualification/tui-v15-final/qualification.json`,
`rust/target/qualification/rust-tui-v15-full.log`,
`rust/target/qualification/rust-tui-reopen-release.log`. Старые failed-прогоны
не объявлены успешными. В полном run был нефатальный traceback при закрытии
тестового HTTP-forwarder; итог unittest — OK.

## Запуск из /home/btnt51/ai/opencode

```sh
OPENCODE_RUST_BIN="$PWD/rust/target/release/opencode-rust" \
/home/btnt51/.bun/bin/bun --no-env-file \
rust/target/continuation-worktree/rust/tools/tui-mvp.ts \
--demo --db /tmp/opencode-rust-tui.sqlite --directory "$PWD" --prompt "Привет"
```

Demo не требует ключа. Без --prompt можно вводить текст вручную. Для повторного
открытия использовать ту же БД/directory и --session SESSION_ID. Сохранять
вместе native БД и `<db>.tui.sqlite`; продуктовая БД OpenCode не используется.

## Открытые границы

Ранние sidecars с пропущенными пользователями теперь поддерживаются
[проверенным read-model восстановлением](rust-tui-history-repair-status.md),
когда сохранённые assistant IDs можно безопасно сопоставить с native history.
Идентификаторы не выдумываются; непредставимые профили возвращают явный503.

Пагинация/cursors и общее аварийное согласование проекций не квалифицированы.
Usage/cost placeholders не являются измеренным потреблением. Файловые инструменты,
shell, MCP, полный plugin corpus, миграция продуктовых данных и поставка остаются
обязательствами полного переноса.
