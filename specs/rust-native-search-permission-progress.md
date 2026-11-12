# M4.07.c1 — промежуточный checkpoint search permissions

**Не принято.** Конечный контракт SPERM01–06 v1.0.1:12 потоков/25toolcalls,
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
