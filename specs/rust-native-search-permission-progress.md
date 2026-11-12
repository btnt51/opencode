# M4.07.c1 — промежуточный checkpoint search permissions

**Исторические checkpoint; финальный результат принят ниже.** Конечный контракт SPERM01–06 v1.0.1:12 потоков/25toolcalls,
23 внутренних Original counterparts и2Native-only guard cases. Полный M4.07.c
и родитель M4.07 остаются частичными; c2 shell и c3 external_directory открыты.

Rust-реализация frozen: разрешён configured search, независимое объявление glob/
grep, pattern-based requests до поиска, existing decisions/lifecycle и явные
временные external guards. Изменены только3Rustфайла. Build/fmt/clippy/Cargo36,
bridge typecheck и canonical bun run check (35 tasks) прошли.

Настоящий grep R через normal-serveHTTP/SSE прошёл на Rust и pinned Original:
patternresource/metadata, отсутствие результата доonce, invalid/stale controls,
точный model content и metadata, события и неизменность файлов. Sourcehelper
очищен. Принятые trusted-search19invocations (2unittests) прошли новым binary.

Это не заменяет основной25call corpus. Независимый тестер дописывает runnable
flows; ранние draft/AST проверки не засчитаны как runtime coverage. Далее Native
25calls → Original23internal → affected regressions → finalreview → commit/приёмка.
Оба external guard случая Native-only: полнота внешних путей не принимается доc3.

[Проверяемые результаты](rust-native-search-permission-progress.json).


Первый основной прогон:14unittests,4failures/2errors; он НЕ принят. Уточнён
Native leaf output.message отдельно от canonical modelcontent. Исправляются
маркер fixture, неподдерживаемый2s timeout Session.interrupt и смена providerURL
при pending-claimrestart (production корректно дал RECOVERY_CONFIG_MISMATCH).
Ревью требует строгих общих metadata/count/content и cleanup assertions.
Production review не нашло подтверждённых дефектов; unchanged hashes совпадают
со сборкой. Affected Form1/4 прошли2/2. Тестер исправляет только свой файл;
исходные ошибки/захваты сохраняются. Следующий прогон affected, затемfull25.


Уточнение v1.0.2: fresh item после pending-claimrestart требует явной
session.awaitIdle перед admission, иначе корректно становится steer старогоroot.
Affected05/07/08/10 прошлиv101;11 прошёлv102 сidle boundary. Existingfile-permission
deny/reject/feedback/interrupt regression4/4 прошёл. Финальный Native corpus
запущен отдельно; его результат и Original23 ещё не объявляются принятыми.


Final Native v1.0.2:14/14 за159.052s, фактические25 уникальных toolcalls,
22tool.completed;3 прерваны reject/interrupt/close по контракту. Проверены56
provider tool-message observations: output/metadata/isError не утекли в provider.
14 строгих natural-close receipts; DB/provider cleanup без ошибок, файловые
snapshots идентичны, все наблюдавшиеся процессы завершились. Runtime audit сохранён.
Original попытка1 прошла flows1–5, затем обнаружила подтверждённый HTTP400
сериализации необязательного metadata.path в pending-list. Реальный SSE
permission.asked соответствует Native. Amendmentv103 сохраняет exact arguments и
400, разрешает coordinator получить запрос через authenticated SSE до work и
ответить через настоящий HTTPreply; это не приёмка Original pending-list parity.
Повтор Original23 запущен; результат пока не принят. Native tests неизменны.


Финал: Original23/23 PASS, final review SPERM01–06 CLEAR. M4.07.c1 принято.
[Конечный акт](rust-native-search-permission-status.md); c2/c3 и родитель M4.07
не закрыты. Ранние ошибки выше сохранены как история, не текущий статус.
