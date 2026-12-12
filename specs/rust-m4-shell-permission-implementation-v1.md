# Реализация 5-012 / M4.07.r01, версия 1

Стабильный бюджет `M4.07.c2`, попытка 5. Production commit `9a1844e885` уже входит в `epic-five` на базе `c1303c3df5`. Входные M0.41.r01–05 и M0.57.r01–06 приняты. Рабочее дерево `continuation-worktree` содержит сохранённый тест, доступный только для чтения.

- **SHELLPERM01**. Logical shell с permission config запускается. Trusted shell сохраняет принятую работу. Неподдерживаемый echo-once в сочетании с permission config отклоняется до READY.
- **SHELLPERM02**. Выполнить буквальные случаи public corpus v1.0.2. Сравнить ordered resources/save с сохранением дубликатов, кавычек, перенаправлений и подстановок.
- **SHELLPERM03**. Решение предшествует запуску процесса, выводу и эффектам. Permission request содержит action shell и корреляцию tool call с assistant message. Agent denial скрывает tool, Session runtime denial запрещает вызов объявленного tool.
- **SHELLPERM04**. Once/always/reject/feedback и stale request имеют договорённые исходы. Case10 снова спрашивает в Session1, saved пусто. Cases11/12 сохраняют единственное разрешение `shell / git --version *` через restart. До нового вызова подтвердить awaitIdle прежней Session.
- **SHELLPERM05**. Cases19/20 подтверждают native-only guards без запуска. Case16 interrupt после текущих started PID и READY. Native `tool.aborted.output` и durable row сохраняют результат, exact aborted content и отсутствие обычного continuation. Marker отсутствует после трёх секунд, свежий NEXT_DONE успешен. Case18 закрывается естественно при pending request.
- **SHELLPERM06**. Принять полный сохранённый объём из 20 native calls и 18 сопоставленных Original cases. Единственный ожидаемый сохраняющийся эффект в fixture, `markers/redirect.txt`, записывает case3. Адресно переиспользовать допустимые наблюдения Original, остальное подтвердить после source analysis.

В pinned 2.3.2 изменились parser и shell plugin. Перед повтором Original проверить ровно 18 commands/decisions относительно нынешних resources, lifecycle и rules. Существенное расхождение требует новой версии обоих briefs. Родительские c3 external authorization и M4.08 sandbox вне этого результата.

При подтверждённом дефекте производственные записи ограничены семью путями из `rust-native-shell-permission-progress.json`. Сохранённый `native-shell-permission-v100-r1/coordinator-runner.py` и изолированный Original ROOTH/server auth fixture служат операционной справкой координатору. Тестер получает только публичный корпус и интерфейсы.

Обязательны native20, reference coverage18, trusted shell regression, полный file-permission suite с startup guard, применимые search/Form regressions, Cargo build/fmt/test/clippy, bridge typecheck, canonical check и независимое ревью. Прежние проверки переиспользовать при совпадающих hashes и области применения.
