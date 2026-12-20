# Оставшаяся работа

Это маршрут по существующему backlog, не новый параллельный трекер. ID, бюджеты,
зависимости и критерии [реестра](../../../specs/rust-migration-tasks.md) и двух
атомарных детализаций сохраняются. Создание спецификации не запускает реализацию.

## Следующая ограниченная поставка

После снятия паузы продолжить attempt3 задачи `M0.32.r02.direct-auth-resolution`.
По [v1.3](../../../specs/rust-m0r2-native-auth-resolution-tester-supplement-v1.3.md)
исправить syntax/parse evidence reuse, namespace gate, watchdog/deadlines,
signal-safe cleanup и сохранение первой ошибки в tester-owned обвязке. Успешный
readiness разрешает один запуск согласованных 78 cases, а не повтор каждой из
43 реализаций. Результат принимается только после public validation, точного
source/N сопоставления и независимого ревью; неуспешные1/2 остаются неуспешными.

Далее закрывать остальные initial discovery группы r02; затем r03 login/refresh,
r04 logout, r05 catalog, r06 model selection и r07 итоговую сверку M0.32 по
зависимостям. Нельзя подменить full M0.32 только готовым Config или DIRECT.

## Все оставшиеся родители M0 — 35

| ID | Конечный результат |
| --- | --- |
| M0.30 | Полнота CLI reference; r04 зависит от платформ M0.36, затем r05 |
| M0.32 | Provider config/auth/discovery/catalog/model selection |
| M0.33 | LLM wire, stream, tools, errors, usage и continuation |
| M0.34 | Media inline/stream/queued/evaluation профили |
| M0.35 | Отдельные legacy-контракты |
| M0.36 | Полная platform/runtime capability matrix |
| M0.37 | Полнота каталога возможностей |
| M0.38 | HTTP reference всех обязательных доменов |
| M0.39 | SSE/replay/live transitions |
| M0.40 | WebSocket/RPC |
| M0.41 | Forms |
| M0.42 | PTY и persistent PTY |
| M0.43 | Реальные consumer protocols |
| M0.44 | Admission/delivery/idempotency |
| M0.45 | Execution/retry/restart |
| M0.46 | Полные Instructions-контракты |
| M0.47 | Compaction |
| M0.48 | Controls и jobs |
| M0.49 | Versioned datasets |
| M0.50 | Import/export и отказ неизвестной/повреждённой схемы |
| M0.51 | WAL-consistent backup |
| M0.52 | Проверяемый rollback-контракт |
| M0.53 | Полный V2 unchanged plugin corpus |
| M0.54 | Legacy unchanged plugin corpus |
| M0.55 | Instance/scope lifecycle |
| M0.56 | Embedding/Workerd baseline |
| M0.57 | Sandbox/files/process policy |
| M0.58 | Network policy |
| M0.59 | `/goal` |
| M0.60 | Telegram/per-destination proxy |
| M0.61 | Достаточный performance baseline |
| M0.62 | Численные performance gates до квалификации кандидата |
| M0.63 | Жизненный цикл поставки |
| M0.64 | Capability→case→К/Н evidence coverage |
| M0.65 | Итоговый акт M0 после всех обязательных предшественников |

Принимать уже подтверждённые дочерние результаты повторно не требуется. Внутри M0
выбирается незакрытый ID с готовыми зависимостями: ожидание M0.30 платформы не
открывает переход к M2. M0.37 требует provider/media/legacy/platform inventory;
M0.64/.65 требуют полноты доказательств, а не нового полного capture framework.

## Что требуется после M0

| Этап | Требуемый результат | Условие закрытия |
| --- | --- | --- |
| M1 | Уже принятую bridge readiness переиспользовать | Не выдавать её за полную совместимость |
| M2.01–11 | Сопоставить и принять автономный Rust agent с изолированным store, native stream, JS transform/tool, interrupt и reopen | M0+M1; prompt→tool→answer→restart/history, CLI+HTTP/SSE, deterministic и отдельный live smoke |
| M3.01–21 | Добить durable inbox/idempotency, queue/steer, Steps/Attempts, claims/restart, Instructions epochs, native compaction, controls/jobs/replay | Принят M2; полный R3 corpus и реальные crash boundaries; существующие scoped M3 профили сохраняются |
| M4.01–16 | Завершить read/shell/background, permission gates, filesystem/network/env/resource policy, snapshot/revert и общий coding путь | Принят M3; реальное изменение проекта плюс negative/cleanup cases. M4.02/.03/.04 повторно не переписывать |
| M5.01–22 | [Claude, OpenAI-совместимые API и OpenRouter](../epic-6/scope.md), все публичные plugin domains/legacy, storage/RPC/reentry, MCP auth/transports, skills/commands, VCS/workspaces, websearch/codemode/reference, `/goal` | Нужные M3/M4 границы; весь обязательный unchanged corpus и lifecycle квалифицированы |
| M6.01–22 | Полный wire/CLI/service/ACP/forms/PTY/LSP/watchers, web/TUI/desktop, clients/embedding/Workerd, legacy API и Telegram | M4+M5; existing consumers на одном согласованном кандидате; экспериментальный API и text-only MVP недостаточны |
| M7.01–13 | Manifest, backup, validator, import sessions/instructions/plugins/inbox/claims/jobs, export/reverse export и rehearsal | После нужных M6 результатов; TS читает новые Rust-записи без потерь |
| M8.01–13 | Platform artifacts, Bun/assets/native addons, install/update/uninstall, rollback/performance/full regression, canary, Rust default и отдельный PR удаления TS backend | M6+M7, все предыдущие обязательства; реальная установленная поставка, а не dev symlinks/настроенный CI |

M5–M8 выполняются по исходным зависимостям после обязательной очереди
M0→M2→M3→M4. Выбор library/crate layout, новые upstream изменения и улучшения
policy не должны скрыто расширять текущий атомарный результат.

## Что не включать в приёмку переноса

[Agent collaboration](../../../specs/agent-collaboration.md) и
[subagent Git workspaces](../../../specs/subagent-git-workspaces.md) сохраняются
как согласованные следующие возможности: новое поручение создаёт нового сабагента,
уточнение продолжает его; предусмотрены сообщения, событийные ожидания и мастер.
Рабочее Git-окружение выбирается по фактическому репозиторию до первой записи,
с явным первым выбором пользователя и без автоматического merge/push/удаления.
Air/multi-repo интеграция — ещё один отдельный этап. Эти спецификации не означают,
что возможности уже реализованы, и не добавляют gates в M0–M8.
