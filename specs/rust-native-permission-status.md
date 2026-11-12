# M4.07.a — native permission decisions

**Принят M4.07.a; PERM01–06, briefs v1.0.9, финальное ревью CLEAR.**
Родитель M4.07 частично выполнен. Следующая задача — M4.07.b question/Form,
затем M4.07.c shell/search/остальные permission-границы.

Rust выполняет permission gates для read/write/edit/patch: подготовка и preview проходят
до решения, изменение файлов — после разрешения. Отсутствующий oldString в edit
спрашивает разрешение перед NO_MATCH; patch готовит все цели до единого запроса.
Доступен logical-профиль `--permission-config ABS_JSON`; формат конфигурации:

```json
{"projectID":"my-project","agentRules":[{"action":"*","resource":"*","effect":"ask"}]}
```

Поддержаны configured policies read/write/patch/none; write включает edit.
Shell/search/прочие политики с permission config пока явно отвергаются до READY.
Без config сохраняется прежний trusted профиль: pending lists пусты, остальные
permission controls дают PERMISSION_DISABLED. Это Native-only guard, у Original
нет идентичного CLI-флага. Существующий text-only TUI guard сохранён.

## Поведение

Session rules дополняют agent rules; последнее совпадение определяет решение.
Configured deny имеет приоритет над сохранённым allow. Once разрешает один запрос;
always сохраняет project/action/resource grant и освобождает остальные подходящие
ожидания, в том числе другой Session. Plain reject прерывает исполнение без
обычного продолжения модели; feedback даёт recoverable tool error. Отклонение
каскадирует только в своей Session. Interrupt удаляет ожидания; устаревший или
чужой request ID не принимается. Close завершает ожидания без поздней записи.
Saved grants и session rules переживают idle restart; pending IDs хранятся только
в процессе. Возобновление исполнения после shutdown здесь не квалифицируется.

Ошибки в model-visible истории совпадают с Original как компактные JSON strings:
permission.rejected для configured deny; tool.execution для feedback/ошибок tools;
aborted для plain reject и interruption. Проверено их точное содержание в
сохранённой истории и последующих provider requests. Native коды и control
messages сохраняются отдельно.

JSONL pending/get/create/reply/saved list/remove и normal-serve HTTP permission
routes используют реальное состояние агента. HTTP проверены create/get/list,
reply once/always, saved filtering и удаление действительного grant, malformed
reply400, wrong-session404, authentication401 и SSE asked/replied. Неизвестная
Session возвращает404 также в прежнем TUI/none профиле.

## Доказательства

**16/16 Native unittest + отдельный HTTP flow =17 finite flows;17/17 Original IDs.**
Финальный полный Native:240.077s, тот же финальный binary/source/test snapshot.
Все40 наблюдавшихся поколений Native test процессов завершились, временные базы
удалены; это не обещание полного census короткоживущих процессов.

Original pinned: `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. Использованы настоящие
зарегистрированные инструменты и публичные HTTP/control API, локальные
детерминированные provider fixtures. Независимые reset recipes восстанавливают
before bytes. Сравнены decisions, preview metadata, before/after files, model
content, pending ownership, stale replies, saved namespace и lifecycle.

Always проверен на двух одновременно ожидающих Session; третья новая Session
создаётся после grant и пишет без ask. Restart проверен на той же Source DB с
сохранённым Session ID и session rule, перекрывающим agent deny. Для namespace
проверки используются два временных Git-проекта с различными публичными ID.
После interruption/cascade Source idle подтверждён active/wait API, не наличием
idle-записи в transcript. Закрытие Source проверено через обычный service stop,
статус stopped и завершение наблюдавшегося PID; exit code daemon не выдумывается.

[Hashes,17 paired cases и ссылки на captures](rust-native-permission-qualification.json).
Основной Native artifact: `rust/target/qualification/native-permission-v109-final-r11`.
Original cases распределены по указанным в JSON независимым run artifacts;
успешные отдельные случаи из неуспешного batch явно обозначены. Метка v1.0.2 в
переиспользованном runtime-inputs относится к созданию fixtures; executed briefs
и operation hashes однозначно фиксируют v1.0.9.

Финальные build/fmt/clippy(-D warnings),36 Cargo tests и canonical Bun35/35 прошли.
Сохранены прошедшие bridge typecheck, TUI10/10 и read/write/patch/formatter регрессии:
последующие изменения затрагивали только configured aborted model content,
который повторён focused и затем полным финальным permission corpus. Ранние M2A33
и M2B23 не выдаются за финальную повторную проверку. Первый read regression не
успел READY10s при параллельных apps; изолированный повтор прошёл без изменения
теста/лимита. В TUI proxy test helper сохранено неблокирующее cleanup-исключение;
оно не объявлено исправленным production-кодом. Неуспешные runs сохранены.

## Оставшийся объём

M4.07.b должен реализовать настоящий question/Form service; permission requests
не подменяют forms. M4.07.c завершает parsed shell resources, search и внешние
permission-границы. Explicit project namespaces здесь проверяют grants, не полный
placement M3/M7. Config discovery/full API/TUI integration, sandbox M4.08 и plugin
permission hooks M5 остаются открытыми. Совместимость всех существующих плагинов
и полный Rust-перенос ещё не приняты.
