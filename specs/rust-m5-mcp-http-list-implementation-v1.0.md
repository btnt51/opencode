# Реализация M5.15.r.streamable-http.connect-list v1.0

Повторить существующее поведение в rust/target/seq-refactor-worktree без правок. При дефекте вернуть конкретный публичный случай координатору до коррекции. Потенциальные пути изменений — rust/cli/src/ и rust/bridge-host/.

Приняты M5.15.r000 и M4. В specs/evidence/rust-m5/6-016/manifest.json.gz используем /groups/8. У группы scoped-observation нет открытого пробела и собственного числового срока. Фиксированный профиль сервера echo использует type remote, loopback /mcp, oauth и codemode выключены, protocol legacy.

Основания — M3 /connected, /schema, /direct_tool и M4 /original_reference/observed/allow/{catalog,mcp_methods}. Наблюдение M3 получено через Streamable HTTP. M4 подтверждает обмен и DELETE на 2.3.2. Новый Original не нужен. Получение схемы и её доступность модели проверяются по HC01–HC05. Отдельные CLI list и GET /api/mcp не квалифицируются. Вызов echo внутри сохранённых проверок показывает использование каталога. Группа call требует отдельной приёмки.

## Публичный контракт M5.15.r.streamable-http.connect-list v1.0

Псевдоним 6-016.streamable-http.connect-list.

**HC01.** Повторить существующие публичные испытания без изменений. Все серверы, модель и каталоги синтетические и одноразовые. Сеть только loopback. Нужен фактический запуск текущего Rust-продукта. Подготовка профиля или отдельный запуск SDK не засчитываются.

**HC02.** В разрешённом профиле сервер /mcp получает initialize, notifications/initialized, tools/list. В запросе к синтетической модели присутствует инструмент echo_echo с properties.message.type равным string и required равным ["message"]. Сохранить выполнение echo и сверку результата.

**HC03.** При запрете политикой отсутствуют TCP-подключения и MCP-запросы к серверу. При штатном закрытии разрешённого профиля сервер получает DELETE с ID созданной MCP-сессии. Последующее обращение к удалённой сессии даёт 404 в соответствующей проверке. Сохранить имеющиеся проверки завершения процессов и очистки. Отдельных новых сроков не вводить.

**HC04.** Координатор предоставляет абсолютные пути OPENCODE_TEST_BIN, OPENCODE_TEST_BUN, OPENCODE_TEST_BRIDGE_HOST, OPENCODE_TEST_NODE24, OPENCODE_TEST_MCP_NODE_MODULES для M3 и ROOT_MCP_RUST_BIN, ROOT_MCP_BUN, ROOT_MCP_HOST, ROOT_MCP_PROJECT_DIR, ROOT_MCP_ARTIFACT_DIR для M4. Обе группы указывают на один кандидат. Использовать отдельные одноразовые каталоги проекта и артефактов. В первом тест вправе создать opencode.json. Пропущенный тест не засчитывается.

**HC05.** Из продуктового rust/e2e выполнить

```sh
PYTHONPATH=tests/m3-mcp-guidance python3 -m unittest -v test_mcp_guidance.McpGuidanceTests.test_positive_guidance_schema_call_result_and_history
PYTHONPATH=tests/native-mcp-policy python3 -m unittest -v test_mcp_policy.NativeMCPPolicyTests.test_mcp_policy_allow_deny_and_invalid_config
```

Новых файлов сейчас не требуется. Не расширять проверки на авторизацию, другие транспорты, отмену или аварийное отключение. При публичном сбое вернуть координатору безопасные входы и наблюдаемый результат. Реализацию не исследовать.
