# M0.29.r02.Q-prefix — --server перед auth

Принято на попытке **2/14**; [ревью CLEAR](evidence/rust-m0r1-option-auth-mcp/prefix-resolution/review2.json). [JSON](rust-m0r1-option-auth-mcp-prefix-resolution.json) привязан к frozen source-map и baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Проверен фактический export Effect4.0.0-rc.112 в dist/unstable/cli/index.js и соответствующий исполняемый JS парсера.

Три случая: `auth-login-connection-pre-command`, `auth-logout-connection-pre-command`, `auth-switch-connection-pre-command`.

В форме `opencode --server URL auth <command> …` server относится к локальным параметрам корневой команды. Spec.make создаёт Command.make с локальными params; shared/context server не добавляется. Наличие отдельных одноимённых параметров у auth-команд не меняет эту границу.

При выборе auth парсер находит уже заданный локальный флаг родителя и добавляет `UnrecognizedOption("--server")`. Command.runWith обрабатывает ошибки разбора до auth-handler. В этих трёх случаях нет action flags help/version. Поэтому вопрос Q-prefix закрывается исходным контрактом отказа; он не является успешным выбором U либо V.

Вывод ограничен тем, что auth-handler не исполняется. Отсутствие любых startup/network/process эффектов всего процесса не утверждается. Новые exit code, output bytes и runtime captures отсутствуют.8exactreuse, frozen inputs и статусы параметров не меняются; M0 остаётся28/65.

После приёмки overlay остаётся38случаев с runtime-вопросами в5группах. Механические проверки:3точныхID/формыargv, source/package hashes и pinned source identity; независимое ревью PREFIX01–03.

[Механическая сверка](evidence/rust-m0r1-option-auth-mcp/prefix-resolution/mechanical-check2.json) PASS. Первая попытка отклонена за неверное имя функции в ссылке; имя исправлено, содержательный вывод не изменился.
