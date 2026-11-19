# Публичная проверка Linux ARM64 musl · v1.0

BM01–06, B04, OpenCode 2.0.16, Bun 1.4.2. Сначала план.
Бинарник, rootfs и build evidence доступны по binding. Не
запускать ничего вне согласованной private loopback среды.

Для B04 действуют те же условия версии и жизненного цикла,
что у B01. Успешный `--version` ровно `opencode v2.0.16\n`,
exit 0, пустой stderr, ≤15 с. `serve --stdio --hostname
127.0.0.1 --port 0` объявляет локальный URL. Проверить
авторизованный /api/info с version 2.0.16 и PID дочернего
процесса, typed urls/paths. 503 допустим до deadline 30 с.
После EOF требуется exit 0, reap, ECONNREFUSED. Удаление
runtime root подтверждает coordinator.

Координатор предоставляет wrapper, который делает exec
в Alpine chroot. Wrapper процесс сохраняет PID исполняемого
CLI. B01 и N01 retain прежние exact version lines.
