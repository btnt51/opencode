# M0.03.f — открытие существующей сессии принято

ROOTF01–04, briefs v1.0.0. Runtime gate и финальное read-only ревью CLEAR;
профиль принят. Pinned baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`,
source/local dev runtime, Linux arm64/glibc. Это reference исходной v2;
Rust parity и родитель M0.03 остаются открытыми.

Через настоящий POST /api/session созданы две пустые сессии: ROOTF_TARGET в
owned Q/project и ROOTF_OTHER в Q/cwd. Агент/model/prompt не передавались.
GET detail/list/messages/inbox/active и /api/info проверены до/после открытий.

| Фаза | Наблюдаемый результат |
| --- | --- |
| F01 | CLI из Q/cwd с --server U --session TARGET_ID открывает ROOTF_TARGET; справа title, в composer footer Q/project и commands |
| F02 | После quit0 тот же профиль/сервер с --session OTHER_ID открывает ROOTF_OTHER; справа другой title, footer Q/cwd и commands |

Реальные VT кадры160×30: title проверен в правых42колонках, footer — в левой
основной области. В [F02](evidence/rust-m0r1-root-tui-f/F02-frame.txt) обе вкладки
видны одновременно, но sidebar показывает ROOTF_OTHER. Одно присутствие названия
во вкладке не выдаётся за выбранную сессию. [F01](evidence/rust-m0r1-root-tui-f/F01-frame.txt)
фиксирует первое открытие. Home-placeholder не требовался: composer сессии другой.

До/после фаз сохранены server-returned ID/title/location обеих сессий;
messages/inbox пусты, active execution map пуст. Версия local, PID и URLs сервера
не изменились. Обычные viewed timestamps не сравниваются. Это не приёмка
prompt/continue/fork, наполненной истории, managed-выбора или узких терминалов.

## Проверки и cleanup

- Обязательный набор: **2/2 unittest за89.741с** — один ordered F01/F02 и A01.
- A01 подтверждает прежний explicit-server Home120×30 после расширения учёта
  observations. Остальной принятый corpus переиспользован; полного12-test run не заявлено.
- F01 startup21.484с/shutdown1.069с, F02 startup18.991с/shutdown0.613с.
  Клиенты exit0/no signal, без timeout/fallback. Моменты found-frame/quit/exit сохранены.
- Оба foreground serve --stdio после stdin EOF завершились естественно0/no signal
  в пределах10с. Внешний observer связал живые поколения с PID/start identity,
  затем nonrunning; финальный audit подтвердил отсутствие PID и удаление owned roots.
- Канонический Bun check **35/35 за3.321с**, AST/diff PASS.
- Test/brief/runtime hashes, pinned baseline/cleanliness и все public observations
  проверены. Из прежних методов изменён только tearDown изолированной F-веткой;
  остальные bodies/helpers и default120×30 неизменны. Static и финальное runtime/archive ревью CLEAR.

[Qualification](rust-m0r1-root-tui-f-qualification.json) хранит финальный gate
отдельно от frozen audit/reuse pending flags. [Архив](evidence/rust-m0r1-root-tui-f/public-observations.tar.gz)
содержит55 members: public records/HTTP responses/readiness, выбранные кадры,
operation/reuse, OS witnesses, coordinator scripts/audit и unittest log.
[Manifest](evidence/rust-m0r1-root-tui-f/manifest.json) связывает public SHA256;
полные private PTY/stderr streams сохранены локально с хэшами в архиве.
Synthetic plaintext/Basic-token patterns отсутствуют. Реальные provider keys,
модельные запросы, установленный сервис, прямое редактирование БД или API façade не использовались.

До runtime была исправлена syntax error тестового модуля и дополнена проверка
server identity/failure milestones. Неуспешного runtime-прогона нет; AST-ошибка
не объявлена успешной проверкой. Текущая версия прошла AST и static review до запуска.

## Повтор

Из continuation-worktree/rust/e2e с разрешённым localhost задать
ROOT_TUI_COMMAND_JSON, ROOT_TUI_SOURCE_RUNTIME_JSON,
ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON, ROOT_TUI_ARTIFACT_DIR по operation в архиве;
PYTHONPATH содержит rust/target/tui-python-deps и tests/cli-root-tui.

```sh
python3 -B -m unittest \
  test_root_tui.RootTUITests.test_f01_f02_explicit_session_selection_and_location \
  test_root_tui.RootTUITests.test_a01_server_uses_client_cwd -v
```

Runtime-fixture установлена до status-without-explicit-preload/version preflights:
stopped+LF / opencode vlocal+LF, оба0/empty stderr. Источник CLI и baseline не менять;
точные bunfig/tsconfig и B/packages/cli/node_modules alias — в operation/source-runtime.
Observer запускается до tests. Startup90с/quit10с/server EOF10с; fallback не устанавливает успех.

Следующий результат — M0.03.g: продолжение последней сессии. Конечный профиль
фиксируется обоими brief до исполнения. Остальные root options/runtime profiles открыты.
