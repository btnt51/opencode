# Реализация M5.15.r.streamable-http.call v1.0

В rust/target/seq-refactor-worktree сначала проверить существующий продукт по MC01–MC05 без изменений. При дефекте сообщить конкретный публичный случай координатору до коррекции. Потенциальные пути изменений — rust/cli/src/ и rust/bridge-host/.

Основание — /groups/6 перечня specs/evidence/rust-m5/6-016/manifest.json.gz. Зависимости M5.15.r000, M4 и streamable-http.connect-list приняты. У группы scoped-observation нет открытого пробела или отдельного числового срока.

Для 2.3.2 M4 /original_reference/observed/allow/tool_result подтверждает "Echo: MCP_ALLOWED". M3 4-013 закрепляет поведение Rust при isError, ошибке протокола и превышении срока. Исходные client, registry и тесты транспорта задают контракт ошибок. Для этих случаев новый Original и новый API не нужны. Важно сохранить передачу исходных аргументов и привязку ответа к одному вызову без повторов. Не приписывать сроку ожидания вызова отмену удалённого обработчика. Другие виды контента, авторизация, обновление, аварийное отключение и другие транспорты исключены.

## Публичный контракт M5.15.r.streamable-http.call v1.0

Псевдоним 6-016.streamable-http.call.

**MC01.** Использовать существующие неизменённые публичные проверки на текущем Rust-кандидате. Все проекты, БД, MCP-серверы и модель использовать только с собственными временными синтетическими данными. Сеть ограничить loopback. Подготовка и пропущенные тесты не засчитываются.

**MC02.** В M3 вызов echo_echo даёт ровно один tools/call в созданной сессии MCP и одно выполнение echo с {"message":"MCP-INITIAL-013"}. В истории ровно одно сообщение инструмента для tool_call_id "echo-call-013" с content "Echo: MCP-INITIAL-013". Тот же результат получает следующий запрос модели. Успешный результат не имеет isError равного true, выполнение завершается успешно.

В M4 проверить точные данные {"name":"echo","arguments":{"message":"MCP_ALLOWED"}}. Результат "Echo: MCP_ALLOWED" и идентификатор вызова должны сохраниться в истории и продолжении модели.

**MC03.** Для трёх ошибок M3 сохранить проверки количества выполнений обработчика echo.

| Вариант | Выполнений |
|---|---:|
| MCP isError равен true | 1 |
| Ошибка JSON-RPC | 0 |
| Задержка сверх срока execution | 1 |

Каждый случай даёт одно соответствующее сообщение инструмента и одно tool.completed. Значение isError равно true, content непустой, без успешного echo. Содержимое результата в истории совпадает с переданным следующему запросу модели. Точную строку ошибки и новые сроки не добавлять. Сохранить проверку удаления сессии MCP.

**MC04.** Координатор предоставляет абсолютные пути OPENCODE_TEST_BIN, OPENCODE_TEST_BUN, OPENCODE_TEST_BRIDGE_HOST, OPENCODE_TEST_NODE24, OPENCODE_TEST_MCP_NODE_MODULES и ROOT_MCP_RUST_BIN, ROOT_MCP_BUN, ROOT_MCP_HOST, ROOT_MCP_PROJECT_DIR, ROOT_MCP_ARTIFACT_DIR. Обе группы относятся к одному кандидату. Последние два каталога одноразовые. Пользовательские проекты использовать нельзя.

**MC05.** Из продуктового rust/e2e выполнить

```sh
PYTHONPATH=tests/m3-mcp-guidance python3 -m unittest -v test_mcp_guidance.McpGuidanceTests.test_positive_guidance_schema_call_result_and_history test_mcp_guidance.McpGuidanceTests.test_tool_iserror_protocol_error_and_timeout_are_correlated_failures
PYTHONPATH=tests/native-mcp-policy python3 -m unittest -v test_mcp_policy.NativeMCPPolicyTests.test_mcp_policy_allow_deny_and_invalid_config
```

Новых файлов не требуется. Сохранить отрицательные проверки политики. Отмена, авторизация и другие транспорты в этот результат не входят. При сбое передать координатору безопасный публичный вход и наблюдаемый ответ. Реализацию не исследовать.
