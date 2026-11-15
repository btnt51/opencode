# Запуск Config/catalog observation

Контракт: [public tester brief v1.5](rust-m0r2-config-catalog-discovery-tester-brief-v1.5.md).
Изолированный target запускается один раз на зарезервированную попытку; launcher
использует собственные attempt-specific directories и отказывается их перезаписывать.
Из корня worktree, с разрешением private namespaces/netlink:

```sh
/usr/bin/unshare --user --map-root-user --mount --pid --fork --net --mount-proc /usr/bin/python3 /home/btnt51/ai/opencode/rust/e2e/tests/config-catalog-discovery/namespace-launcher.py
```

Launcher меняет cwd на owned project и запускает command-first Bun test с no-env-file,
no-install, собственным bunfig/preload=[], timeout240s/bail1 и чистым env. Dependencies
заранее связаны с pinned packages/Effect4.0.0-rc.112; установка не требуется.
Перед импортами сохраняются namespaces/interfaces/routes, az absence; разрешён только lo.
После первого failure — STOP и только cleanup. Scope-close watchdog10s, общий230s
внутри240s bound; сохраняются реальные markers/timestamps, signals и cleanup outcomes.
Raw Bun output предназначен координатору/reviewer; tester читает только публичные
JSON artifacts. Не запускать этот launcher повторно в уже использованной попытке.
