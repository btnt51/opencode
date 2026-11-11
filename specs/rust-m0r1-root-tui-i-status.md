# M0.03.i — permission mode flags root/TUI

ROOTI01–04, briefs v1.0.2. Исправленный runtime PASS; итоговое evidence/archive
review CLEAR, профиль принят. Immutable v2
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`, source-dev/local Linux.
Это reference qualification, не Rust parity; родитель M0.03 открыт.
Production и прежние test helpers не менялись.

## Конечный результат

**1/1 unittest, четыре ordered фазы,100.573с,exit0.** Один настоящий authenticated
stdio-server, четыре пустых сессии, production TUI160×30; синтетический локальный
пароль, отдельные app/config/XDG/tmp, immutable Bun CLI runtime projection.
Перед каждым permission POST выбранная сессия подтверждена sidebar title в правых
42колонках и owned cwd/commands footer в том же кадре.

| Фаза | Проверенный результат | Нормальный quit,с |
| --- | --- | --- |
| default | ask остаётся pending, видны Permission required/Call tool rooti_ask; controller reject204, SSE reply:reject, pending[] | 0,681 |
| --auto | ask initial effect:ask, matching SSE reply:once без approval input, pending[] | 0,703 |
| --yolo | тот же autoaccept | 0,776 |
| --dangerously-skip-permissions | тот же autoaccept | 0,718 |

Каждая фаза отдельно подтверждает explicit deny и отсутствие pending для него.
У всех messages[]/inbox[]/active{}, server version/PID/URL сохранены.
Модели и инструменты не выполнялись; persistence и реальное tool authorization
этим профилем не квалифицированы. Ни один флаг не добавлялся в production.

Кадры: [default](evidence/rust-m0r1-root-tui-i/default-frame.txt),
[auto](evidence/rust-m0r1-root-tui-i/auto-frame.txt),
[yolo](evidence/rust-m0r1-root-tui-i/yolo-frame.txt),
[dangerously-skip](evidence/rust-m0r1-root-tui-i/dangerously_skip-frame.txt).
Permission/transient frames и SSE events также в архиве.

## Проверки, попытки и ограничения

- Первый v1.0.1: FAIL1/1,95.139с; default/auto завершились0, --yolo не дождался
  полного кадра, четвёртая фаза не выполнялась. Это ошибка test oracle, не заявленная
  ошибка продукта. Исходные briefs/source/log/verdict сохранены.
- Исправлены default-only pending oracle, ожидание полного кадра, failure evidence,
  bounded independent SSE/server teardown и10с quit deadline от первого Ctrl-X.
  Analyst подтвердил исходные требования v1.0.2; affected static review CLEAR.
  Полный конечный профиль из четырёх фаз повторён, reused partial pass не заменяет его.
- Клиенты exit0/no signal/no fallback, все quit в10с от Ctrl-X. Server stdin EOF
  natural exit0 за0,423с. Escalated observer засвидетельствовал реальное поколение
  до/после; terminal audit: owned root отсутствует, server PID отсутствует, live
  owned candidates[]. Дополнительное удаление/завершение root не требовалось.
- Первый observer не увидел live generation в default sandbox при escalated suite;
  его exit1 не исправлен задним числом. После первого прогона отдельный audit
  подтвердил отсутствие процессов/root. Второй observer имел нужную видимость.
- SSE close не завершился за первый bounded1с wait; это записано, затем независимо
  выполнен server EOF. Reader после EOF joined; cancellation exception при
  intentional stop сохранён. Unittest также выдал ResourceWarning о двух
  незакрытых BufferedReader handles. Это не объявляется чистым stderr/отсутствием
  диагностик; actual log/hash сохранён privately. Сам процесс завершился0.
- Missing observations[]; executed/final test SHA совпадает. AST/diff PASS.
  Canonical Bun35/35,3.383с, все35cached. F повторно не запускался: прежние shared
  helpers/selector/setup/accounting неизменны, runtime bindings сохранены.

[Qualification](rust-m0r1-root-tui-i-qualification.json),
[manifest](evidence/rust-m0r1-root-tui-i/manifest.json) и
[архив111 public members](evidence/rust-m0r1-root-tui-i/public-observations.tar.gz)
связывают public HTTP/SSE/frames, lifecycle/OS observations, frozen executed briefs,
test source и coordinator scripts.135 hash bindings включают private PTY/stderr и
unittest logs; исходные private файлы остаются в ignored Q. Synthetic credentials
редактируются с сохранением original/public SHA.

Повтор: из C/rust/e2e, по env/argv/runtime из operation.json архива, с localhost
доступом и observer до unittest:
`python3 -B -m unittest -v test_root_permission.RootPermissionTests.test_root_permission_modes`.
PYTHONPATH включает approved pyte и tests/cli-root-tui. Source status без explicit
preload => stopped+LF, version => opencode vlocal+LF; exit0/empty stderr.
Startup90с, autoaccept10с, quit10с, natural source EOF10с. Fallback не устанавливает успех.

Следующий профиль после приёмки — M0.03.j, ошибки выбора сессии; конечные случаи
и ожидаемое public поведение фиксируются следующими briefs до исполнения.
