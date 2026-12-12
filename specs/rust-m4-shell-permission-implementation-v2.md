# Реализация 5-012 / M4.07.r01, версия 2

Заменяет v1. Бюджет `M4.07.c2`, попытка 11. SHELLPERM01–06 сохраняются. Native20 A8 прошёл до изменения продукта. Наблюдение Original 2.3.2 A10 уточнило один результат.

**SHELLPERM01–03**. Сохраняются logical shell с permission config, trusted shell и startup guard. Проверяются точные ресурсы и шаблоны, доступность инструмента, корреляция запроса и отсутствие запуска или эффекта до решения.

**SHELLPERM04**. Case13 в configured shell. Ответ `reject` с сообщением `Use a narrower command` даёт exact completion/history/provider content ниже. Structured output содержит `type:"error"`, `code:"PERMISSION_CORRECTED"`, `message:"Use a narrower command"`, durable row содержит `isError:true`. Команда не запускается, marker отсутствует. Recoverable continuation завершается `SHELL_DONE`, новый prompt завершается `NEXT_DONE`.

```text
{"error":{"type":"permission.rejected","message":"Use a narrower command"},"content":[]}
```

Сохраняются generic execution errors, feedback других инструментов, runtime deny, once/always/restart и остальные правила. В `rust/cli/src/agent/permission.rs` определение PERMISSION_CORRECTED сейчас сводит конкретное reply.message к статическому outcome. В `rust/cli/src/agent/logical.rs` `permission_failure` реконструирует generic command message. Нужно провести feedback через outcome конкретного pending request и использовать его только для configured shell correction. Не разделять feedback через общее изменяемое состояние между сессиями. Разрешены эти два пути и необходимые связанные Rust-вызовы из ранее утверждённых семи путей. Production writer не редактирует тесты и публичный корпус.

**SHELLPERM05**. Native cases15/16 сохраняют явный interrupted/aborted контракт, включая `tool.aborted.output` в case16. Original pending interrupt возвращает ToolFailure `Command interrupted by the user before it started.`, running interrupt сохраняет ранний `READY`, shellID и metadata `interrupted`. Источники `plugin/shell.ts` и A10 records. Сравнить interruption по связанному вызову, отсутствию обычного continuation и эффекта, успешному новому prompt. Cases19/20 и case18 natural close сохраняются.

**SHELLPERM06**. Переиспользовать достаточные Original cases1–15 A10, включая точный case13. Повторить Original case16 с fresh admission ID, коррелированным окном публичной истории и фактическим delta `NEXT_DONE`, затем выполнить cases17–18. После изменения продукта выполнить Native20 целиком. Требуются trusted shell, file-permission и search/Form regression по применимости, Rust build/fmt/test/clippy, bridge typecheck, canonical check и независимое ревью. Переиспользовать результаты только при неизменных затронутых hashes. Все проверки ведёт координатор.
