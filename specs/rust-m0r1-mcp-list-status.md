# M0.06 — settled mcp list reference

Focused runtime **1/1 PASS, три профиля, 65.961с**.
Итоговое runtime/archive/matrix review **CLEAR; конечный reference принят**.
MCPLIST01–04, paired briefs v1.0.4; pinned V2 source CLI reference.

| Профиль | Точный stdout (каждая строка заканчивается LF) |
| --- | --- |
| Empty | `No MCP servers configured` |
| Connected | `✓ a     connected`, затем `✓ zulu  connected` |
| Failed initialize | `✗ broken  failed: Connection closed` |

Все три CLIexit0/stderrempty. Ошибка transport отображается в списке; это не
ошибка выполнения CLI. Config byte/hash unchanged. Один owned managed service,
одинаковые public PID/version/URLs в трёх каталогах. Перед каждой командой
фиксировался settled /api/mcp; cold/pending timing этим профилем не принимается.

Connected fixtures действительно получили initialize → notifications/initialized
→ tools/list; при public stop записали stdin_closed. Broken получил initialize
и записал intentional_exit23 без ответа. Намерение fixture не объявляется
наблюдением OS exit code. Внешний observer подтвердил live generation сервиса
и двух connected fixtures, затем nonrunning исходного сервиса и reaping всех
трёх опубликованных childPID. Для failed child сохраняется фактическое наличие
или отсутствие live witness; оно не выдумывается. Owned root удалён, public stop
и точный status stopped+LF подтверждены с десятисекундным deadline после stop.

Initial capture v1.0.1-r1 сохранил три oracle и cleanup; он не является final
unittest acceptance. Статические замечания к тесту исправлены до первого app
suite; после двух correction rounds аналитик перепроверил launcher root cause
и выпустил v1.0.4. Harmless Python-child smoke через тот же helper PASS: запуск,
captured output, exit и reap; app calls0. Это не подмена трёх app profiles.

Канонический Bun check **35/35, 3.345с, все cached**; AST/global names/diff PASS.
Production и shared helpers не менялись. Frozen executed test/fixture/briefs и
runtime inputs связаны SHA256, оригинальные partial observations сохранены.

Доказательства: [qualification](rust-m0r1-mcp-list-qualification.json),
[manifest](evidence/rust-m0r1-mcp-list/manifest.json),
[public archive](evidence/rust-m0r1-mcp-list/public-observations.tar.gz),
[matrix reconciliation](evidence/rust-m0r1-mcp-list/matrix-reconciliation.json).
Динамический password и raw helper streams исключены из public archive и
hash-bound; объявленные synthetic fixture literals в frozen sources сохранены.
Реальные аккаунты, credentials, модели и внешний network не использовались.

Все969ID и исходные operation/input_variants сохранены; только один mcp/list
handler получает scoped reference. Все parameters/cross-cutting/targets прежние,
whole commands accepted0. Auth-status/remote/reconnect/tool execution и native
transport/CLI parity M5.15/M6.12 остаются открытыми, как и полный M0–M8.

Следующая задача **M0.07 — reference mcp logout**.
