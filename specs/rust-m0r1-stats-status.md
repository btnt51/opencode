# M0.20 — конечный reference-профиль stats

**Принят конечный reference-профиль; финальное ревью CLEAR.**
STATS01–06, briefs v1.0.7; десять CLI-вызовов/один независимый тест:
**1/1 PASS за 95.288 с**. Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
Production/shared helper не менялись; это source reference, не Rust parity.

## Наблюдаемое поведение

- EMPTY до создания fixtures: точный default текст no activity.
- CURRENT/TODAY/YEAR_PROJECT/ALL_PROJECT: JSON с точными counts, cost, пятью
  компонентами tokens, model/tool reliability и activity. Два настоящих owned Git
  проекта, два пустых SessionInfo templates, шесть импортированных synthetic histories.
  Все submitted message/model/tool/token/cost/time поля подтверждены public export.
- Half-open ranges выбирают message.time.created: OLD=Jan1−1ms, EDGE=midnight−1ms,
  TODAY=midnight, LATE=midnight+1ms, FUTURE=Jan1 следующего года. Completion+1000ms
  не переносит запись через границу. Верхняя динамическая граница сверена с временем
  каждого конкретного CLI; project dot и явный projectID отделяют проект B.
- MODELS/TOOLS/COST/FULL_LIMIT: точные форматированные text views, arithmetic totals,
  tool success/failure/unfinished и p50, limit1 с остаточными counts.
- REFUSED: owned bound non-listening endpoint удержан до завершения вызова;
  natural exit1, stdout пуст, stderr ровно Could not reach server at URL+LF.
  Остальные девять CLI natural exit0, stderr пуст. Inference не выполнялся.

Девять checkpoints подтверждают полные exports всех восьми сессий, точный inventory,
пустой active map, stable health identity и неизменность config. Import может обновить
Info.time.updated; после readback полные canonical exports остаются неизменными.
Все остальные supplied Info поля сохранены. Оригинальные bytes config до/после
совпадают. Frozen helper cleanup true, managed generation nonrunning/root absent;
standalone/private generations0, daemon exitcode не заявляется.

Evidence сохраняется перед assertions/следующими операциями; partial streams/HTTP
bytes остаются приватными и hash-bound. CLI/Git30s, HTTP10s/remaining readiness90s,
service90s/frozen stopped witness10s. Canonical Bun35/35 (35cached,4.243s).
Root independently проверил exact argv/exits/format/JSON oracle/scalars, шесть imports,
восемь histories, девять checkpoints, config/health/cleanup и bindings.

## Сохранённые попытки

Source capture v101-r1 PASS всех десяти случаев и cleanup; это только источник
форматирования. Числа/model/tool/activity independently сверены с literal fixture
арифметикой перед публикацией oracles. Он не заменяет independent test.
Unexecuted draft v102 сохранён отдельно.

Independent R1 v103: setupERROR0.014s до любого CLI; лишняя runtimecopy/ошибочный
ключ hash и evidence namespace. Managed процесс не наблюдался; observer не смог
установить root identity без нужного файла. Metadata-only scan найденных новых
mcp-list-prefix каталогов дал0; прямое доказательство identity отсутствует.
Independent R2 v105: preflightFAIL1.466s, неверный cwd без installed JSX runtime.
Stats CLI/server не запускались. Frozen cleanup true/root absence подтверждены
через helper profiles, но объявленный stats artifact был неполным.
После двух ошибок analyst повторно проверил корневую причину: v1.0.6 уточнил
bootstrap cwd всех process calls и whole inherited evidence serialization.
R3 прошёл полный corpus1/1 за93.955s. Первое ревью нашло только STATS05: при body read exception уже известный HTTP status мог теряться. Результат normal-path R3 сохранён без приёмки. После v1.0.7 status сохраняется до body read; текущий R4 повторяет тот же corpus, без новых случаев/изменения чисел.
Обе ранние ошибки остаются ошибками стенда, не результатами stats.

[Qualification](rust-m0r1-stats-qualification.json),
[fixture](rust-m0r1-stats-public-fixture.json),
[oracles](rust-m0r1-stats-public-oracles.json),
[manifest](evidence/rust-m0r1-stats/manifest.json),
[archive](evidence/rust-m0r1-stats/public-observations.tar.gz),
[matrix reconciliation](evidence/rust-m0r1-stats/matrix-reconciliation.json).
Original JSON/streams/config/session/system PRIVATE/hash-bound; публикуются
отдельные recursive projections и определения синтетических fixtures.

Матрица806accepted/163missing;969ID/original operations/variants
сохранены, семь parser/help IDs переиспользованы. Двенадцать parameter residuals
missing/partial M0.29; standalone и seeded default heatmap/calendar TEXT не доказаны.
JSON activity/date values доказаны. Wholecommands0, Rust/native/platform parity
не принят; RUN09/MODELS06M6.12 открыты. Следующий **M0.21 upgrade/update**.
