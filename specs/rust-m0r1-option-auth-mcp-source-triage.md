# M0.29.r01 — сопоставление вопросов с источниками

Попытка **11/14**. Документационный результат принят; [ревью CLEAR](evidence/rust-m0r1-option-auth-mcp/source-triage/review-attempt11.json). M0 остаётся28/65, параметры c не приняты. Политика: [источники прежде запусков](rust-original-evidence-policy.md).

[Структурированная карта](rust-m0r1-option-auth-mcp-source-map.json) содержит80 case IDs: 21параметр/65вариантов. Историческая маска72execute/8accepted_reuse сохранена. Новых запусков Original0.

**Первичная классификация:** 20 вопросов имеют контракт по исходникам без предложенного нового запуска; 8 сохраняют принятое точное переиспользование; 52 содержат открытые runtime-вопросы, объединённые в8групп. Это не52новых запуска: сначала нужно сопоставить существующие наблюдения и оставшиеся ветви кода. Никакие параметры не повышены в статусе.

Исходные файлы сверены побайтно с Git baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`; parser — установленный `effect@4.0.0-rc.112`, его файлы связаны SHA-256. Ожидания существующих тестов прочитаны, тесты не запускались. Для MCP add проверен hash принятого архива и прочитан member с12вызовами/снимками; это связанные эффекты общего writer, не новые точные v3 captures.

## Контракты и границы

- Объявления CLI задают optional/default/cardinality; parser принимает boolean=false/negation, ограничивает ответы100 и разбирает key=value. Источники и точные участки перечислены в JSON.
- MCP add хранит tokens после `--`, выбирает local/remote и project/global; отдельное исполнение сохранённой команды в обработчике отсутствует. Фактические записи подтверждает старый MCPADD corpus в его исходном окружении.
- Auth source задаёт выбор connection/method/account и правила answer. Реальный выбранный dataset, picker/EOF и побочные эффекты нельзя объявить доказанными для всех новых условий только по этим ветвям.
- Старые5замечаний checker остаются открытыми. Этот документ не использует его PASS как доказательство поведения и не меняет frozen v3.

## Вопросы, требующие следующего решения

| ID | Неизвестное | Минимальный следующий шаг |
| --- | --- | --- |
| Q-route | Locate accepted auth lifecycle evidence for actual managed/private/explicit server selection and selected/unselected account changes; run only the missing command/profile effect. | Check already accepted auth v1.5/residual records for each uncovered command/profile effect. Only absent effect needs one selected-server mutation and independent unselected readback. |
| Q-prefix | Trace root-to-subcommand option inheritance for flags before auth; a focused parser/CLI observation only if source/test evidence remains ambiguous. | Trace command adapter/inheritance and existing parser test for pre-command --server. If still ambiguous, one non-mutating public parser observation before any full auth scenario. |
| Q-connect-error | Locate accepted explicit empty/refused/unauthorized endpoint observations; source selects/error-handles endpoint but does not prove network outcome. | Reuse matching public connection refusal/401/empty-URL evidence; only missing outcome needs one controlled connection/error with no account mutation and cleanup. |
| Q-prompt | Determine exact noninteractive target/method/account picker outcome using existing prompt/error observations; do not infer exit/cleanup solely from prompt call. | Read noninteractive prompt implementation and accepted omitted/empty target/method/credential cases; only unproved EOF/picker outcome needs one stdin-EOF case. |
| Q-form | Join form source contracts to accepted form markers/account readbacks; retain specific missing 100-answer or rejection-side-effect question if existing outcomes insufficient. | Reuse exact accepted form outcomes, trace100-answer parser/Map handling; check whether selected-account/form marker effect is already covered before considering one boundary call. |
| Q-mcp-empty | Empty MCP name/command strings are accepted by primitive String; confirm missing config/name edge effect from existing archive or one focused observation. | Inspect existing snapshots/config-name boundary; if no applicable empty-string observation exists, one empty-name or empty-command write with before/after preservation. |
| Q-mcp-config | Check preservation/destination against accepted MCP add config snapshots for shared write path; literal argv differ, so do not claim exact new capture. | Join named old invocation and before/after snapshots to the common writer path. New literal values are K; only a materially different destination/preservation effect warrants another call. |
| Q-mcp-name | Empty auth/logout MCP name follows name lookup; locate existing unknown-name/error/cleanup evidence, else one targeted case. | Reuse unknown MCP name error/cleanup evidence; otherwise one empty-name call with independent account preservation. |

## Все case IDs

К: контракт по source; Н: точное историческое reuse либо ещё открытый runtime-вопрос. Полные sourceRefs/hashes/pointers и ограничения — в JSON.

| Case ID | Историческая маска | Текущее доказательство | Остаток |
| --- | --- | --- | --- |
| auth-login-connection-omitted | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-route |
| auth-login-connection-standalone | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-route |
| auth-login-connection-explicit-false | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-route |
| auth-login-connection-negated | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-route |
| auth-login-connection-empty-server | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-connect-error |
| auth-login-connection-missing-server | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Новый runtime не предложен; границы см. JSON |
| auth-login-connection-conflict | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Новый runtime не предложен; границы см. JSON |
| auth-login-connection-pre-command | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-prefix |
| auth-login-connection-refused | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-connect-error |
| auth-login-connection-unauthorized | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-connect-error |
| auth-logout-connection-omitted | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-route |
| auth-logout-connection-standalone | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-route |
| auth-logout-connection-explicit-false | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-route |
| auth-logout-connection-negated | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-route |
| auth-logout-connection-empty-server | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-connect-error |
| auth-logout-connection-missing-server | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Новый runtime не предложен; границы см. JSON |
| auth-logout-connection-conflict | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Новый runtime не предложен; границы см. JSON |
| auth-logout-connection-pre-command | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-prefix |
| auth-logout-connection-refused | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-connect-error |
| auth-logout-connection-unauthorized | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-connect-error |
| auth-switch-connection-omitted | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-route |
| auth-switch-connection-standalone | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-route |
| auth-switch-connection-explicit-false | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-route |
| auth-switch-connection-negated | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-route |
| auth-switch-connection-empty-server | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-connect-error |
| auth-switch-connection-missing-server | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Новый runtime не предложен; границы см. JSON |
| auth-switch-connection-conflict | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Новый runtime не предложен; границы см. JSON |
| auth-switch-connection-pre-command | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-prefix |
| auth-switch-connection-refused | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-connect-error |
| auth-switch-connection-unauthorized | execute | К: decl, parser, param, primitive, connection, auth_shared, auth_login, auth_logout, auth_switch, test_connection | Q-connect-error |
| auth-login-target-omitted | execute | К: decl, parser, param, primitive, auth_account, auth_shared, auth_login, auth_logout, auth_switch, test_auth | Q-prompt |
| auth-login-target-empty | execute | К: decl, parser, param, primitive, auth_account, auth_shared, auth_login, auth_logout, auth_switch, test_auth | Q-prompt |
| auth-login-method-omitted | execute | К: decl, parser, param, primitive, auth_account, auth_shared, auth_login, auth_logout, auth_switch, test_auth | Q-prompt |
| auth-login-method-empty | execute | К: decl, parser, param, primitive, auth_account, auth_shared, auth_login, auth_logout, auth_switch, test_auth | Q-prompt |
| auth-login-method-missing | execute | К: decl, parser, param, primitive, auth_account, auth_shared, auth_login, auth_logout, auth_switch, test_auth | Новый runtime не предложен; границы см. JSON |
| auth-login-answer-omitted | accepted_reuse | Н: exact F06 | Новый runtime не предложен; границы см. JSON |
| auth-login-answer-single | accepted_reuse | Н: exact F01 | Новый runtime не предложен; границы см. JSON |
| auth-login-answer-empty | execute | К: decl, parser, param, primitive, auth_form, auth_login, test_form | Новый runtime не предложен; границы см. JSON |
| auth-login-answer-missing | execute | К: decl, parser, param, primitive, auth_form, auth_login, test_form | Новый runtime не предложен; границы см. JSON |
| auth-login-answer-repeated | accepted_reuse | Н: exact F08 | Новый runtime не предложен; границы см. JSON |
| auth-login-answer-100 | execute | К: decl, parser, param, primitive, auth_form, auth_login, test_form | Q-form |
| auth-login-answer-101 | execute | К: decl, parser, param, primitive, auth_form, auth_login, test_form | Новый runtime не предложен; границы см. JSON |
| auth-login-answer-malformed | accepted_reuse | Н: exact F09 | Новый runtime не предложен; границы см. JSON |
| auth-logout-target-omitted | execute | К: decl, parser, param, primitive, auth_account, auth_shared, auth_login, auth_logout, auth_switch, test_auth | Q-prompt |
| auth-logout-target-empty | execute | К: decl, parser, param, primitive, auth_account, auth_shared, auth_login, auth_logout, auth_switch, test_auth | Q-prompt |
| auth-logout-credential-omitted | execute | К: decl, parser, param, primitive, auth_account, auth_shared, auth_login, auth_logout, auth_switch, test_auth | Q-prompt |
| auth-logout-credential-empty | execute | К: decl, parser, param, primitive, auth_account, auth_shared, auth_login, auth_logout, auth_switch, test_auth | Q-prompt |
| auth-switch-target-omitted | execute | К: decl, parser, param, primitive, auth_account, auth_shared, auth_login, auth_logout, auth_switch, test_auth | Q-prompt |
| auth-switch-target-empty | execute | К: decl, parser, param, primitive, auth_account, auth_shared, auth_login, auth_logout, auth_switch, test_auth | Q-prompt |
| auth-switch-credential-omitted | execute | К: decl, parser, param, primitive, auth_account, auth_shared, auth_login, auth_logout, auth_switch, test_auth | Q-prompt |
| auth-switch-credential-empty | execute | К: decl, parser, param, primitive, auth_account, auth_shared, auth_login, auth_logout, auth_switch, test_auth | Q-prompt |
| mcp-add-name-omitted | execute | К: decl, parser, param, primitive, mcp_add | Новый runtime не предложен; границы см. JSON |
| mcp-add-name-empty | execute | К: decl, parser, param, primitive, mcp_add | Q-mcp-empty |
| mcp-add-command-zero-remote | execute | К: decl, parser, param, primitive, mcp_add | Q-mcp-config |
| mcp-add-command-zero | execute | К: decl, parser, param, primitive, mcp_add | Q-mcp-config |
| mcp-add-command-one | execute | К: decl, parser, param, primitive, mcp_add | Q-mcp-config |
| mcp-add-command-many | execute | К: decl, parser, param, primitive, mcp_add | Q-mcp-config |
| mcp-add-command-empty | execute | К: decl, parser, param, primitive, mcp_add | Q-mcp-empty |
| mcp-add-url-empty | execute | К: decl, parser, param, primitive, mcp_add | Новый runtime не предложен; границы см. JSON |
| mcp-add-url-missing | execute | К: decl, parser, param, primitive, mcp_add | Новый runtime не предложен; границы см. JSON |
| mcp-add-url-invalid | execute | К: decl, parser, param, primitive, mcp_add | Новый runtime не предложен; границы см. JSON |
| mcp-add-header-single | execute | К: decl, parser, param, primitive, mcp_add | Q-mcp-config |
| mcp-add-header-repeated | execute | К: decl, parser, param, primitive, mcp_add | Q-mcp-config |
| mcp-add-header-malformed | execute | К: decl, parser, param, primitive, mcp_add | Новый runtime не предложен; границы см. JSON |
| mcp-add-header-empty | execute | К: decl, parser, param, primitive, mcp_add | Новый runtime не предложен; границы см. JSON |
| mcp-add-header-missing | execute | К: decl, parser, param, primitive, mcp_add | Новый runtime не предложен; границы см. JSON |
| mcp-add-env-single | execute | К: decl, parser, param, primitive, mcp_add | Q-mcp-config |
| mcp-add-env-repeated | execute | К: decl, parser, param, primitive, mcp_add | Q-mcp-config |
| mcp-add-env-malformed | execute | К: decl, parser, param, primitive, mcp_add | Новый runtime не предложен; границы см. JSON |
| mcp-add-env-empty | execute | К: decl, parser, param, primitive, mcp_add | Новый runtime не предложен; границы см. JSON |
| mcp-add-env-missing | execute | К: decl, parser, param, primitive, mcp_add | Новый runtime не предложен; границы см. JSON |
| mcp-add-global-true | execute | К: decl, parser, param, primitive, mcp_add | Q-mcp-config |
| mcp-add-global-false | execute | К: decl, parser, param, primitive, mcp_add | Q-mcp-config |
| mcp-add-global-negated | execute | К: decl, parser, param, primitive, mcp_add | Q-mcp-config |
| mcp-auth-name-omitted | accepted_reuse | Н: exact mcp-auth-missing-name | Новый runtime не предложен; границы см. JSON |
| mcp-auth-name-empty | execute | К: decl, parser, param, primitive, mcp_resolve, mcp_auth | Q-mcp-name |
| mcp-auth-name-valid | accepted_reuse | Н: exact qualified-mcp-auth-8 | Новый runtime не предложен; границы см. JSON |
| mcp-logout-name-omitted | accepted_reuse | Н: exact mcp-logout-missing-name | Новый runtime не предложен; границы см. JSON |
| mcp-logout-name-empty | execute | К: decl, parser, param, primitive, mcp_resolve, mcp_logout | Q-mcp-name |
| mcp-logout-name-valid | accepted_reuse | Н: exact qualified-mcp-logout-14 | Новый runtime не предложен; границы см. JSON |

## Проверки и следующий шаг

Выполнены: [механическая сверка80ID/8reuse/18source identities](evidence/rust-m0r1-option-auth-mcp/source-triage/mechanical-check-attempt11.json) PASS и affected review TRIAGE01–05 CLEAR. JSON сохранён как неизменный вход ревью; итог приёмки находится в отдельном акте. Это не runtime-тест и не закрытие M0.29.c. Следующая работа — проверить существующие auth observations и prompt/inheritance источники по группам Q; capturetool назначать только после установления конкретного пробела.
