# M0.05 — mcp auth reference

Focused runtime **3/3 PASS, 205.349с**; итоговое runtime/archive/matrix review
**CLEAR; конечный reference принят**. MCPAUTH01–04, paired briefs v1.0.4.
Это конечный source CLI reference на pinned V2 baseline, не Rust/native parity.

| Ветка | Подтверждённое поведение |
| --- | --- |
| Accept | callback200, CLIexit0/empty stderr; initialize401→metadata200→authorize302→token200, PKCE valid; ровно один credential, тот же ID после настоящего service restart с новым положительным PID |
| Reject | callback400, CLIexit1 и logical `Error: Authentication failed: MCPAUTH_REJECTED`; нет success line, token exchange или credential; callback закрывается |
| Pending SIGINT | CLIexit130/empty stderr, no signal/fallback; initialize+metadata only, no authorize/token/credential; callback остаётся до public service stop |

Все три профиля независимы, используют owned config/DB/home и loopback OAuth
fixture со static client registration. Config byte/hash unchanged. Клиенты reaped
без fallback; public service stop/status, callback closure в пределах10с после
stop. Все owned roots удалены. Независимый OS observer подтвердил четыре реальных
поколения managed service по public health PID + start identity + owned CWD и
их последующее nonrunning состояние. Это не утверждение exit code daemon.

Initial capture v1.0.1-r1 сохранён как setup FAIL: port0 отвергнут ДО авторизации.
Capture r2 успешно зафиксировал три ветки, но не является unittest acceptance.
Focused v1.0.3-r1 **FAIL 2/3, 205.966с**: reject callback400 ошибочно проверялся
как2xx до CLI completion. Его не переименовывали в PASS; cleanup всех4поколений
подтверждён. Аналитик уточнил omitted callback oracle в обеих briefs v1.0.4;
финальный полный v1.0.4-r1 **PASS3/3**. Дополнительные scenarios не добавлены.

Канонический Bun check **35/35, 3.372с, все cached**. AST/global names PASS;
production и shared helpers не менялись. Проверены оба новых test-owned Python
модуля; исходники и исполненные briefs заморожены с SHA256.

Доказательства: [qualification](rust-m0r1-mcp-auth-qualification.json),
[manifest](evidence/rust-m0r1-mcp-auth/manifest.json),
[public archive](evidence/rust-m0r1-mcp-auth/public-observations.tar.gz),
[matrix reconciliation](evidence/rust-m0r1-mcp-auth/matrix-reconciliation.json).
Raw OAuth URLs/state/codes/verifiers/tokens, service-password responses и framework
streams не публикуются; private originals в ignored qualification hash-bound manifest.
Public artifacts содержат safe observations и frozen contracts/sources; объявленные
synthetic fixture literals в исходниках/argv сохранены.

Матрица сохраняет все969ID и исходные operation/input_variants. Только auth
handler получает scoped reference; name residual остаётся missing/partial у M0.29.
Точные help/missing-name parser cases переиспользованы без заявления нового run.
Whole commands accepted0. HTTP/cancel M0.38, capability M0.37, MCP auth M5.16 и
transport M5.15 открыты. Нет приёмки server OAuth-attempt cancellation, DCR/refresh,
реальных аккаунтов, моделей, transport execution или полного CLI/M0/Rust parity.

Следующая задача **M0.06 — reference mcp list**.
