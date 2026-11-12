# M4.07.b — native question/Form

**M4.07.b принято; финальное ревью CLEAR.** Контракт FORM01–06 v1.0.4, конечные14 групп.
Реализация сохранена в rust-continuation, коммит827d323a7d; тесты и акт
закрепляются отдельным приёмочным коммитом. Родитель M4.07 остаётся частичным.

Rust владеет Form service, шестью типами полей, условиями, валидацией, состояниями,
ожиданием ответа и question execution. Permission requests и формы независимы.
JSONL и normal-serve HTTP/SSE поддерживают создание, pending lists, detail,
ответ/отмену и ошибки ownership/повторного завершения. Неверный ответ оставляет
форму pending. Terminal detail хранится10минут; pending не имеет TTL. После
restart старой формы нет. Условия, defaults/hidden, большие integer, UTF-16,
JavaScript regexp/date semantics проверены. Bun используется только для scalar
примитивов совместимости; JS Form service/question executor не используется.

Реальные model question проверены с одиночными, multiple/custom и пустыми
ответами, cancellation/interruption, независимыми Sessions, history и follow-up.
Ask→once предшествует Form. Найденное сравнением отличие исправлено: whole-action
deny скрывает question; принудительный вызов даёт recoverable TOOL_UNAVAILABLE
с точным model content Original, затем FORM_DONE и свежий NEXT_DONE.

## Финальные проверки

- Native corpus18/18 за185.119s,18 tests в13 группах плюс Root HTTP14.
- Permission regression affected2/2 и полный16/16 с прежними2s deadlines.
- Существующий TUI10/10 за204.150s на том же финальном binary.
- Cargo build/fmt/clippy(-D warnings),36 Rust tests, bridge typecheck и canonical Bun35/35.
- Все14 групп подтверждены на pinned Original3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.
- Реальное хранение форм проверено до/после десятиминутной границы на Rust и Original;
  pending остаётся. Результаты HTTP/TTL повторно использованы при неизменённых
  Form/HTTP/scalar компонентах; availability amendment проверен финальным corpus.
- Все40 наблюдавшихся процессов финального Native прогона завершились; natural
  close≤10s, provider/reader/pipes и временные DB проверены. Source helper roots удалены.

Original question metadata дополнительно содержит generic truncated:false; сравнивается
оговорённая answer/content projection. Непрозрачные IDs, время, namespaces и
JSONL/HTTP/SSE envelopes сопоставлены явно. Некорректные question arguments на
Original сравниваются по классу отказа; Native сохраняет sanitized INVALID_ARGUMENTS.

Сохранены предыдущие сбои тестов/операторов и найденное реальное отличие deny.
Ранние два2s permission timeout не воспроизвелись в affected2/2 и full16/16;
причина не объявляется доказанной. Финальный fixture metadata label1.0.3 сохранён
как выполненный; реальный контрактv1.0.4 закреплён hashes обоих executed briefs
и совпадающим SHA выполненного/текущего теста.

[Структурированная квалификация](rust-native-form-qualification.json).
[История промежуточных результатов](rust-native-form-progress.md).

Interactive question TUI относится к M6.05; остаются полная plugin/config/MCP
интеграция M5, sandbox M4.08 и остальные tool permission gates M4.07.c.
Следующая атомарная поставка — M4.07.c. Родительские counts34/64/95 не меняются.
