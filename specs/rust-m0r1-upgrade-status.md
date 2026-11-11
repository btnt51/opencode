# M0.21 — конечный reference-профиль upgrade/update

**Принят конечный reference-профиль; финальное ревью CLEAR.**
UPGRADE01–06, briefs v1.0.3; шесть upgrade/update вызовов,
двенадцать compiled-version probes, один независимый тест:
**1/1 PASS за 59.899 с**. Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
Production/shared helper не менялись; это source reference, не Rust parity.

## Наблюдаемое поведение

На каждый случай создаётся отдельный HOME с настоящим compiled A9.8.7 в
HOME/.opencode/bin/opencode. Installer получает только owned HOME; исходные
бинарники и пользовательская установка не меняются. Версии/хеши A/B взяты из
ранее принятого artifact manifest, Linux arm64/glibc, channel dev.

- SAME upgrade v9.8.7 сам определяет curl, показывает already installed/Done,
  exit0, запросов нет, A сохранён. Публичного --dry-run нет: это version skip.
- LATEST upgrade запрашивает metadata дважды, получает настоящий installer и
  archive, exit0; destination bytes становятся точным B9.8.8.
- EXPLICIT upgrade v9.8.8 --method curl и ALIAS update с тем же хвостом отдельно
  заменяют A на точный B, exit0. Полные нормализованные stdout и HTTP sequence равны.
- DOWNLOAD_FAILURE: metadata200/installer503, exit1, no replacement, A запускается.
- INSTALL_FAILURE: metadata/installer/probe200 и invalid20-byte archive200,
  настоящий installer отказывает, exit1, A запускается и имеет исходный hash.

Pinned installer bytes неизменны, менеджер/installer не подменён. Два настоящих
HTTPS origins обслуживает local no-forwarding CONNECT/TLS fixture. Проверяется
связь authority+Host+resource; ephemeral CA trusted только внутри child env,
TLS verification включена, системные DNS/trust не меняются. Все19 HTTP requests
и CONNECT transcripts проверены, неожиданные запросы отвергаются. Это не inference.

В каждом случае сохранены actual binary BEFORE/AFTER metadata и version results,
shim type/hash, config/sentinel/shell snapshots; исходные bytes не меняются.
Success создаёт регулярный opencode2 shim с проверенным hash; skip/failures — нет.
Полный UI сравнивается после удаления только конкретных raw spinner frames перед
CSI stripping. Остальные строки/символы сохраняются, stderr всех шести пуст.

Actual start/reap/exit/signal/timeout/fallback/elapsed проверены; CLI120s,
sourcepreflights30s, fallback2s, fixtureworkers10s. Frozen helper cleanup и root
OS witness подтверждены; все наблюдавшиеся owned processes nonrunning/rootabsent,
service startup не запрашивался. Daemon exitcode не заявляется.
Canonical Bun35/35 (35cached,3.427s). Финальное ревью CLEAR.

## Предварительные прогоны

Capability capture подтвердил реальную замену A→B через compiled CLI и curl.
Six-case capture подтвердил все случаи/alias/preservation/cleanup и послужил
источником публичного форматирования. Это не independent acceptance. Before-exec
SHA первоначального fixture проверен; оригинальная source copy не сохранена,
фактический bytecode hash-bound. Финальный independent source сохранён полностью.

Independent R1 v102 завершился preflightFAIL4.166s: рабочий bootstrap отсутствовал,
process_started=false/exitNone. Ни приложение, ни upgrade не запускались. Fixture
остановлен/root удалён. v1.0.3 уточнил actual inner attributes, записываемые actual
metadata BEFORE assertions и actual helper cleanup. Текущий R2 выполняет тот же
corpus; исходные expected failure exits1 не являются ошибками теста.

[Qualification](rust-m0r1-upgrade-qualification.json),
[public resources](rust-m0r1-upgrade-public-resources.md),
[public oracles](rust-m0r1-upgrade-public-oracles.json),
[manifest](evidence/rust-m0r1-upgrade/manifest.json),
[archive](evidence/rust-m0r1-upgrade/public-observations.tar.gz),
[matrix reconciliation](evidence/rust-m0r1-upgrade/matrix-reconciliation.json).
Original streams/config/shell/sentinels/diagnostics/key PRIVATE/hash-bound;
публикуются отдельные recursive projections и synthetic fixture definitions.

Матрица807accepted/162missing;969ID/original operations/variants
сохранены, пять parser/help IDs переиспользованы. Два parameter residuals target/method
missing/partial M0.29. Другие методы/platforms/native parity открыты M6.12;
wholecommands0. Failure preservation до replacement не доказывает generalized
transactional rollback. RUN09/MODELS06M6.12 открыты. Следующий
**M0.22 uninstall**. Полный перенос M0–M8 остаётся открытым.
