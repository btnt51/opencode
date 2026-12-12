# 5-020 / M4.09.r01 — реализация v2

**NETALLOW01.** Явный `agent --shell-network-policy ABS_JSON` на Linux с logical shell. Документ `{"allow":[{"host":"10.77.0.1","ports":[OWNED_PORT],"private":true}]}` содержит один канонический RFC1918 IPv4, один целый порт 1–65535 и private true. Неизвестные/неподдержанные входы дают INVALID_ARGUMENTS до READY. Без опции применяется прежний trusted shell. Один реальный model shell call выполняет HTTP GET `http://10.77.0.1:OWNED_PORT/`. Upstream видит один GET. Exact stdout `PB_ALLOWED\n`, stderr пуст, exit0, signal null, timedOut/cancelled/truncated false.

**NETALLOW02.** При включении command проходит Linux bwrap без host network и pinned broker/relay. Проверка CWD внутри workspace, read-only runtime mounts и writable workspace. Удалить унаследованные proxy variables и задать значения из pinned restricted assembly. Ошибка приобретения broker или запуска обязательного wrapper даёт recoverable structured `NETWORK_POLICY_UNAVAILABLE` и не запускает trusted shell. Завершение самого wrapper до запуска команды также не допускает fallback. Точный witness — отличающийся net namespace команды и реальный запрос к внешнему для неё owned listener. Raw command execution остаётся у native shell owner.

**NETALLOW03.** Связать completion/history/provider по call ID и содержимому. Два requests и `NET_DONE`. Штатная очистка shell process group, relay, broker lease, bridge, provider/upstream и test namespace. Ошибки capture не заменяют primary failure.

Pinned reference — accepted M0.58.r03 projection и child receipt. Старый реальный bwrap/relay GET вернул `PB_ALLOWED\n` при `10.77.0.1/32` на единственном lo и без default routes. SandboxNetwork совпадает с 2.3.2 по байтам. Изменение sandbox.ts относится к пути импорта Effect. Сохранить привязку версий и scope. Один Native controlled run достаточен для этого наблюдения.

Rust writes — `rust/cli/src/agent.rs`, `agent/logical.rs`, `agent/shell.rs`, новый `agent/shell_network.rs`. Использовать существующие Config/recovery identity и shell pipes/cancellation. Учитывать configured network profile при сериализации ошибок. Release broker после каждого результата, сохраняя исходную ошибку. Не держать Bridge lock на время команды.

Bridge writes — `rust/bridge-host/main.ts` и новый `shell-network.ts`. Лениво переиспользовать `SandboxNetwork.makeBroker` через Effect Scope. Internal `shell.network.open` принимает `policy` из JSON выше и возвращает `{lease,root}`. `shell.network.close` принимает `lease` и возвращает null. Validate input, release scope on error/close/shutdown. Shell runner запускается Rust.

Проверки — controlled GET, явный unavailable broker, invalid profile, trusted shell regression, Rust build/fmt/test/clippy, bridge typecheck, canonical check и ревью. DNS, CONNECT, внешние адреса, provider/MCP и отдельные proxy-deny/redirect cases остаются за пределами приёмки.
