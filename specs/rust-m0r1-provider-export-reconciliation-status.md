# M0.31.r01 — Provider exports

**Принято в попытке1/14**, осталось13попыток. 11механических проверок PASS; публичная QA PASS (43dispositions/выборочные соответствия), review CLEAR.
43provider namespace/value-export mappings сверены с45закреплёнными источниками.
Доказательство только K: Original-модули не импортировались и не исполнялись.
Type-only declarations вне данного сравнения value exports; их наличие не
объявляется ошибкой или доказательством полного покрытия типов.
[Таблица43строк](rust-m0r1-provider-export-reconciliation-reference.md).

M0.31 partial; далее M0.31.r02 —23media declarations. Wildcard/subpath/dynamic/
operationIDs остаются r03–r06. M0.30.r04/r05 ждутM0.36.
M0 остаётся29/65, matrix968/1/969,193parents42/58/93; runtime/native/Rust не приняты.

[QA](evidence/rust-m0r1-provider-export-reconciliation/public-validation1.json),
[ревью](evidence/rust-m0r1-provider-export-reconciliation/review1.json).
Ручная смысловая проверка выборочная; полная сверка43ID/sets машинная.
