# M4.07.a — история промежуточной проверки

Это промежуточный checkpoint до приёмки. Текущий [принятый результат](rust-native-permission-status.md)
заменяет приведённый ниже исторический остаток. На checkpoint родитель M4.07 был открытым;
общие счётчики задач не изменяются. M4.07.b/c, совместимость permission hooks
плагинов, sandbox и полный coding/TUI путь остаются обязательными.

## Проверенная текущая граница

- Ранний Native v1.0.3/r4: 14 из 16 методов прошли. Flow4: общий тестовый deadline2s
  прервал ожидание session.create, фактический успешный ответ пришёл за2.89s.
  Flow14: ожидалось failed, фактически корректный recoverable результат completed.
  Контракт v1.0.4 различает permission controls2s и обычные Session replies15s;
  тест исправлен, повторная полная приёмка ещё нужна.
- HTTP flow16: Native и оригинал прошли реальный write/once, сохранение bytes до
  разрешения, preview, wrong-session404, invalid-decision400, pending cleanup,
  permission.asked/replied SSE и естественное завершение.
- Original PERM01: wildcard allow совпал. Original PERM03: session allow
  перекрывает agent deny, совпали результат модели, bytes и продолжение.
- Ранние Original PERM02 и PERM06 выявили расхождение model-visible ошибок:
  Source передаёт JSON envelope, Rust передавал только текст. Для deny это
  error.type=permission.rejected/message=Permission denied: edit; для feedback
  error.type=tool.execution/message=Unable to write cases/write.txt; content=[].
  Отсутствие файловых эффектов и продолжение модели совпали.
- После исправления canonical error content Native v1.0.5/r6 прошёл16/16 методов,
  364.607s. Проверены exact content event/history/provider, сохранение и namespace,
  restart, pending/cancel/close, read/write/edit/patch. Наблюдавшиеся40 поколений
  процессов завершились, временные базы удалены. Полный17-й HTTP поток отдельно.
- Повтор Original core r2 прошёл основные tool-взаимодействия PERM01/02/03/06/14:
  точный model content, два provider requests, независимые before/after bytes,
  ожидаемые permission decisions. Это не полная приёмка17 потоков: дополнительные
  follow-up/control операции и остальные11 Original потоков ещё требуют сверки.
- M2A33/33 и M2B23/23 прошли до двух локальных исправлений error content и HTTP
  session lookup. Они не доказывают всю финальную регрессию после этих исправлений.
- TUI v1.0.5/r6:9/10 прошли; GET permission list неизвестной Session ошибочно
  вернул200 вместо404. Исправление v1.0.6 прошло ревью; финальные TUI/HTTP проверки
  записаны отдельно в v106-r7: TUI10/10, Native HTTP/SSE и тот же Original HTTP/SSE
  прошли. JSONL execution не менялся этим HTTP исправлением. В TUI-логе есть
  исключение фонового потока тестового HTTP proxy при cleanup; тесты завершились OK.
- На финальном v106-r7 прошли build/fmt/clippy,36 Rust tests, bridge typecheck,
  canonical Bun35/35 и последовательные read/write/patch/formatter регрессии.
  Первый параллельный read не успел READY10s; сохранён отдельно, изолированный
  повтор прошёл без изменений теста или лимита.
- Original PERM04 и PERM17 также прошли оба последовательных вызова: read once
  снова спрашивает; edit once изменяет файл, последующий NO_MATCH спрашивает до
  ошибки и сохраняет bytes. Совпали permission metadata и точный model content.
- Original PERM05 обнаружил отличие в следующем запросе после plain reject:
  Source сериализует aborted JSON, Rust сохранял текст. Исправление v1.0.7 прошло
  ревью, повторный Native flow05 и тот же Original flow05/NEXT. Совпали отсутствие
  обычного продолжения, неизменённые bytes, pending cleanup, NEXT_DONE и точное
  содержимое предыдущего tool error в новом model request. Финальные Rust-проверки
  также прошли. Source state.error.type=aborted не означает state.status=aborted;
  ошибочное ожидание root-компаратора исправлено отдельно от production-кода.

Доказательства находятся в rust/target/qualification: native-permission-v103-r4,
native-permission-v102-r3/http-flow16/original,
native-permission-v104-original-flows01-03-r1,
native-permission-v104-original-flows03-06-r1, native-permission-v104-regressions,
native-permission-v105-r6, native-permission-v105-original-core-r2, native-permission-v106-r7,
native-permission-v106-original-read-edit-r1, native-permission-v107-r8 и native-permission-v107-original-reject-r2.
Оригинал pinned:3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.
Исходные неуспешные результаты сохранены; несовпадения не нормализованы в успех.

Последние изменения кода проверены read-only reviewer по briefs v1.0.5/v1.0.6/v1.0.7;
конкретных оставшихся замечаний нет. Это не заменяет незавершённые runtime gates.

Следующий шаг: финальные HTTP/TUI/file регрессии → недостающие Original операции
всех17 потоков → приёмка. Финальные регрессии уже прошли; осталось сверить
Original PERM07/08/09/10/11/12/13/15 и дополнительные follow-up операции.
M4.07.a пока не закрывается. [Машиночитаемая контрольная точка](rust-native-permission-progress.json).


Описанный выше остаток закрыт последующими проверками v1.0.8/v1.0.9. M4.07.a принят;
актуальные17 paired flows и hashes приведены в [акте](rust-native-permission-status.md).
Следующая задача — M4.07.b, родитель M4.07 остаётся частичным.
