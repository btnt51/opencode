# Linux ARM64 musl B04 · реализация v1.0

M0.36.r02, 1-031. BM01–06. Baseline
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`, приложение 2.0.16.
Штатная release-сборка хостовым Bun 1.4.2 с
`BUN_COMPILE_RELEASE=bun-v1.4.2`, target
`opencode-linux-arm64-musl`, `--skip-install` и новым outdir.
Веб-ресурсы входят в артефакт.

Проверить исходный выпуск Bun, Alpine aarch64 minirootfs 3.23.8
и пакеты libgcc/libstdc++ с подписанной проверкой apk внутри
отдельного root. Проверить ELF AArch64 и musl ABI. Приложение
запускается на ARM64 ядре в Alpine chroot в приватных
user/mount/PID/net namespaces с loopback. Все записываемые
каталоги находятся в owned root. B01 и N01 сохраняются.

Проверить `--version`, JSON ready, HTTP /api/info, EOF, reap,
ECONNREFUSED и удаление runtime root. Build ≤600 с, runtime ≤85 с.
Записать собственные hashes, subprocess outcomes и остатки
на матрице. Статус целой 1-031 остаётся частичным.
