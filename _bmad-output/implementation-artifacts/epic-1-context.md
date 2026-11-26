# Epic 1 Context: Проверяемый эталон безопасного переноса

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Зафиксировать конечный, проверяемый эталон поведения OpenCode и доказательства для безопасного переноса backend на Rust. Команда должна принимать каждый ограниченный результат по установленному контракту и свидетельствам, повторно использовать уже принятые наблюдения и явно сохранять неизвестные или неподдерживаемые области как блокеры. Эпик соответствует M0; он не означает автоматического принятия последующих фаз или разрешения на реализацию.

## Stories

- Story 1.1: Первое native-разрешение авторизации
- Story 1.2: Первое получение Vertex ADC credentials
- Story 1.3: Первое получение Bedrock/Mantle credentials
- Story 1.4: Первичное обнаружение локальных моделей
- Story 1.5: Initial provider/SDK loading boundary
- Story 1.6: Login/token/refresh по одному provider lifecycle.
- Story 1.7: Logout/removal и последующее состояние.
- Story 1.8: Metadata/catalog для одного provider/model family из inventory.
- Story 1.9: Model selection, unknown model и ошибки, один provider route.
- Story 1.10: Reconcile leaf IDs с полным provider inventory.
- Story 1.11: Инвентаризация протоколов: frozen ID каждому baseline protocol и capability matrix.
- Story 1.12: Enumerate exact inline/stream/queued media routes.
- Story 1.13: Pin historical legacy dev source/version/entrypoints.
- Story 1.14: Freeze supported OS/architecture/runtime tuple list from release support.
- Story 1.15: One HTTP operation × successful request/result and defaults.
- Story 1.16: One anonymized fixture per supported source schema, list exact versions first.
- Story 1.17: Freeze all current V2 public plugin domain/method IDs.
- Story 1.18: Per Workerd entrypoint/runtime invocation.
- Story 1.19: Один protocol × text request/response.
- Story 1.20: Один protocol × tool call/result.
- Story 1.21: Один protocol × usage/cache/reasoning mapping.
- Story 1.22: Один protocol × provider errors/continuation.
- Story 1.23: Один protocol × stream EOF/cancel.
- Story 1.24: Per route: inline body/result/error witness.
- Story 1.25: Per streaming route: framing/decoder/end/cancel.
- Story 1.26: Per queued route: submit/poll/resume/cancel/terminal errors.
- Story 1.27: One leaf per legacy API operation (inventory then case) with request, result and errors.
- Story 1.28: One leaf per legacy plugin hook/option/tool entrypoint.
- Story 1.29: Установить контракт legacy import/auth lifecycle по документации, коду и тестам прежней dev; наблюдаемые эффекты относятся к M0.54.
- Story 1.30: Установить декларации и ограничения legacy shell/SDK/TUI entrypoints; фактическое исполнение относится к M0.54.
- Story 1.31: Per tuple: build/start/version/exit.
- Story 1.32: Per tuple: filesystem/process/network/PTY/UI capabilities as applicable.
- Story 1.33: Same operation × validation/error result.
- Story 1.34: Same operation × auth/CORS/Location when applicable.
- Story 1.35: Each fixture includes sessions/events/relations and expected order.
- Story 1.36: Include instructions/plugin/claims/jobs where present.
- Story 1.37: Per method: unchanged fixture success.
- Story 1.38: Per method: rejection/error and ordering.
- Story 1.39: Per method: side effects; unavailable user plugin becomes blocker.
- Story 1.40: Reconcile all required protocol/capability cells; unsupported cells have explicit reason.
- Story 1.41: Reconcile all routes and MIME/model-specific cases.
- Story 1.42: Reconcile legacy IDs separately from V2.
- Story 1.43: Mark unavailable tuples and evidence-backed blockers; no silent omission.
- Story 1.44: Reconcile every operation; explain OpenAPI/source differences.
- Story 1.45: Privacy and dataset completeness reconciliation.
- Story 1.46: Reconcile method count to source inventory.
- Story 1.47: Сверить platform/runtime applicability с M0.36 и записать неизвестные ограничения.
- Story 1.48: SSE cursor/order.
- Story 1.49: WebSocket/RPC handshake/auth.
- Story 1.50: Form create/recipient state.
- Story 1.51: Ordinary PTY create/read/write/resize/exit.
- Story 1.52: ACP consumer handshake/prompt/cancel.
- Story 1.53: Each supported import/export format on copy.
- Story 1.54: Stop source writer and take WAL-consistent backup.
- Story 1.55: Seed documented TS writes on fixture.
- Story 1.56: Pin prior dev plugin package/entrypoints.
- Story 1.57: Instance setup and selection.
- Story 1.58: Reentrant SDK callback.
- Story 1.59: Promise embedded app entrypoint.
- Story 1.60: Allowed filesystem root success.
- Story 1.61: Controlled endpoint allowed.
- Story 1.62: Goal completion public status/instructions.
- Story 1.63: Fixed-input latency/throughput baseline.
- Story 1.64: Clean install/start on each supported tuple.
- Story 1.65: Закрыть completeness только после машинно проверяемой сверки всех cells.
- Story 1.66: Resolve each of 4,773 unresolved capability records into stable IDs.
- Story 1.67: Replay then live event boundary.
- Story 1.68: Unicode/framing.
- Story 1.69: Request/correlation/success.
- Story 1.70: Valid answer/result.
- Story 1.71: Rejected answer.
- Story 1.72: Cancel and disappearance of consumer.
- Story 1.73: Persistent PTY create/attach/detach.
- Story 1.74: Unknown version refusal.
- Story 1.75: Corrupt/truncated input refusal.
- Story 1.76: Open backup and check integrity.
- Story 1.77: Freeze expected confirmed-write set.
- Story 1.78: Per legacy hook/option/tool fixture behavior.
- Story 1.79: Legacy auth/shell/SDK/TUI flows.
- Story 1.80: Scope isolation/cache key.
- Story 1.81: Reload/dispose/finalizers.
- Story 1.82: Durable storage read/write/restart.
- Story 1.83: RPC calls and cleanup.
- Story 1.84: Effect embedded app entrypoint.
- Story 1.85: Traversal/symlink escape denied without effect.
- Story 1.86: cwd and external path boundary.
- Story 1.87: Env and credential exposure.
- Story 1.88: Output bounds.
- Story 1.89: Owned process cleanup.
- Story 1.90: Blocked destination denied.
- Story 1.91: Relay authorization and cancel cleanup.
- Story 1.92: Sandbox-blocked public status.
- Story 1.93: Cancellation/recovery baseline.
- Story 1.94: Memory/CPU method and measurements.
- Story 1.95: Update success and failure recovery.
- Story 1.96: Stop/uninstall and user data preservation.
- Story 1.97: Assign operation, current/target owner and phase to each ID.
- Story 1.98: Disconnect/reconnect.
- Story 1.99: Error/unknown request.
- Story 1.100: Pending request on disconnect.
- Story 1.101: Resulting durable history/state.
- Story 1.102: Reconnect/restart/retention/exit.
- Story 1.103: Verify source copy unchanged and exact public error.
- Story 1.104: Compare IDs/relationships/event order.
- Story 1.105: Verify TS import contract after round-trip on copy.
- Story 1.106: Errors, order, dispose and corpus reconciliation.
- Story 1.107: Record unsupported runtime limits and reconcile.
- Story 1.108: Proxy cannot bypass restriction.
- Story 1.109: Verify no unbounded scheduler claim.
- Story 1.110: Freeze repeat count/environment/variance.
- Story 1.111: Rollback on isolated installation.
- Story 1.112: Attach public scenario or explicit blocker to each ID.
- Story 1.113: Cancel/backpressure.
- Story 1.114: Close and reconnect.
- Story 1.115: Reconcile cleanup and distinguish lifecycle contracts.
- Story 1.116: Reconcile missing writes; Rust reverse export remains M7.
- Story 1.117: Controlled Telegram notification delivery.
- Story 1.118: Predeclare numerical gate for each M0.61 metric.
- Story 1.119: Independent count/content reconciliation of enumeration.
- Story 1.120: Reconcile IDs and prove no hidden retry.
- Story 1.121: Delivery failure/error semantics.
- Story 1.122: Per-destination proxy selection.
- Story 1.123: Сопоставить gate с принятыми повторными измерениями M0.61; новые Original-измерения только для недостающей метрики/среды/числа повторов.
- Story 1.124: Existing web consumer executes one real public operation/stream.
- Story 1.125: Production TUI executes session/render/action flow.
- Story 1.126: Desktop lifecycle/public calls.
- Story 1.127: Promise and Effect SDK public flows, separately.
- Story 1.128: Enqueue is durable before wake.
- Story 1.129: Redaction and cleanup.
- Story 1.130: Reconcile consumer call inventories; declarations alone fail acceptance.
- Story 1.131: Delivery consumes inbox and inserts message atomically.
- Story 1.132: resume:false admits without execution.
- Story 1.133: Pending/delivered user and synthetic duplicate: first admission wins.
- Story 1.134: Cancel/update before delivery.
- Story 1.135: Safe/idle queue-steer order and compaction-before-move.
- Story 1.136: Cross-session/type ID conflict.
- Story 1.137: Reconcile durable state and first-admission clauses.
- Story 1.138: One stream per physical attempt and logical Step record.
- Story 1.139: Built-in/discovery/guidance/entry assembly.
- Story 1.140: Move control pending/conflict/result.
- Story 1.141: Background job start/progress/finish.
- Story 1.142: Pre-output retry does not spend another Step.
- Story 1.143: Continuation reloads projected history.
- Story 1.144: User interruption and terminal state.
- Story 1.145: Claim release on completion/failure/user interrupt.
- Story 1.146: Blob storage/content hash and initial values.
- Story 1.147: Job cancel.
- Story 1.148: Incomplete stream continuation accounting.
- Story 1.149: One context rejection retry/checkpoint.
- Story 1.150: Claim retained on shutdown/death and attempt limit after recovery.
- Story 1.151: Chronological changed-source update.
- Story 1.152: Unavailable source behavior.
- Story 1.153: Fork cutoff uses newest values.
- Story 1.154: Job/session restart recovery.
- Story 1.155: Reconcile Step/Attempt counters.
- Story 1.156: Move retains instruction epoch.
- Story 1.157: Revert/compaction epoch transition.
- Story 1.158: Reconcile producers and update ordering.
- Story 1.159: Strategy selection order (later registration wins).
- Story 1.160: Prepared request observable at strategy boundary.
- Story 1.161: Replacement window persisted.
- Story 1.162: Strategy rejection/interruption.
- Story 1.163: Usage/checkpoint after compaction.
- Story 1.164: Overflow recovery branch.
- Story 1.165: Reconcile policy and native strategy boundary.
- Story 1.166: Compaction control pending/conflict/result.
- Story 1.167: Ordering/cancel of pending controls.
- Story 1.168: Per R1–R7 group map capability→scenario→evidence.
- Story 1.169: Resolve each unmapped claim/feature or retain blocker.
- Story 1.170: Reconcile counts; relation-only links do not imply capability.
- Story 1.171: Verify all M0.01–64 statuses/dependencies.
- Story 1.172: Проверить воспроизводимость обязательного эталона К/Н и численных gates; переиспользовать принятые наблюдения, новые Original-запуски только для выявленных пробелов.
- Story 1.173: Enumerate remaining mandatory unknowns; must be empty.
- Story 1.174: Final M0 closure act with evidence links.

