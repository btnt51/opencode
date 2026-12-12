# 5-036 / M4.10.r02 — реализация v1

Кандидат `4d4e9663bec71ee290aed87282ab8f1a3bb06196`. Один benign remote MCP `echo`, HTTP loopback `/mcp`, OAuth выключен, protocol legacy, codemode false. Native logical Agent с instructions v2 и явным allow permission для `echo_echo`.

**MCPPOLICY01.** Флаг `--mcp-policy ABS_JSON` задаёт trusted caller policy из файла вне Location. Профиль `{"enabled":true,"allow":["echo"]}` разрешает существующий endpoint из project `opencode.json`. Реальные initialize/catalog и один echo call `{message:"MCP_ALLOWED"}`. MCP `tools/list` и `tools/call` используют имя `echo`. Провайдер получает схему с именем `echo_echo` и instructions. Tool result `Echo: MCP_ALLOWED` в history и continuation, затем `MCP_DONE`.

**MCPPOLICY02.** Профиль `{"enabled":true,"allow":[]}` запрещает echo до первого MCP соединения. Ноль TCP accepts и HTTP requests. Echo schema, instructions и tool result отсутствуют. Обычный модельный provider выполняет запрос и возвращает `MCP_UNAVAILABLE`. Project config не предоставляет отсутствующее разрешение. Невалидный или нечитаемый явный профиль даёт INVALID_ARGUMENTS, без fallback. Без флага сохраняется исходное поведение.

**MCPPOLICY03.** Только owned fixtures/synthetic данные в private loopback-only spaces. Проверить неизменность profile/project, штатный MCP DELETE для allow, завершение Agent, provider и listeners. Capture/cleanup failure исключает PASS.

Allowed production paths — `rust/cli/src/agent.rs`, `rust/cli/src/mcp.rs`, при необходимости `agent/logical.rs` и CLI help. Переиспользовать узкий echo adapter, parse trusted profile при запуске, gate до discover transport. Сохранить default fingerprint и учесть эффективную явную политику в recovery. Новые URL и transports не требуются.

К-основание: pinned `0cb1d0f04e…`, `packages/core/src/sandbox.ts`, `packages/core/src/mcp/index.ts`, `packages/core/src/mcp/connection.ts`. При sandbox policy trusted outside-Location allowlist применяется до transport. Runtime `rust/target/epic5-5-036-a1/original-mcp-policy.json` подтвердил allow: connected, echo tool/guide, результат и DELETE. Deny: failed MCP catalog entry, ноль accepts/requests, обычный provider завершился. Native не вводит status API.

Обязательны focused public Native, existing m3-mcp-guidance, unchanged plugin-instance selection/cleanup и reference-guidance client, bridge typecheck, Rust fmt/build/test/clippy, canonical check и ревью. Тестовый владелец работает отдельно в `rust/e2e/tests/native-mcp-policy/`. Cancellation относится к 5-038.
