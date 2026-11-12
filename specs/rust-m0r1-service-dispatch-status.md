# M0.23.a — service dispatch

Независимый тест 1/1 PASS за 21.994 с. M0.23.a принят; финальное ревью CLEAR.
Три фактических вызова Original: bare service показывает справку (exit 0),
status возвращает stopped (exit 0), неизвестная подкоманда показывает ту же
справку и точную ошибку (exit 1). Обе контрольные команды также прошли.
Полные потоки сравниваются с отдельным публичным oracle без нормализации.

Девять выбранных config/registration/database nodes остаются отсутствующими;
возможный fixture opencode.json сохранён. Очистка helper вернула True;
временная корневая директория удалена, наблюдавшиеся дочерние процессы завершены.
Endpoint не публиковался: отдельная проверка listener не заявлена.
Canonical bun run check: lint без ошибок, typecheck 35/35 (cache).
Production не менялся. Это reference-профиль оригинала, не Rust parity.

[Qualification](rust-m0r1-service-dispatch-qualification.json),
[oracles](rust-m0r1-service-dispatch-public-oracles.json),
[manifest](evidence/rust-m0r1-service-dispatch/manifest.json).
Существующие STATE/SERVICE/LIFECYCLE-v1.5 результаты привязаны по SHA;
они не запускались повторно. Архив содержит публичные источники и projections;
полные исходные observations остаются private/hash-bound.

**M0.23 остаётся частично выполненным.** Далее b: восемь сценариев живых
каналов; затем c: три legacy/host-failure сценария и полная сверка parent.
Число принятых задач M0 остаётся 22 из 65.