## Requirements & Constraints

- Сохранять публичное поведение поддерживаемых поверхностей: provider/model и LLM-потоки, плагины и SDK, HTTP/SSE/WebSocket/RPC, CLI/service/ACP, PTY/LSP, сессии и durable state, импорт/экспорт данных, права доступа, процессы, уведомления и установку. Охват фиксировать через конкретные operation, method, protocol, route, schema и platform IDs; V2 и legacy учитывать отдельно.
- Эталон должен различать контракт, выведенный из документации/исходников/тестов, и фактически наблюдённое поведение. Сначала применять уже принятые источники и наблюдения. Запуск Original нужен лишь для именованного неразрешённого вопроса или противоречия; новый результат не расширяет scope за свой ограниченный критерий.
- Не считать заявленную декларацию доказательством исполнения. Для каждого обязательного случая сохранять сценарий на публичной поверхности, результат, ошибки, порядок событий, эффекты и cleanup либо явный evidence-backed blocker. Нельзя молча опускать недоступные платформы, методы и сценарии.
- Соблюдать приватность fixtures и полноту исходного набора, WAL-consistent backup и проверку целостности копий. Проверять сохранение источника и публичный контракт после round-trip, не присваивая M0 обязанность reverse-export новых Rust-записей, оставленную M7.
- Для новых V2-наблюдений выбран OpenCode 2.3.2. Акты 2.0.16, результаты Direnv на 2.3.1 и legacy сохраняют привязки к исходным ревизиям.
- Текущий этап охватывает Linux ARM64. Для нагрузки B01 приняты численные пороги Original. Для неизменённых пользовательских плагинов закреплены AFT, Magic Context и Direnv в `specs/rust-epic1-unchanged-plugin-corpus.json`. Результат квалификации Linux ARM64 записан в итоговом акте. Для Linux x86/x64, macOS и Windows сохраняется отложенный этап.
- Общие ограничения миграции: один владелец product writes/recovery; Rust владеет execution/state, Bun не скрывает TS SessionRunner; не ослаблять security guarantees; ограничивать payload/backpressure, cancellation и cleanup. Для acceptance применять все соответствующие NFR и исходный task budget; M0 closure требует сверки всех IDs, статусов, зависимостей и доказательств.

