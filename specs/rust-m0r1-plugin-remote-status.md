# M0.26 — remote plugin reference

Статус: принят конечный reference-профиль M0.26; replay PASS и итоговое review CLEAR.
M0:26/65 принято,39 остаётся; следующая задача — M0.27.

[Public report](evidence/rust-m0r1-plugin-remote/report.json),
[bindings](evidence/rust-m0r1-plugin-remote/bindings.json),
[oracles](evidence/rust-m0r1-plugin-remote/oracles.json),
[cleanup audit](evidence/rust-m0r1-plugin-remote/cleanup-audit.json).

Два независимых R/G профиля по10команд: registry1.0.0→1.1.0 и настоящий HTTP Git
с commitA→B. Установка подтверждена реальными fetches, точными installed bytes
и полным resolved version. Check не устанавливаетB; update устанавливаетB.
При503 Original сохраняет current-status и exit0 в check/update; это отдельное
reference-наблюдение, не утверждение об ошибке CLI или native parity. Missing404
даёт exit1 с private/hash-bound diagnostics. Remove/repeat сохраняет sentinel,
удаляет target из config/inventory после публичного reload, оставляет cache/markerB.

20target captures,42API HTTP,81registry/Git HTTP,6transitions.26mandatory
CLI/service/controller/endpoint identities независимо наблюдались.70processes
не running,1180namespace paths отсутствуют, оба private network namespaces
освобождены. Sampling не исчерпывающий. G umask доказан inherited common launcher,
прямойG sample не заявляется.

Canonical bun check PASS:0warnings/errors,35/35 typechecks cached. Тестер получил
самостоятельный public contract и frozen artifacts; application execution остаётся
у Root. [Qualification](rust-m0r1-plugin-remote-qualification.json), [replay](evidence/rust-m0r1-plugin-remote/replay-result.json), [review](evidence/rust-m0r1-plugin-remote/final-review.md).
