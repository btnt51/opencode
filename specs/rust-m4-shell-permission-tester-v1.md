# Публичная приёмка 5-012, версия 1

Сначала представить план. В `epic-five` разрешены `rust/e2e/tests/native-shell-permission/test_shell_permission.py` и только два соответствующих литерала startup-profile guard в `rust/e2e/tests/native-permission/test_permission.py`. Одноимённый сохранённый `test_shell_permission.py` из `continuation-worktree` служит read-only заготовкой. Публичные материалы для чтения перечислены в задании.

- **SHELLPERM01**. Logical shell с permission config использует fresh DB, owned project и loopback provider. Config `{projectID,agentRules}`. Trusted control без config сохраняется. Echo-once с config отклоняется до READY.
- **SHELLPERM02**. Проверить literal commands и exact ordered resources/save из 20-call corpus. Сохранить дубликаты, quoting и redirections.
- **SHELLPERM03**. Request action shell, metadata отсутствует, source.id соответствует tool call ID, source.messageID соответствует assistant ID. До approval отсутствуют process start, output, effect и continuation. Проверить скрытие tool и runtime deny.
- **SHELLPERM04**. Проверить once, always, feedback, plain reject, stale reply `PERMISSION_NOT_FOUND`, pending interrupt. Case10 повторно спрашивает в Session1, saved пусто. Cases11/12 сохраняют одно разрешение через restart. После restart успешно дождаться awaitIdle Session11 перед новым case12.
- **SHELLPERM05**. Cases19/20 проверяют native guards без процесса и эффекта. Case16 отменяется после текущего started PID и READY. Ожидается `tool.aborted`, `output.cancelled` true, durable aborted/error row с exact content ниже. Обычный continuation отсутствует. LATE marker отсутствует через три секунды, свежий NEXT_DONE успешен. Case18 выполняет естественный Agent.close при pending request.
- **SHELLPERM06**. Сохранять inputs, observations, history, provider, windows и fixture snapshots до смысловых assertions. Только case3 добавляет `markers/redirect.txt` со строкой `REDIR\n`. Git stdout сверяется с предоставленными coordinator bytes. Source18 сравнивает declared bytes/exit/effects с наблюдениями, успешные envelopes могут различаться.

```text
{"error":{"type":"aborted","message":"Tool execution interrupted"},"content":[]}
```

Публичные controls приведены в operation docs. Permission deadline 2 s, Session settlement 15 s от соответствующего ACK, READY 70 s, natural close 10 s. Close требует actual ok/null reply, exit 0, закрытые readers/pipes и reap. Сохранять manual close receipt при последующем идемпотентном cleanup.

Осмысленная ошибка не теряется при сбое capture/persist. Всегда выполнить независимый cleanup. Тестер выполняет AST/static checks, координатор запускает приложения и Original.
