# M0.04 — mcp add reference

MCPADD01–06, briefs v1.0.1. Focused runtime PASS; итоговое runtime/archive/matrix
review CLEAR, конечный профиль принят. Immutable v2
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`, accepted source-dev runtime.
Это direct config-write reference, не Rust/native parity. Production, прежние
helpers и parser cases не менялись. Модели/сервис/TUI/MCP transport не запускались.

**1/1 unittest,122.717с:**12 вызовов mcp add и2source preflights.
82 отдельных Bun.JSONC.parse tool calls читают fixture snapshots; это не MCP/CLI
операции и не обращения к моделям. Все12CLI заняли <=4,049с при лимите30с.

| Группа | Фактическое поведение |
| --- | --- |
| MCPADD01 local/new | project opencode.json создан; command operands после --, оба env сохранены |
| MCPADD02 remote/overwrite | то же имя заменено на remote с обоими headers; command/environment удалены |
| MCPADD03 priority | последовательно выбраны opencode.json, opencode.jsonc, .opencode/opencode.json, .opencode/opencode.jsonc; только выбранный файл менялся, comments/соседние значения сохранены |
| MCPADD04 global | OPENCODE_CONFIG_DIR/opencode.json создан, все project bytes неизменны |
| MCPADD05 errors | neither/both transports, invalid URL, remote+env, local+header: exit1, empty stdout, точная logical Error line, все project/global bytes неизменны |

Семь успешных вызовов:exit0/empty stderr/exact success stdout+LF. Пять семантических
ошибок:exit1/no signal/no timeout. Остальные framework строки stderr сохранены
приватно и не становятся byte-for-byte oracle.

Примеры actual bytes: [local](evidence/rust-m0r1-mcp-add/local-config.json),
[remote](evidence/rust-m0r1-mcp-add/remote-config.json),
[JSONC с сохранённым комментарием](evidence/rust-m0r1-mcp-add/priority-config.jsonc).
24before/after snapshot sets сохраняют exact bytes как base64, SHA и parsed JSONC;
все hashes проверены. Missing observations[]. Owned root удалён; внешний audit
подтвердил live owned candidates[]; coordinator cleanup не требовался.

## Происхождение, проверки и границы

Initial capture v1.0.0:9CLI (2preflights+2positive+5errors), только owned config.
Он подтвердил repeated options/error channel+exit и определил v1.0.1 oracle.
Capture не является unittest или приёмкой. Его root также отсутствует, actors[],
pinned baseline clean. Требования MCPADD01–06 согласованы в обоих briefs.

До первого focused suite исправлены test bookkeeping, env-value evidence и raw
before/after retention до parser/assertions; affected static review CLEAR. Повторные
JSONC parse одного snapshot удалены. Неуспешных live unittest-прогонов не было.
AST/global names/diff PASS; canonical Bun35/35,3.369с, все35cached. Pyflakes не
установлен; использованы standard-library checks, новых dependencies нет.

[Qualification](rust-m0r1-mcp-add-qualification.json),
[manifest](evidence/rust-m0r1-mcp-add/manifest.json),
[public archive](evidence/rust-m0r1-mcp-add/public-observations.tar.gz):36public
members/150hash bindings.114private entries (CLI/parser stderr и initial raw streams)
исключены из public archive; hashes сохранены. Public logical error lines отдельно
связаны с actual raw hashes; code paths/framework traceback не публикуются.
Executed/final test SHA совпадает. Runtime env/argv/hash inputs и frozen public
briefs/test/coordinator scripts сохранены. Реальные пользовательские config/keys
не использованы.

[CLI matrix](rust-m0r1-cli-profile-matrix.json) закрывает только handler cell в
конечном профиле. Все шесть исходных parameter residual IDs/input_variants остаются
missing/partial подM0.29; exact usages связаны отдельно, принятые parser cases не
повторялись и не выдаются за новый combined pass. Whole command acceptance остаётся
false; platform completeness M0.30/.36 и native parity M6.12 открыты.

Повтор из C/rust/e2e по approved operation.json/env в архиве и
[public runtime contract](rust-m0r1-source-runtime.md):
`python3 -B -m unittest -v test_mcp_add.McpAddTests.test_mcp_add_public_contract`.
PYTHONPATH содержит tests/cli-mcp; OPENCODE_BUN задаёт approved parser executable.
Не требуются server/PTY/endpoint/model calls; все конфигурации под owned roots.
Следующая задача M0.05 — reference mcp auth.
