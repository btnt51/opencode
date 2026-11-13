# M0.27 — residual debug/config/environment reference

Статус: принят конечный source-reference профиль M0.27; replay PASS и итоговое review CLEAR. M0:27/65 принято,38 остаётся; следующая задача — M0.28.

[Report](evidence/rust-m0r1-debug-residual/report.json), [bindings](evidence/rust-m0r1-debug-residual/bindings.json), [oracles](evidence/rust-m0r1-debug-residual/oracles.json), [cleanup audit](evidence/rust-m0r1-debug-residual/cleanup-audit.json).

D01 unknown-child и D02 literal `__invalid__` дают natural exit1. F01/F02 действительно читают XDG config без OPENCODE_CONFIG_DIR: полные config/agents objects совпадают с независимыми pre-runtime expectations, точные CLI bytes и порядок ключей сохранены отдельно. T01 upward/T02 explicit config: настоящий source TUI с owned authenticated --server показывает Select agent, уникальные ID и описания в одном rendered frame, завершается natural exit0. Модельные запросы не выполнялись.

D01/D02/F01/F02 принятые наблюдения сохранены из v101-r2; первые неуспешные T captures не квалифицируются. В v102-r1 повторены только T01/T02 с объявленным синтетическим паролем. Предварительный v101-r1 не запускал target CLI из-за синтаксиса временного адаптера. Private оригиналы всех попыток сохранены в Q; публично доступны только sanitized leaves/frame projections и hash-bound private descriptors в [индексе](evidence/rust-m0r1-debug-residual/archive-index.json).

49 supporting operations,26 обязательных process mappings,70 independently sampled generations,2332 удалённых пути,7 отдельных launch instances с3 distinct повторно используемыми kernel network IDs. Service shutdown Original возвращает130 после SIGTERM; TUI shutdown0 в пределах0.54s. Sampling не исчерпывающий; строгая изоляция исходников от роли тестировщика не заявлена.

Повторное исполнение принятых state P01–P23/debug reference/startup/root A/B/H02 не выполнялось: точные qualifications связаны в accepted-bindings. H01 failure не переименован в успех. Полный command/native/platform/crossproduct parity не заявлен; channel breadth остаётся M0.28, platform M0.36. Семь matrix residuals приняты; сохранены все969 IDs/operations/variants. Матрица838/131. [Qualification](rust-m0r1-debug-residual-qualification.json), [replay](evidence/rust-m0r1-debug-residual/replay-result.json), [review](evidence/rust-m0r1-debug-residual/final-review.md).