## Technical Decisions

- Существующие SPEC, M0 планы, evidence и принятия являются источником контрактов; backlog сохраняет исходные legacy IDs, родителей, зависимости и budget IDs. BMAD story IDs служат навигацией, а не новым счётчиком попыток или разрешением исполнять работу.
- Эпик содержит 174 ориентирующие истории. Исполнять ограниченные атомарные исходные результаты с учётом dependency edges и gates; один leaf не заменяет полный phase gate. Уже принятые результаты использовать как references, не назначая их заново.
- Разрешённый набор platform/protocol/provider/schema и consumer случаев определяется принятыми inventories. Шаблоны семейств без заполненных inventory inputs не являются исполняемыми случаями. Для M0.62/.36/.53/.54 использовать соответствующие готовые решения; downstream acceptance закрыт до получения этих входов.
- Хранить evidence и акты в требуемом source scope, связывая каждый критерий с источником, наблюдением или блокером. Сохранить существующие worktrees и незавершённую работу; goal pause и текущая резервированная попытка не снимаются декомпозицией.

## Cross-Story Dependencies

Внутренний порядок задают зависимости в каталоге историй. M2 зависит от M0 и уже принятого M1, M3 от M2, M4 от M3. Проверяемые сценарии на доступных fixtures можно добавлять к частичному покрытию. Приёмка зависящих от корпуса историй требует полного обязательного набора наблюдений.

## Результат исполнения

Приняты все 174 истории в согласованном объёме Linux ARM64. Приёмка включает каталог возможностей, проверку воспроизводимости, контрольные измерения и известное ограничение PTY на musl. Бинарник OpenCode 2.3.2 с исправлением Workerd прошёл полноценный диалог с локальным провайдером и восстановление переписки после перезапуска. [Итоговый акт M0](../../specs/rust-m0-linux-arm64-closure.md) · [Реестр историй](epic-1-execution.json)
