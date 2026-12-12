# Публичная приёмка 5-012, версия 2

Заменяет v1. SHELLPERM01–06 сохраняются. Сначала план и ожидание GO. Разрешено редактировать `rust/e2e/tests/native-shell-permission/test_shell_permission.py` в предоставленном checkout. Существующую startup-поправку в `rust/e2e/tests/native-permission/test_permission.py` сохранить. Читать обновлённый public corpus, публичные operation companions и documented Agent API.

**SHELLPERM01–03**. Сохраняются все 20 вызовов, configured/trusted/unsupported profiles, literal commands, ordered resources/save с дубликатами и точная корреляция запроса. До approval отсутствуют process start, output, effect и continuation. Agent denial скрывает shell, Session denial запрещает вызов объявленного shell.

**SHELLPERM04**. В case13 ответить reject с сообщением `Use a narrower command`. Наблюдаемый completion, история и следующее сообщение инструмента для модели содержат одинаковую строку.

```text
{"error":{"type":"permission.rejected","message":"Use a narrower command"},"content":[]}
```

Native `output` равен `{"type":"error","code":"PERMISSION_CORRECTED","message":"Use a narrower command"}`, durable row сохраняет `isError:true`. Нет дочернего процесса или marker. Recoverable continuation завершается `SHELL_DONE`, новый prompt завершается `NEXT_DONE`. Прочие ожидания errors, once/always/restart сохраняются.

**SHELLPERM05**. Case16 interrupt выполняется только после текущих started PID и READY. Native `tool.aborted.output` и durable row сохраняют cancelled result, exact native aborted content из corpus и отсутствие обычного continuation. LATE marker отсутствует через три секунды, fresh `NEXT_DONE` успешен. Pending case15, native guards19/20 и естественный close case18 сохраняют прежние критерии. Координатор проверяет собственные Original interruption messages и свежий ответ по новому admission ID и истории.

**SHELLPERM06**. После изменения продукта требуется полный20-call corpus. Сохранять inputs/events/history/provider/windows, snapshots и закрытие ресурсов. Capture/persist failure сохраняет исходную ошибку, cleanup независим. Manual-close receipt подтверждает close API, exit 0/reap и закрытие provider/pipes/readers. Permission deadline 2 s, settlement 15 s от ACK, READY 70 s, natural close 10 s. Same Session1/10 и restart11/12 обязательны. Тестер выполняет AST/EOF. Координатор запускает продукты и регрессии.
