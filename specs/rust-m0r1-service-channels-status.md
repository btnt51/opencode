# M0.23.b — живые service-каналы

Независимый тест 1/1 PASS за 114.603 с; все B01–B08 завершены. M0.23.b принят; финальное ревью CLEAR.
Шесть бинарников собраны официальным скриптом pinned Original, version9.8.9,
каналы latest/beta/next/prod/feature/a/feature?a. Baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.

Проверены точные CLI потоки/exit, authenticated /api/info, регистрация,
сохранение PID/identity при повторном start и замена при restart; stop завершает
процесс и закрывает listener. B07 подтверждает общий service.json latest/beta/next;
B08 — общий service-feature-a.json для feature/a и feature?a. Все восемь roots
изолированы, кроме явно общих namespaces внутри B07/B08.

52 semantic CLI calls,79 compiled CLI calls вместе с setup/cleanup,8 source
контролей,24 HTTP200. Root независимо подтвердил16 actual generations,
хеши исполняемых файлов и объявленные synthetic env markers; остановку прежних
поколений в пределах10с. Config bytes/sentinels/artifact hashes/modes сохранены;
DB наблюдалась только как nodes. Helper cleanup True, root удалён, наблюдавшихся
живых процессов не осталось. Canonical Bun: lint0/0,typecheck35/35 cached.

[Qualification](rust-m0r1-service-channels-qualification.json),
[oracles](rust-m0r1-service-channels-public-oracles.json),
[builds](evidence/rust-m0r1-service-channels/build-manifest.json),
[independent evidence](evidence/rust-m0r1-service-channels/independent-manifest.json).
Raw Original JSON/streams/credentials private/hash-bound; в архиве recursive projections.
Initial B01 capability фиксировал только формат; он не заменяет независимые B01–B08.

Production не менялся; Rust/platform/web/TUI/whole-command acceptance не заявлена.
Parent M0.23 остаётся частично выполненным: далее c, три legacy/host-failure cases
и полная сверка16matrixcells. M0 по-прежнему22/65 accepted.

Первый full8 run прошёл, но review потребовал четыре уточнения теста.
Проверки service-local namespace, connection refusal, fallback flag и раннего
setup/cleanup evidence исправлены владельцем теста; весь8корпус повторён.
Первый run сохранён отдельно и не подменяет финальную приёмку.
