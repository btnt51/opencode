# M0.03.h — начальный prompt: reference и Rust target

ROOTH01–05, briefs v1.1.0. Runtime и публичный архив/status review CLEAR;
профиль принят как reference qualification с явным Rust target delta. Родитель M0.03 и полный перенос открыты.
Production-код в этой задаче не менялся.

| Профиль | Фактический результат |
| --- | --- |
| H01, pinned v2 Home + --prompt | **Functional FAIL:** заполненный Home не отправляет prompt; 0 сессий и provider requests, timeout90с, fallback exit130. Это характеристика ошибки baseline, не успешный запуск |
| H02, pinned v2 --session ID + --prompt | Исправленный тест **PASS1/1,41.796с**: частичный ответ виден до снятия SSE barrier; затем полный текст, ровно один user/assistant и один completion request/0прочих; inbox[]/active{} |
| Rust target, bare --prompt | **PASS1/1,27.719с:** настоящий TUI показывает `Rust TUI demo: PTY demo`, без Enter и подстановки --session |
| Rust target, delayed bootstrap | **PASS1/1,30.345с:** до освобождения настоящих agent/model responses нет admission/provider call; после — ровно одна creation/admission/completion/provider call и видимый ответ |

Reference использует immutable v2 `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`,
source/local dev runtime с frozen bunfig/tsconfig и CLI node_modules link.
Catalog readiness обеспечен публичной Location activation через integration/plugin API.
Настоящий исходный сервер вызывает локальный OpenAI-compatible SSE provider;
agent rooth/local, steps1, title disabled, automatic compaction disabled.
Это ограниченный текстовый профиль: инструменты, реальные внешние модели и полный
набор provider integrations им не квалифицированы. Usage10/4/14 синтетический.

В H02 сохранены partial/full provider snapshots с разными stream hashes;
pre-release request ещё не completed. Полный durable ответ —
`STREAM_FIRST STREAM_LAST`; optional string model.variant допускается контрактом.
[Кадры H01](evidence/rust-m0r1-root-tui-h/H01-frame.txt),
[H02](evidence/rust-m0r1-root-tui-h/H02-frame.txt),
[Rust target](evidence/rust-m0r1-root-tui-h/Rust-target-frame.txt).

## История попыток и границы доказательства

- v1.0.0: H01/H02 не дошли до TUI из-за неактивированной Location;
  group exit1,68.540с. A01 прошёл; reuse bound AST/constants/runtime.
- v1.0.3: H01 — фактическая ошибка Home выше; H02 функционально ответил,
  но exact dictionary oracle отверг допустимый model.variant. Group exit1,162.893с
  сохранён без переименования в PASS. Analyst уточнил оба brief; исправлен
  только соответствующий oracle и timestamp до первой quit key; H02 повторён.
- Успешный H02 исполнял v1.0.4. Текущий test SHA совпадает с executed SHA.
  v1.1.0 добавил явные условия принятия reference failure + target delta;
  прежние verdicts и frozen executed briefs сохранены отдельно.
- Target executable SHA `3b1847694193e926c91947ba85ad37d99af93b4e3a1fd11c902dd84b16deedc7`
  совпадает с принятым HR binary; производственные Rust sources не менялись.
  Target использует текущие C TUI/launcher/bridge, а не pinned B TUI.
- Target tests завершают процессы через **SIGTERM**. Нормальный target quit
  не доказан. H02 reference client завершился0 после Ctrl-X,q;
  foreground source server естественно0 после EOF. H01 normal quit не доказан.
- Bootstrap proxy выдал **нефатальный traceback при закрытии**; raw log сохранён
  приватно с hash. Exit теста0, assertions выполнены; чистый stderr не заявляется.
- External cleanup audit: live target/TUI/bridge candidates[], reference roots
  удалены. Только созданный этим запуском help cache был отдельно удалён после
  проверки времени/содержимого;29 исторических путей сохранены.
- AST/diff checks PASS; canonical Bun **35/35,3.357с**, все35 задачи из cache.
  Повторные cargo checks не требовались: production Rust не изменён.

[Qualification](rust-m0r1-root-tui-h-qualification.json) связывает категории результатов.
[Архив](evidence/rust-m0r1-root-tui-h/public-observations.tar.gz) и
[manifest](evidence/rust-m0r1-root-tui-h/manifest.json) содержат публичные HTTP
observations, lifecycle/OS records, frames, runtime identities, frozen executed
briefs/test source и coordinator scripts. Private provider requests/system bodies,
PTY/stderr и traceback logs остаются в ignored Q; их SHA сохранены.
Внутренние runtime acceptance:false/pending flags оставлены как записаны до
финального аудита; только итоговый qualification/manifest определяет приёмку.

Повтор reference: из C/rust/e2e, с localhost доступом, использовать environment
и argv из соответствующего operation.json в архиве, PYTHONPATH с pyte и
`tests/cli-root-tui`; observer запускается до unittest. H01 ожидаемо падает;
не подменять его --session или Enter. H02 method:
`test_root_tui.RootTUITests.test_h02_existing_session_prompt_streams_answer`.
Target repeat: из C/rust, environment соответствующих operation.json, методы
`test_tui_mvp.TuiMvpTests.test_launcher_help_and_demo_with_real_pty` и
`test_tui_mvp.TuiMvpTests.test_tui_prompt_waits_for_agent_and_model_bootstrap`.

Следующий атомарный профиль M0.03.i — permission mode flags root/TUI;
конечные положительные/ошибочные случаи фиксируются двумя briefs до исполнения.
Он не расширяет приёмку H и не закрывает родителя M0.03.
