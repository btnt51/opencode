# M0.03.g — продолжение последней сессии принято

ROOTG01–03, briefs v1.0.1. Runtime/coordinator audit и финальное read-only ревью CLEAR;
профиль принят. Pinned v2 `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`,
source/local dev runtime, Linux arm64/glibc. Это reference, не Rust parity;
родитель M0.03 открыт.

Публичным POST /api/session созданы две пустые сессии в Q/cwd и более новая
сессия в Q/other. Использованы server-returned ID. Ожидаемый победитель независимо
вычислен по `(time.updated, id)` по убыванию, затем подтверждён фильтрованными
public lists: directory=launch cwd, parentID=null, order=desc, limit20/1.
Порядок не подменён временем создания/предполагаемой паузой.

| Фаза | Наблюдение |
| --- | --- |
| G01 | --server U --continue из Q/cwd выбирает ROOTG_TWO по метаданным, исключая более новую ROOTG_OUTSIDE; sidebar title в правых42колонках и Q/cwd/commands в footer160×30 |
| G02 | Те же args/сервер/profile из Q/empty дают Home Ask anything…/commands/Q/empty; вкладки между фазами не сбрасывались, новых сессий не создано |

[Кадр G01](evidence/rust-m0r1-root-tui-g/G01-frame.txt),
[кадр G02](evidence/rust-m0r1-root-tui-g/G02-frame.txt). Публичные list-запросы —
независимая проверка правила выбора, не трасса запросов самого CLI.
Все три ID/title/location сохранены; messages/inbox пусты, active map пуст.
Версия local, PID и URLs сервера неизменны. Фильтр top-level задокументирован;
runtime-исключение child sessions этим профилем не проверялось.

У empty continue исходная версия допускает transient startup notification
перед Home. Отсутствие уведомлений не требовалось. Реальные промежуточные кадры
с нейтральными метками и private streams сохранены; они не переименованы все в
«уведомления» и предупреждения не подавлялись.

## Доказательства и ограничения приёмки

- **Исправленный G: 1/1 ordered unittest, две фазы,58.962с.**
- **F01/F02 regression: сохранённый pass из r1.** Нового общего2/2 прогона после
  исправлений не заявлено. Сравнение AST подтвердило45 неизменных методов,
  включая F и helpers; constants/runtime/baseline bindings сохранены.
- r1 дал2/2 за116.832с, но outside fixture был Q/project вместо literal Q/other.
  Analyst подтвердил необходимость исправления; r1 не принят как полный G gate.
  Исправлена только G setup, затем G повторён. Первоначальный actual response,
  operation, verdict и profile-deviation сохранены.
- В r2 все реальные observations присутствуют, но producer ошибочно добавил
  `rootg_empty_list` в missing: правильный HTTP key — `rootg_empty-list`,200/data[].
  Analyst разрешил metadata-only исправление без ещё одного TUI прогона.
  Изменён ровно один required-label literal; AST и affected review CLEAR.
  **Финальная редакция с исправленной меткой не запускалась live.**
  Runtime source/SHA заморожены отдельно от final source/SHA; исходный false
  missing marker сохранён, а external reconciliation проверяет реальный body.
- Клиенты завершились0/no signal, без timeout/fallback; spawn/frame/pre-key quit/reap
  milestones сохранены. Foreground server завершился естественно0 после stdin EOF
  в пределах10с; внешний observer подтвердил поколение/nonrunning, финальный audit —
  отсутствие PID и удаление owned root.
- Exact bunfig/tsconfig/link hashes в Q/cwd и Q/empty совпадают до/после.
- Canonical Bun check **35/35 за3.406с**, AST/diff PASS; pinned baseline unchanged.
  Финальное runtime/archive ревью CLEAR.

[Qualification](rust-m0r1-root-tui-g-qualification.json) различает executed/final
SHA и reused F verdict. [Архив](evidence/rust-m0r1-root-tui-g/public-observations.tar.gz)
содержит105 members; [manifest](evidence/rust-m0r1-root-tui-g/manifest.json) связывает
public records/HTTP bodies/readiness, selected/intermediate frames, operation,
reconciliation/reuse, OS snapshots, frozen executed test source и coordinator scripts.
Private PTY/stderr не публикуются; их hashes сохранены. Synthetic credential/Basic
patterns проверены. Session fixtures созданы через настоящий публичный API;
модели, provider keys и установленный сервис не использовались.

## Повтор

Из continuation-worktree/rust/e2e с разрешённым localhost задать
ROOT_TUI_COMMAND_JSON, ROOT_TUI_SOURCE_RUNTIME_JSON,
ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON, ROOT_TUI_ARTIFACT_DIR по operation в архиве.
PYTHONPATH содержит rust/target/tui-python-deps и tests/cli-root-tui.

```sh
python3 -B -m unittest \
  test_root_tui.RootTUITests.test_g01_g02_continue_selects_latest_and_empty_location_home -v
```

Если меняются F/helper inputs, дополнительно выполнить
`test_root_tui.RootTUITests.test_f01_f02_explicit_session_selection_and_location`.
Observer запускается до tests. Конфигурация обоих launch cwd устанавливается до
preflights; status без explicit preload => stopped+LF, version => opencode vlocal+LF,
оба0/empty stderr. Startup90с, quit10с, natural server EOF10с; fallback не устанавливает успех.

Следующий результат — M0.03.h: начальный prompt при запуске TUI. Конечный профиль
и контролируемый provider фиксируются обоими brief до исполнения. Остальные
root options, parent/child и runtime profiles остаются открытыми.
