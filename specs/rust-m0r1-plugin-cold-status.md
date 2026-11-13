# M0.25 — холодная инвентаризация plugin CLI

Статус: принят конечный reference-профиль M0.25; replay PASS и итоговое review CLEAR.

Pinned Original: `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. Production code не менялся.
Семь целевых captures: unknown-child и три независимые cold→settled пары.
Во всех cold-профилях Original вернул пустой инвентарь с exit0; functional.complete=false.
После integration/plugin activation инвентарь содержит настроенный fixture.server
с точной Git-ревизией; settled-вывод сохранён полностью.

[Public report](evidence/rust-m0r1-plugin-cold/report.json),
[bindings](evidence/rust-m0r1-plugin-cold/bindings.json),
[cleanup audit](evidence/rust-m0r1-plugin-cold/cleanup-audit.json),
[retained attempts](evidence/rust-m0r1-plugin-cold/retained-attempts.json).
Физическая очистка проверена для62процессов;17обязательных CLI/service/controller
идентичностей подтверждены независимым sampler. Все owned временные каталоги отсутствуют.
Sampling не исчерпывающий; короткие вспомогательные процессы могут быть пропущены.

В M0 принято25/65; осталось40. Следующая задача — M0.26.
[Qualification](rust-m0r1-plugin-cold-qualification.json), [replay](evidence/rust-m0r1-plugin-cold/replay-result.json), [review](evidence/rust-m0r1-plugin-cold/final-review.md).
Whole-command/native/platform/remote compatibility не принимаются этим профилем.
