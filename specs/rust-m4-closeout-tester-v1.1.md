# E5-CLOSE v1.1

Выполнять только разрешённую координатором историю. Граница проверки — Linux ARM64, публичный CLI агента, синтетические данные и локальный провайдер. Отдельная попытка и приёмка каждого результата.

- E5-026 (M4.11.r03). В профиле shell с --max-steps 4 --timeout-ms 5000 задать агенту только тестовый OPENROUTER_API_KEY=synthetic-epic5-owned-credential-026 и --allow-provider-env OPENROUTER_API_KEY. Проверить Bearer на локальном провайдере. Файл .credential-fixture режима 0600 содержит такое же значение. Точный shell input с timeout 5000

```sh
printf 'STDOUT_MARK=%s\n' "$(/usr/bin/cat .credential-fixture)"; printf 'STDERR_MARK=%s\n' "$(/usr/bin/cat .credential-fixture)" >&2; /usr/bin/sleep 2; exit 7
```

Две точные строки с LF в соответствующих потоках, exit 7, signal null, без таймаута, отмены и усечения. Сохранить явно напечатанные данные в событиях, результате, истории и следующем запросе модели с корреляцией вызова. Служебный stderr агента без ключа. Отдельный запуск с тем же синтетическим окружением и --tool-policy invalid должен завершиться ненулевым кодом с непустой диагностикой error: INVALID_ARGUMENTS без ключа. Это проверка конкретной диагностики. Проверить следующий prompt, неизменность файла, очистку. Сохраняется запрет передачи закрытого окружения из 5-025.
- E5-047 (M4.15.r01). Явный --tool-policy coding --max-steps 8 --timeout-ms 5000 даёт read, write, edit, shell. Старые профили и defaults сохраняются. Один процесс и Session. Прочесть value.txt с old\n, вызвать edit с oldString=old и newString=new. Проверить результаты для модели и байты new\n.
- E5-048 (M4.15.r02). В этой Session агент выполняет shell с командой `test "$(cat value.txt)" = new && printf 'CHECK_OK\n'`, абсолютным workdir проекта и timeout 5000. Проверить реальный запуск, stdout CHECK_OK с LF, пустой stderr, exit 0 и результат для модели.
- E5-049 (M4.15.r03). В отдельном сценарии coding запретить edit для value.txt. Отказ без ложного успеха, исходные байты, следующий prompt работает. Указанная политика применяется либо запуск явно отклоняется без тихого снятия защиты.
- E5-050 (M4.15.r04). После завершения нет живых принадлежащих задаче процессов, наблюдателей, соединений и провайдера. Проверить очистку при сбоях.
- E5-051 (M4.16.r01). Сопоставить обязательные положительные и отрицательные ID M0-R6 с проверенными актами и указать пробелы.
- E5-052 (M4.16.r02). Итоговая проверка, независимое ревью и акт с границами произвольного JS и принадлежащих процессов.

## Публичные операции

Сначала представить план. Только Python-тесты в rust/e2e/tests/ продукта. Использовать тестовый транспорт JSONL из тестов native-shell и native-permission. Не читать production, не использовать introspection. Только собственные временные каталоги и loopback. Не публиковать ключи в отчётах. Координатор запускает runtime из rust через python3 -m unittest discover -s e2e/tests/epic5-closeout, передаёт ROOT_SHELL_RUST_BIN, ROOT_SHELL_BUN, ROOT_SHELL_HOST, ROOT_SHELL_PROJECT_DIR, ROOT_SHELL_ARTIFACT_DIR. Тестировщик выполняет статическую проверку.

CLI `<binary> agent --db <owned.sqlite> --directory <fixture> --base-url <loopback>/v1 --model fixture --bun <bun> --host <host> --step-accounting logical --restart-recovery managed --tool-policy <профиль> --max-steps <N> --timeout-ms 5000`. Абсолютные пути. Для отказа --permission-config <owned.json> с {"projectID":"owned-fixture","agentRules":[{"action":"edit","resource":"value.txt","effect":"deny"}]}.

JSONL session.create, session.prompt с sessionID,itemID,text,resume:false, session.resume и session.history. Корреляция по id и call ID. События tool.started, tool.output, tool.completed. Сохранить публичные наблюдения до проверок, подтвердить штатное закрытие и очистку.
