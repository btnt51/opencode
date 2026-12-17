# Публичный контракт M5.16.r03 v1.0 для 6-049

Проверить сохранение учётной записи и выход из MCP через публичные HTTP на Linux ARM64. Писать только в rust/e2e/tests/mcp-logout/. Разрешено повторно использовать неизменённые публичные драйверы tests/mcp-auth и tests/mcp-refresh.

**ML01. Запуск**

Абсолютный OPENCODE_TEST_MCP_LOGOUT_CASES указывает на публичный JSON с SHA-256 `5ada21f667a064cc4a002c7f542e7a26cda19e99003cf128c4de26f75efdb0ba`. Также предоставлены прежний OPENCODE_TEST_MCP_REFRESH_CASES, OPENCODE_RUST_BIN, OPENCODE_BUN и OPENCODE_BRIDGE_HOST.

Использовать разрешённый профиль MR01 6-048 с внешними OPENCODE_CONFIG и --mcp-policy, собственными ROOT, DB и существующим пустым INSTRUCTIONS. Разрешены только контролируемые адреса loopback.

```text
BIN serve --port 0 --db DB --directory ROOT --base-url LOOPBACK_V1_URL --model fixture-model --bun BUN --host HOST --tui-compat on --model-route openai-chat --tool-policy read --max-steps 2 --step-accounting logical --instructions v2 --instruction-config INSTRUCTIONS --mcp-policy POLICY
```

Ready до 70 с, отдельный HTTP до 10 с, клиентский опрос состояния до 35 с на операцию. Все /api/* с Basic opencode:TOKEN, без Origin, с location[directory]=ROOT. Не создавать Session и не обращаться к модели.

**ML02. Первые два старта основной базы**

В A выполнить реальный локальный OAuth вход по MA03, получить собственные A/R1 и выполнить A.operations эталона. Сверить весь упорядоченный обмен, состояния, неизменный credential ID и A.close. Полностью закрыть продукт. Запустить B с той же DB, ROOT и CONFIG и новыми HOME, XDG и TMPDIR. Сверить B.requests. Первый initialize уже с B, без анонимной попытки. GET /api/integration и GET /api/integration/{integrationID} показывают прежние connection ID, label и method. Нового authorize, callback или refresh нет. Необязательную пробу GET /mcp с ответом 405 учитывать отдельно как в MR04.

**ML03. Удаление**

Выполнить два последовательных DELETE /api/credential/{credentialID}. Оба дают 204 с пустым телом. После первого дождаться точного терминального состояния из B.operations[0]. До него допустим pending. Проверить DELETE /mcp без Authorization с действительным session ID, затем один анонимный initialize с ответом 401. Connections пусты при двух повторных чтениях. Второе удаление не создаёт запросов.

**ML04. Третий старт и отдельная база**

После полного закрытия B запустить C на прежней DB. Сверить C.requests, пустые connections и needs_auth с ошибкой Unauthorized. Между A и B запустить продукт на новой другой DB при прежнем внешнем окружении. Через HTTP подтвердить пустые connections, а на собственном сервере отсутствие A, B, R1 и R2. Проверить после возврата к исходной DB прежний ID и B. Трафик этого контроля учитывать отдельно, не исключая неожиданных запросов.

**ML05. Наблюдения и закрытие**

Секреты сравнивать в памяти, публиковать только метки и булевы результаты. Читать публичный SSE /api/event от начала до EOF и проверять отсутствие секретов вместе с HTTP и диагностикой. Не читать БД или API списка секретов. Проверить неизменность входов. Каждый процесс до внешней уборки должен штатно закрыться через прежний M2 close за 10 с, дать exit 0 и EOF и удалить зафиксированный реальный профиль моста.

Из продуктового rust/e2e выполнить

```bash
PYTHONPATH=tests/mcp-auth:tests/mcp-refresh python3 -m unittest discover -s tests/mcp-logout -p 'test_*.py' -v
```
