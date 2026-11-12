# M4.07.b — промежуточная проверка question/Form

**Исторический checkpoint, заменён [финальной приёмкой M4.07.b](rust-native-form-status.md).**
Дальнейший текст сохраняет состояние до приёмки; полный перенос и родитель M4.07 остаются открытыми.
Контракт обновлён до v1.0.4 по реальному сравнению с оригиналом.

Rust Form service, six-field DSL, question и публичные JSONL/HTTP/SSE реализованы.
Первый исправленный полный прогон дал14/18: четыре ошибки тестов подтверждены
ревью. После второго исправления затронутые группы2/3/6 прошли3/3.
Существующий TUI прошёл10/10 на v1.0.2 binary. Все41 наблюдавшийся процесс полного
прогона завершились. Это промежуточные результаты, не приёмка финального кода.

Оригинал подтвердил question/ответ/пустой ответ/некорректные аргументы/отмену/
interrupt/независимые Sessions; отдельно — restart, generic поля, metadata,
валидацию, условия, JS regexp/форматы/UTF-16. HTTP14 и реальная десятиминутная
retention-проверка прошли на Rust и Original. В операторе Original group13 был
ошибочный ключ manifest; отдельный исправленный scalar-прогон прошёл.

**Обнаружено реальное отличие:** Original при configured whole-action deny
убирает question из объявления инструментов. Принудительный вызов возвращает
recoverable tool.execution/unavailable, затем FORM_DONE и свежий NEXT_DONE.
Rust v1.0.2 объявлял question и возвращал permission.rejected. Изменение Rust
для v1.0.3 готово; его сборка/проверки и окончательный corpus ещё необходимы.
Старый флаг PASS оператора Original не означает полного совпадения: отличие
явно сохранено в parity-assessment.json и новых briefs.

Регрессия принятых permissions дала14/16, два публичных запроса превысили2s.
Причина пока не установлена; результаты не объявляются успешными. После
проверки нового кода требуется повтор затронутых случаев и полного набора.

Следующие действия: финальный Native corpus v1.0.3 → подтверждение исправленного
случая deny по Original evidence → permission regression → ревью → приёмка/коммит.
M4.07.c не начинается до приёмки b. Interactive question TUI остаётся M6.05.

[Структурированные результаты и ссылки на приватные artifacts](rust-native-form-progress.json).


## Checkpoint реализации v1.0.4

Production v1.0.3 исправляет найденное отличие deny; build/fmt/clippy/Cargo36,
bridge typecheck и canonical Bun35 прошли. Ревью production CLEAR. Два полных
v1.0.3 прогона дали17/18 каждый: сначала подтверждённая гонка теста, затем
неправомерный2s deadline на обычный session.history. Во втором прогоне скрытие
tool, canonical TOOL_UNAVAILABLE и FORM_DONE уже проверены. Analyst подтвердил
v1.0.4: ordinary Session15s, Form/permissioncontrols2s, единый deadline settlement.
Тестер исправляет helper; production не меняется. Следующий прогон — affected4,
затем full18. Отдельно повторяются PERM09/PERM17 с прежними2s.
Этот checkpoint-коммит сохраняет реализованный код и контракт, но не принимает b.


Обновление после checkpoint: permission affected2/2 и full16/16 прошли на том же
финальном binary с прежними2s. v1.0.4 affected group04 прошла1/1 за9.406s;
приёмка всё ещё открыта до окончательного full18 и финального сравнения.
