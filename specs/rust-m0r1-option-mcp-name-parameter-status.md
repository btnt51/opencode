# M0.29 — параметры name у MCP auth/logout

Принято на попытке **2/14**; [ревью CLEAR](evidence/rust-m0r1-option-auth-mcp/mcp-name-parameter-acceptance/review2.json). [JSON:2параметра/6исходныхвариантов](rust-m0r1-option-mcp-name-parameter-qualification.json).

Omitted name подтверждён двумя принятыми parser-наблюдениями и вызывает MissingArgument: stdout help, stderr diagnostic, exit1 до MCP-handler. Valid owned подтверждён двумя принятыми exact-purpose reuse: OAuth credential сохраняется после restart; logout удаляет genuine credential, отсутствие сохраняется после restart. URL в auth-выводе остаётся opaque/hash-bound.

Empty token принимается как строка. Обе fresh fixture-конфигурации содержат только owned/unrelated, не пустое имя. ConfigMcpPlugin переносит имена ключей, Core/HTTP list возвращает эти имена; resolver ищет точное совпадение. Поэтому в указанном каталоге получается `MCP server not found: ` и exit1 до OAuth connect/credential.remove. Service.ensure и mcp.list уже могли выполниться. Отсутствие пустого имени установлено по заданным конфигурациям и исходникам; исторический owned readback является связанным свидетельством, не полным новым v3catalogue capture. Empty name не объявляется универсально запрещённым.

Все варианты учитывают selected value, stdout/stderr/exit и effects. Новые строки вывода/вызовы не выдаются за записанные. Frozenv3/8exactreuse/старые акты сохраняются. После CLEAR применена проекция только2parameter residuals:875→877 accepted,94→92 missing,remaining91→89. M0.29partial,M0:28/65;wholecommands/profiles0. Два Q-mcp-name разрешаются, runtime-вопросов осталось23.

[Сверка проекции](evidence/rust-m0r1-option-auth-mcp/mcp-name-parameter-acceptance/projection-check.json) PASS:967остальных case не менялись. Первая попытка выявила неверное предположение читающего скрипта о формате restart-summary; второй цикл проверил фактический объект count0 и прошёл.
