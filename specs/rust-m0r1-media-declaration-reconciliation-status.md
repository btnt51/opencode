# M0.31.r02 — Media declarations/public shapes

**Принято в попытке1/14**, осталось13попыток. 13механических проверок PASS/294shapeRefs; публичная QA PASS (23dispositions/выборочные shapes), review CLEAR.
23media IDs/22protocol modules;9queued/8stream/6inline,10image/5speech/4transcription/4video.
115path states:29literal/38dynamic/48absent. Source metadata gate PASS;
136signature/schema declarations с30source identities; Frame/State opaque.
Fal helper и отдельный Stability upscale сохранены.
[Таблица23строк](rust-m0r1-media-declaration-reconciliation-reference.md).

Только K: Original-модули не импортировались и не исполнялись. Типы/schema values
не доказывают defaults, validation, wire, cancellation или иные runtime effects.
Имена и schema-inferred aliases раздельны; нет полного рекурсивного раскрытия типов.
M0.31 partial; далее M0.31.r03 — wildcard/subpath exports. M0.30.r04/r05 ждутM0.36.
M0 остаётся29/65, matrix968/1/969,193parents42/58/93; native/Rust не приняты.

[QA](evidence/rust-m0r1-media-declaration-reconciliation/public-validation1.json),
[ревью](evidence/rust-m0r1-media-declaration-reconciliation/review1.json).
Ручная смысловая проверка выборочная; полная сверка IDs/metadata/refs машинная.
