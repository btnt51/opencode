# M4.07.c1 — permissions glob/grep

**M4.07.c1 принято; финальное ревью CLEAR.** Реализация: rust-continuation
7a17009c48. SPERM01–06:12 потоков/25 вызовов; Native test v1.0.2,
Original observation amendment v1.0.3. Родитель M4.07 остаётся частичным.

Rust поддерживает permission-config для search: доступность glob/grep проверяется
независимо, ресурсом служит pattern, allow/deny/ask выполняются до поиска.
Проверены once/always/reject/feedback, grants через restart, configured deny поверх
saved allow, interrupt/close и дальнейшая работа той же Session. Ошибки сохраняют
канонический model content и отдельный structured Native output.

- Native:14/14 unittest за159.052s,25 фактических уникальных вызовов.
- Original:23/23 внутренних вызова в11 потоках на pinned
  3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a, после Native.
- Дополнительно настоящий HTTP/SSE grep ask→once на Rust и Original.
- Regression:trusted search19 вызовов/2tests, Form2tests, file-permission4tests.
- Cargo build/fmt/clippy(-D warnings),36 Rust tests, bridge typecheck, Bun35tasks.
-14 natural-close receipts без fallback; provider/socket/thread/DB cleanup;
  snapshots неизменны; наблюдавшихся оставшихся процессов нет.
-56 наблюдений provider tool messages без Native output/metadata/isError.

Original имеет собственный дефект pending-list HTTP API: необязательные поля
metadata с undefined приводят к400. Для8 вызовов сохранены400 и настоящий
authenticated permission.asked SSE с точными данными запроса; решения отправлены
через реальный HTTP reply, после settlement проверен пустой pending list.
Аргументы вызовов сохранены. Это доказывает search permission semantics, но
не объявляет исправленным Original API или полную pending-list parity. Native
list/get проверены обычным способом.

Два внешних пути — Native-only provisional guards: absolute external и outward
symlink запрещены до search/request. Полный external_directory/worktree parity
остаётся M4.07.c3; sandbox — M4.08. Shell permissions — следующая M4.07.c2;
существующая subprocess/pipe/process-group isolation сохраняется.

Ранние failed прогоны и исправления test fixture сохранены в
[истории](rust-native-search-permission-progress.md). Конечные hashes, команды и
результаты — [qualification](rust-native-search-permission-qualification.json).
Локальные raw artifacts:rust/target/qualification/native-search-permission-v102-r4-final;
Original — original-main-r2. Root operators и inputs сохранены рядом с результатами.
Финальный Native запуск:python3 -B -m unittest discover
-s tests/native-search-permission -p test_search_permission.py -v из rust/e2e;
переменные и fixture описаны в [operation](rust-native-search-permission-test-operation.md).
Новые запуски используют отдельные owned fixtures/artifact directories.
