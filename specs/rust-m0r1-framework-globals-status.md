# M0.28 — framework globals reference

Статус: принят конечный Original framework-global reference, replay PASS и review CLEAR. M0:28/65 принято,37 остаётся; следующая задача — M0.29.

[Report](evidence/rust-m0r1-framework-globals/report.json), [bindings](evidence/rust-m0r1-framework-globals/bindings.json), [oracles](evidence/rust-m0r1-framework-globals/oracles.json), [audit](evidence/rust-m0r1-framework-globals/cleanup-audit.json).

Две короткие версии source/local и genuine latest9.8.9 сопоставлены с принятыми long-version controls. Четыре completion scripts, sh==bash; invalid shell даёт1. Wizard реально завершён через run-confirmation и proxy GET info/model; Ctrl-C на первом prompt даёт0 без service/model requests. Девять log-level дают одинаковые outer INFO/ERROR записи в файле и ERROR+operational diagnostic в stderr, включая none; различающаяся filtering semantics этим профилем не доказана.

Explicit-server клиент stderr пуст с флагом и без; backend stderr записан отдельной pipe, его среда неизменна. Standalone без флага stderr пуст, с флагом shared parent/child stream с role corroboration. Actual Source parent exits0; точный child wait status unknown. Producer selector потерял zombie argv, поэтому исходные пустые наблюдения сохранены, children независимо восстановлены по first samples и after-snapshot nonrunning. [Derived cleanup proof](evidence/rust-m0r1-framework-globals/cleanup-derivation.json) связывает recorded order/полный10s observer-wait и консервативные bounds около0.52/0.31s; helper scalars10.429/10.238s не объявлены cleanup latency. Без пересъёмки/дополнительных targets.

38 supporting operations,53 mandatory independent mappings,80 observed generations,1404paths absent. Девять launch instances и2 distinct reused network IDs. Шесть actual target proxy requests; внутренних standalone HTTP wire logs целиком не заявлено. Inference/model-completion requests0; empty catalog/provider fixture и private networking сохранены. Sampling не исчерпывающий; строгая source isolation от роли тестировщика не заявлена.

[Sanitized archive](evidence/rust-m0r1-framework-globals/archive-index.json) содержит17 public leaves/generated scripts/rendered frames. Raw diagnostics/streams/operators остаются private/hash-bound; completion scripts не исполнялись. Принятые state/service/auth identities/channel filenames и long-version controls повторно не прогонялись как corpus. Source preflights остаются отдельными runtime controls. Никакого native/platform/whole-command или Cartesian product acceptance.

## Paired v1.0.1 public interface and stable test handoff clarification

Archive Ref points to index, whose archive Ref is tar. Cwd comes from profile recipe, corpus may omit it. Oracle stream requires bytes/SHA256; public_base64 optional. Log source is pipe origin client_stderr/shared_file/managed_server_stderr; logical role in role_annotation. argv_matched true mandatory for target CLI mappings, nullable other roles. Semantic negatives require passing positive base, coherent non-target canonical/hash/archive mirrors and intended semantic rejection (never any pre-existing/stale hash error). Several unittest methods allowed in the one dedicated file; report actual RanN. Tester finishes edits, FINAL stable SHA handoff then stops writing until follow-up; changes require newSHA. No application rerun/version/scope change.

[Qualification](rust-m0r1-framework-globals-qualification.json), [replay](evidence/rust-m0r1-framework-globals/replay-result.json), [review](evidence/rust-m0r1-framework-globals/final-review.md). Шесть matrix residuals приняты;844/125; все969 IDs/operations/variants сохранены.
