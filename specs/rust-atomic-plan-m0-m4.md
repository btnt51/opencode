# Детализация атомарных задач M0–M4

Состояния и полный scope см. [общий атомарный план](rust-atomic-plan.md) и [основной реестр](rust-migration-tasks.md). Порядок M0 → M2 → M3 → M4. Только незавершённые остатки; принятые дочерние результаты не переоткрываются. У leaf одна наблюдаемая операция/переход; comparison, необходимые проверки, review и акт входят в его acceptance. Статус каждого leaf: запланирован, не принят.

## M0: reference Original

Для каждой строки сначала применить [политику эталона Original](rust-original-evidence-policy.md). К закрывается точным контрактом и ссылками на закреплённые источники; Н — подходящим принятым наблюдением либо новым точечным запуском при его отсутствии. Cleanup обязателен для выполненных процессов. Reference не означает Rust parity. M0.01–28 приняты.

| ID | Результат и критерий приёмки | Зависимости | Эталон Original |
|---|---|---|---|
| `M0.29.r04` | Зафиксировать конечный остаток parameter/variant IDs после c и сопоставить каждому конкретный сценарий по шаблону ниже. | M0.29.c, текущий ledger | К+Н |
| `M0.29.r05` | Извлечь точный ID первого оставшегося профиля и его обязательные case IDs, без новых сочетаний сверх исходного inventory. | M0.29.r04 | К+Н |
| `M0.29.r06` | Извлечь точный ID второго оставшегося профиля и его обязательные case IDs. | M0.29.r04 | К+Н |
| `M0.29.r07` | Матрица precedence/inheritance/alias/negation/default/cardinality связывает каждый вариант всех M0.29.r04–M0.29.r06 с evidence; нет сирот. | M0.29.r04–M0.29.r06 | К+Н |
| `M0.29.r08` | Сверить все parameter/profile/variant IDs и достаточность источников К/Н; акт M0.29 без требования заново исполнить каждый вариант. | M0.29.r03, M0.29.r04–M0.29.r07 | К+Н |
| `M0.30.r01` | Reconcile одна строка на CLI command/alias из конечного M0.02 inventory; каждый ID имеет source evidence или мотивированно неприменим. | M0.29, M0.02 | К |
| `M0.30.r02` | Reconcile одна строка на каждый из 121 option IDs M0.02, связать reference и parameter family. | M0.30.r01, M0.29 | К |
| `M0.30.r03` | Сверить обязательные env/config/channel/global сочетания, которые перечислены в M0.02; каждый gap имеет evidence ID. | M0.30.r01–M0.30.r02 | К |
| `M0.30.r04` | Сверить platform/runtime applicability с M0.36 и записать неизвестные ограничения. | M0.30.r01–M0.30.r03, M0.36 | К |
| `M0.30.r05` | Закрыть completeness только после машинно проверяемой сверки всех cells. | M0.30.r01–M0.30.r04 | К |
| `M0.31.r01` | Сверить 43 exports с source manifest, по одному export ID на строку. | Исходный export inventory | К |
| `M0.31.r02` | Сверить 23 declarations и их публичные shapes. | M0.31.r01 | К |
| `M0.31.r03` | Инвентаризовать wildcard/subpath exports и сверить count/source. | M0.31.r01 | К |
| `M0.31.r04` | Перечислить динамические import/loading boundaries. | M0.31.r01 | К |
| `M0.31.r05` | Перечислить отдельный capability ID каждому найденному public provider/media operation. | M0.31.r01–M0.31.r04 | К |
| `M0.31.r06` | Сверить полноту exports/declarations/operations, зафиксировать границы. | M0.31.r01–M0.31.r05 | К |
| `M0.32.r01` | Config/default/precedence для одного provider из source inventory. | M0.31.r05 | К+Н |
| `M0.32.r02` | Credential discovery для одного provider, включая отсутствие credentials. | M0.32.r01 | К+Н |
| `M0.32.r03` | Login/token/refresh по одному provider lifecycle. | M0.32.r02 | К+Н |
| `M0.32.r04` | Logout/removal и последующее состояние. | M0.32.r03 | К+Н |
| `M0.32.r05` | Metadata/catalog для одного provider/model family из inventory. | M0.32.r01 | К+Н |
| `M0.32.r06` | Model selection, unknown model и ошибки, один provider route. | M0.32.r05 | К+Н |
| `M0.32.r07` | Reconcile leaf IDs с полным provider inventory. | M0.32.r01–M0.32.r06 | К+Н |
| `M0.33.r01` | Инвентаризация протоколов: frozen ID каждому baseline protocol и capability matrix. | M0.31 | К+Н |
| `M0.33.r02` | Один protocol × text request/response. | M0.33.r01 | К+Н |
| `M0.33.r03` | Один protocol × tool call/result. | M0.33.r01 | К+Н |
| `M0.33.r04` | Один protocol × usage/cache/reasoning mapping. | M0.33.r01 | К+Н |
| `M0.33.r05` | Один protocol × provider errors/continuation. | M0.33.r01 | К+Н |
| `M0.33.r06` | Один protocol × stream EOF/cancel. | M0.33.r01 | К+Н |
| `M0.33.r07` | Reconcile all required protocol/capability cells; unsupported cells have explicit reason. | M0.33.r02–M0.33.r06 | К+Н |
| `M0.34.r01` | Enumerate exact inline/stream/queued media routes. | M0.31 | К+Н |
| `M0.34.r02` | Per route: inline body/result/error witness. | M0.34.r01 | К+Н |
| `M0.34.r03` | Per streaming route: framing/decoder/end/cancel. | M0.34.r01 | К+Н |
| `M0.34.r04` | Per queued route: submit/poll/resume/cancel/terminal errors. | M0.34.r01 | К+Н |
| `M0.34.r05` | Reconcile all routes and MIME/model-specific cases. | M0.34.r02–M0.34.r04 | К+Н |
| `M0.35.r01` | Pin historical legacy dev source/version/entrypoints. | source history | К |
| `M0.35.r02` | One leaf per legacy API operation (inventory then case) with request, result and errors. | M0.35.r01 | К |
| `M0.35.r03` | One leaf per legacy plugin hook/option/tool entrypoint. | M0.35.r01 | К |
| `M0.35.r04` | Legacy import/auth lifecycle cases. | M0.35.r01 | К |
| `M0.35.r05` | Legacy shell/SDK/TUI entrypoints. | M0.35.r01 | К |
| `M0.35.r06` | Reconcile legacy IDs separately from V2. | M0.35.r02–M0.35.r05 | К |
| `M0.36.r01` | Freeze supported OS/architecture/runtime tuple list from release support. | release inventory | К+Н |
| `M0.36.r02` | Per tuple: build/start/version/exit. | M0.36.r01 | К+Н |
| `M0.36.r03` | Per tuple: filesystem/process/network/PTY/UI capabilities as applicable. | M0.36.r01 | К+Н |
| `M0.36.r04` | Mark unavailable tuples and evidence-backed blockers; no silent omission. | M0.36.r02–M0.36.r03 | К+Н |
| `M0.37.r01` | Resolve each of 4,773 unresolved capability records into stable IDs. | M0.31–36 | К |
| `M0.37.r02` | Assign operation, current/target owner and phase to each ID. | M0.37.r01 | К |
| `M0.37.r03` | Attach public scenario or explicit blocker to each ID. | M0.37.r02 | К |
| `M0.37.r04` | Independent count/content reconciliation of enumeration. | M0.37.r01–M0.37.r03 | К |

| ID | Результат и критерий приёмки | Зависимости | Эталон Original |
|---|---|---|---|
| `M0.38.r01` | One HTTP operation × successful request/result and defaults. | M0.31, operation inventory | К+Н |
| `M0.38.r02` | Same operation × validation/error result. | M0.38.r01 | К+Н |
| `M0.38.r03` | Same operation × auth/CORS/Location when applicable. | M0.38.r01 | К+Н |
| `M0.38.r04` | Reconcile every operation; explain OpenAPI/source differences. | M0.38.r01–M0.38.r03 | К+Н |
| `M0.39.r01` | SSE cursor/order. | M0.38 | Н |
| `M0.39.r02` | Replay then live event boundary. | M0.39.r01 | Н |
| `M0.39.r03` | Unicode/framing. | M0.39.r01 | Н |
| `M0.39.r04` | Disconnect/reconnect. | M0.39.r02 | Н |
| `M0.39.r05` | Cancel/backpressure. | M0.39.r04 | Н |
| `M0.39.r06` | Reconcile IDs and prove no hidden retry. | M0.39.r01–M0.39.r05 | Н |
| `M0.40.r01` | WebSocket/RPC handshake/auth. | M0.38 | Н |
| `M0.40.r02` | Request/correlation/success. | M0.40.r01 | Н |
| `M0.40.r03` | Error/unknown request. | M0.40.r02 | Н |
| `M0.40.r04` | Pending request on disconnect. | M0.40.r02 | Н |
| `M0.40.r05` | Close and reconnect. | M0.40.r04 | Н |
| `M0.41.r01` | Form create/recipient state. | M0.38 | Н |
| `M0.41.r02` | Valid answer/result. | M0.41.r01 | Н |
| `M0.41.r03` | Rejected answer. | M0.41.r01 | Н |
| `M0.41.r04` | Cancel and disappearance of consumer. | M0.41.r01 | Н |
| `M0.41.r05` | Resulting durable history/state. | M0.41.r02–M0.41.r04 | Н |
| `M0.42.r01` | Ordinary PTY create/read/write/resize/exit. | M0.36 | Н |
| `M0.42.r02` | Persistent PTY create/attach/detach. | M0.42.r01 | Н |
| `M0.42.r03` | Reconnect/restart/retention/exit. | M0.42.r02 | Н |
| `M0.42.r04` | Reconcile cleanup and distinguish lifecycle contracts. | M0.42.r01–M0.42.r03 | Н |
| `M0.43.r01` | Existing web consumer executes one real public operation/stream. | M0.38–39 | Н |
| `M0.43.r02` | Production TUI executes session/render/action flow. | M0.38–39 | Н |
| `M0.43.r03` | Desktop lifecycle/public calls. | M0.38–40 | Н |
| `M0.43.r04` | Promise and Effect SDK public flows, separately. | M0.38–40 | Н |
| `M0.43.r05` | ACP consumer handshake/prompt/cancel. | M0.38 | Н |
| `M0.43.r06` | Reconcile consumer call inventories; declarations alone fail acceptance. | M0.43.r01–M0.43.r05 | Н |
| `M0.44.r01` | Enqueue is durable before wake. | M0.38–39 | К+Н |
| `M0.44.r02` | Delivery consumes inbox and inserts message atomically. | M0.44.r01 | К+Н |
| `M0.44.r03` | resume:false admits without execution. | M0.44.r01 | К+Н |
| `M0.44.r04` | Pending/delivered user and synthetic duplicate: first admission wins. | M0.44.r01 | К+Н |
| `M0.44.r05` | Cross-session/type ID conflict. | M0.44.r04 | К+Н |
| `M0.44.r06` | Cancel/update before delivery. | M0.44.r01 | К+Н |
| `M0.44.r07` | Safe/idle queue-steer order and compaction-before-move. | M0.44.r01 | К+Н |
| `M0.44.r08` | Reconcile durable state and first-admission clauses. | M0.44.r01–M0.44.r07 | К+Н |
| `M0.45.r01` | One stream per physical attempt and logical Step record. | M0.44 | Н |
| `M0.45.r02` | Pre-output retry does not spend another Step. | M0.45.r01 | Н |
| `M0.45.r03` | Continuation reloads projected history. | M0.45.r01 | Н |
| `M0.45.r04` | Incomplete stream continuation accounting. | M0.45.r03 | Н |
| `M0.45.r05` | One context rejection retry/checkpoint. | M0.45.r03 | Н |
| `M0.45.r06` | User interruption and terminal state. | M0.45.r01 | Н |
| `M0.45.r07` | Claim release on completion/failure/user interrupt. | M0.45.r01 | Н |
| `M0.45.r08` | Claim retained on shutdown/death and attempt limit after recovery. | M0.45.r07 | Н |
| `M0.45.r09` | Reconcile Step/Attempt counters. | M0.45.r01–M0.45.r08 | Н |
| `M0.46.r01` | Built-in/discovery/guidance/entry assembly. | M0.44 | К+Н |
| `M0.46.r02` | Blob storage/content hash and initial values. | M0.46.r01 | К+Н |
| `M0.46.r03` | Chronological changed-source update. | M0.46.r02 | К+Н |
| `M0.46.r04` | Unavailable source behavior. | M0.46.r02 | К+Н |
| `M0.46.r05` | Fork cutoff uses newest values. | M0.46.r02 | К+Н |
| `M0.46.r06` | Move retains instruction epoch. | M0.46.r03 | К+Н |
| `M0.46.r07` | Revert/compaction epoch transition. | M0.46.r03 | К+Н |
| `M0.46.r08` | Reconcile producers and update ordering. | M0.46.r01–M0.46.r07 | К+Н |
| `M0.47.r01` | Strategy selection order (later registration wins). | M0.46 | Н |
| `M0.47.r02` | Prepared request observable at strategy boundary. | M0.47.r01 | Н |
| `M0.47.r03` | Replacement window persisted. | M0.47.r02 | Н |
| `M0.47.r04` | Usage/checkpoint after compaction. | M0.47.r03 | Н |
| `M0.47.r05` | Strategy rejection/interruption. | M0.47.r02 | Н |
| `M0.47.r06` | Overflow recovery branch. | M0.47.r04 | Н |
| `M0.47.r07` | Reconcile policy and native strategy boundary. | M0.47.r01–M0.47.r06 | Н |
| `M0.48.r01` | Move control pending/conflict/result. | M0.44 | Н |
| `M0.48.r02` | Compaction control pending/conflict/result. | M0.47 | Н |
| `M0.48.r03` | Ordering/cancel of pending controls. | M0.48.r01–M0.48.r02 | Н |
| `M0.48.r04` | Background job start/progress/finish. | M0.44 | Н |
| `M0.48.r05` | Job cancel. | M0.48.r04 | Н |
| `M0.48.r06` | Job/session restart recovery. | M0.48.r04–M0.48.r05 | Н |
| `M0.49.r01` | One anonymized fixture per supported source schema, list exact versions first. | source DB inventory | К+Н |
| `M0.49.r02` | Each fixture includes sessions/events/relations and expected order. | M0.49.r01 | К+Н |
| `M0.49.r03` | Include instructions/plugin/claims/jobs where present. | M0.49.r01 | К+Н |
| `M0.49.r04` | Privacy and dataset completeness reconciliation. | M0.49.r02–M0.49.r03 | К+Н |
| `M0.50.r01` | Each supported import/export format on copy. | M0.49 | К+Н |
| `M0.50.r02` | Unknown version refusal. | M0.50.r01 | К+Н |
| `M0.50.r03` | Corrupt/truncated input refusal. | M0.50.r01 | К+Н |
| `M0.50.r04` | Verify source copy unchanged and exact public error. | M0.50.r02–M0.50.r03 | К+Н |
| `M0.51.r01` | Stop source writer and take WAL-consistent backup. | M0.49 | Н |
| `M0.51.r02` | Open backup and check integrity. | M0.51.r01 | Н |
| `M0.51.r03` | Compare IDs/relationships/event order. | M0.51.r02 | Н |
| `M0.52.r01` | Seed documented TS writes on fixture. | M0.49 | К+Н |
| `M0.52.r02` | Freeze expected confirmed-write set. | M0.52.r01 | К+Н |
| `M0.52.r03` | Verify TS import contract after round-trip on copy. | M0.52.r02 | К+Н |
| `M0.52.r04` | Reconcile missing writes; Rust reverse export remains M7. | M0.52.r03 | К+Н |
| `M0.53.r01` | Freeze all current V2 public plugin domain/method IDs. | M0.31 | К+Н |
| `M0.53.r02` | Per method: unchanged fixture success. | M0.53.r01 | К+Н |
| `M0.53.r03` | Per method: rejection/error and ordering. | M0.53.r01 | К+Н |
| `M0.53.r04` | Per method: side effects; unavailable user plugin becomes blocker. | M0.53.r01 | К+Н |
| `M0.53.r05` | Reconcile method count to source inventory. | M0.53.r02–M0.53.r04 | К+Н |
| `M0.54.r01` | Pin prior dev plugin package/entrypoints. | M0.35 | К+Н |
| `M0.54.r02` | Per legacy hook/option/tool fixture behavior. | M0.54.r01 | К+Н |
| `M0.54.r03` | Legacy auth/shell/SDK/TUI flows. | M0.54.r01 | К+Н |
| `M0.54.r04` | Errors, order, dispose and corpus reconciliation. | M0.54.r02–M0.54.r03 | К+Н |
| `M0.55.r01` | Instance setup and selection. | M0.53 | Н |
| `M0.55.r02` | Scope isolation/cache key. | M0.55.r01 | Н |
| `M0.55.r03` | Reload/dispose/finalizers. | M0.55.r01 | Н |
| `M0.55.r04` | Reentrant SDK callback. | M0.53 | Н |
| `M0.55.r05` | Durable storage read/write/restart. | M0.55.r01 | Н |
| `M0.55.r06` | RPC calls and cleanup. | M0.55.r01 | Н |
| `M0.56.r01` | Promise embedded app entrypoint. | M0.53 | Н |
| `M0.56.r02` | Effect embedded app entrypoint. | M0.56.r01 | Н |
| `M0.56.r03` | Per Workerd entrypoint/runtime invocation. | M0.31 | Н |
| `M0.56.r04` | Record unsupported runtime limits and reconcile. | M0.56.r01–M0.56.r03 | Н |
| `M0.57.r01` | Allowed filesystem root success. | M0.36 | Н |
| `M0.57.r02` | Traversal/symlink escape denied without effect. | M0.57.r01 | Н |
| `M0.57.r03` | cwd and external path boundary. | M0.57.r01 | Н |
| `M0.57.r04` | Env and credential exposure. | M0.57.r01 | Н |
| `M0.57.r05` | Output bounds. | M0.57.r01 | Н |
| `M0.57.r06` | Owned process cleanup. | M0.57.r01 | Н |
| `M0.58.r01` | Controlled endpoint allowed. | M0.36 | Н |
| `M0.58.r02` | Blocked destination denied. | M0.58.r01 | Н |
| `M0.58.r03` | Proxy cannot bypass restriction. | M0.58.r02 | Н |
| `M0.58.r04` | Relay authorization and cancel cleanup. | M0.58.r01 | Н |
| `M0.59.r01` | Goal completion public status/instructions. | M0.53 | Н |
| `M0.59.r02` | Sandbox-blocked public status. | M0.59.r01 | Н |
| `M0.59.r03` | Verify no unbounded scheduler claim. | M0.59.r01–M0.59.r02 | Н |
| `M0.60.r01` | Controlled Telegram notification delivery. | M0.58 | Н |
| `M0.60.r02` | Delivery failure/error semantics. | M0.60.r01 | Н |
| `M0.60.r03` | Per-destination proxy selection. | M0.60.r01 | Н |
| `M0.60.r04` | Redaction and cleanup. | M0.60.r01–M0.60.r03 | Н |
| `M0.61.r01` | Fixed-input latency/throughput baseline. | M0.36 | Н |
| `M0.61.r02` | Cancellation/recovery baseline. | M0.61.r01 | Н |
| `M0.61.r03` | Memory/CPU method and measurements. | M0.61.r01 | Н |
| `M0.61.r04` | Freeze repeat count/environment/variance. | M0.61.r01–M0.61.r03 | Н |
| `M0.62.r01` | Predeclare numerical gate for each M0.61 metric. | M0.61 | К |
| `M0.62.r02` | Confirm gate using repeated comparable baseline runs. | M0.62.r01 | К |
| `M0.63.r01` | Clean install/start on each supported tuple. | M0.36 | Н |
| `M0.63.r02` | Update success and failure recovery. | M0.63.r01 | Н |
| `M0.63.r03` | Stop/uninstall and user data preservation. | M0.63.r01 | Н |
| `M0.63.r04` | Rollback on isolated installation. | M0.63.r02–M0.63.r03 | Н |
| `M0.64.r01` | Per R1–R7 group map capability→scenario→evidence. | M0.31–63 | К |
| `M0.64.r02` | Resolve each unmapped claim/feature or retain blocker. | M0.64.r01 | К |
| `M0.64.r03` | Reconcile counts; relation-only links do not imply capability. | M0.64.r02 | К |
| `M0.65.r01` | Verify all M0.01–64 statuses/dependencies. | M0.64 | К |
| `M0.65.r02` | Проверить воспроизводимость обязательного эталона К/Н и численных gates; переиспользовать принятые наблюдения, новые Original-запуски только для выявленных пробелов. | M0.65.r01 | К |
| `M0.65.r03` | Enumerate remaining mandatory unknowns; must be empty. | M0.65.r01 | К |
| `M0.65.r04` | Final M0 closure act with evidence links. | M0.65.r02–M0.65.r03 | К |


## M2 — autonomous Rust agent (только после M0)

Leaf закрывается фактической проверкой Rust против установленного эталона Original; заново запускать Original при достаточных существующих доказательствах не требуется. Existing accepted M2A/B/C evidence переиспользуется по неизменным hashes.

| ID | Наблюдаемый результат и условие | Зависимость | Эталон Original |
|---|---|---|---|
| `M2.01.r01` | Перечень всех экспериментальных операций с публичными входами/выходами. | M0 | К |
| `M2.01.r02` | Связать каждую операцию с M0 scenario и оставить точный delta. | M2.01.r01 | К |
| `M2.01.r03` | Граница scope: M6 consumers вынесены, список не содержит их как закрытых. | M2.01.r02 | К |
| `M2.02.r01` | Durable store create/open и schema version. | M1 | К+Н |
| `M2.02.r02` | Atomic write и recovery после прерывания записи. | M2.02.r01 | К+Н |
| `M2.02.r03` | Malformed/unknown schema даёт public error. | M2.02.r01 | К+Н |
| `M2.02.r04` | Reopen возвращает те же подтверждённые записи. | M2.02.r02 | К+Н |
| `M2.02.r05` | Один writer, доказать отсутствие TS writer. | M2.02.r04 | К+Н |
| `M2.03.r01` | Native protocol отправляет text request и возвращает text. | M0.33, M2.02 | К+Н |
| `M2.03.r02` | Tool call/result frames сопоставлены по ID. | M2.03.r01 | К+Н |
| `M2.03.r03` | Usage fields сохранены. | M2.03.r01 | К+Н |
| `M2.03.r04` | Provider error переводится в заявленный terminal result. | M2.03.r01 | К+Н |
| `M2.03.r05` | Stream cancel закрывает все принадлежащие ресурсы. | M2.03.r01 | К+Н |
| `M2.04.r01` | Публичное создание Session возвращает устойчивый ID. | M2.02–03 | К+Н |
| `M2.04.r02` | Prompt привязан к этому ID и истории. | M2.04.r01 | К+Н |
| `M2.04.r03` | Stream text/event и завершающее состояние. | M2.04.r02 | К+Н |
| `M2.04.r04` | Ошибка оставляет документированное terminal состояние. | M2.04.r03 | К+Н |
| `M2.04.r05` | После reopen истории видны prompt/ответ. | M2.04.r04 | К+Н |
| `M2.05.r01` | Загружается unchanged JS plugin. | M1 | К+Н |
| `M2.05.r02` | Plugin transform действует на объявленной фазе одного request. | M2.05.r01 | К+Н |
| `M2.05.r03` | Проверены выходной request, plugin error и dispose. | M2.05.r02 | К+Н |
| `M2.06.r01` | Регистрируется deterministic safe tool. | M2.05 | К+Н |
| `M2.06.r02` | Tool исполняется, результат привязан к вызову и сохраняется. | M2.06.r01 | К+Н |
| `M2.06.r03` | Модель продолжает после tool и завершает ответ. | M2.06.r02,M2.03 | К+Н |
| `M2.06.r04` | Публично запрещены shell и произвольная запись в этом tool profile. | M2.06.r01 | К+Н |
| `M2.07.r01` | Interrupt активного provider stream завершает его и состояние. | M2.03 | К+Н |
| `M2.07.r02` | Interrupt активного safe tool завершает принадлежащую работу. | M2.06 | К+Н |
| `M2.07.r03` | После обоих исходов нет активного owned task. | M2.07.r01–M2.07.r02 | К+Н |
| `M2.08.r01` | Остановить процесс после подтверждённой истории. | M2.04 | К+Н |
| `M2.08.r02` | Reopen читает прежнюю history/tool results. | M2.08.r01 | К+Н |
| `M2.08.r03` | Доказано отсутствие неявного TS SessionRunner запуска. | M2.08.r02 | К+Н |
| `M2.09.r01` | CLI принимает prompt и возвращает success/error. | M2.04 | К+Н |
| `M2.09.r02` | HTTP auth/success/error для той же операции. | M2.09.r01 | К+Н |
| `M2.09.r03` | SSE framing/disconnect/cancel. | M2.09.r02 | К+Н |
| `M2.09.r04` | Сравнить результат CLI и HTTP на одном prompt. | M2.09.r01–M2.09.r03 | К+Н |
| `M2.10.r01` | Полный замороженный deterministic M2 corpus. | M2.01–09 | К+Н |
| `M2.10.r02` | Отдельный live stream smoke. | M2.10.r05 | К+Н |
| `M2.10.r03` | Live tool continuation. | M2.10.r02 | К+Н |
| `M2.10.r04` | Live cancellation and cleanup. | M2.10.r02 | К+Н |
| `M2.10.r05` | До live-запусков выбрать минимально дорогую пригодную OpenRouter модель; записать источник/дату, ключ не логировать. | M2.10.r01 | К+Н |
| `M2.11.r01` | Closure: все M2.01–10, один кандидат, gate prompt→tool→answer→reopen, regression/review/акт. | M2.01–10 | К+Н |

## M3 — Session/recovery (после M2)

| ID | Наблюдаемый результат и условие | Зависимость | Эталон Original |
|---|---|---|---|
| `M3.01.r01` | Durable enqueue опубликован до wake. | M2 | К+Н |
| `M3.01.r02` | Inbox consume и visible message атомарны. | M3.01.r01 | К+Н |
| `M3.01.r03` | resume:false только admit. | M3.01.r01 | К+Н |
| `M3.02.r01` | Pending user duplicate: first wins. | M3.01 | К+Н |
| `M3.02.r02` | Delivered duplicate из projection также first wins. | M3.02.r01 | К+Н |
| `M3.02.r03` | Synthetic duplicate и cross-session/type conflicts. | M3.02.r01 | К+Н |
| `M3.03.r01` | Cancel queued item до delivery. | M3.01 | К+Н |
| `M3.03.r02` | Update queued item до delivery. | M3.03.r01 | К+Н |
| `M3.03.r03` | Promote queue↔steer до delivery. | M3.03.r01 | К+Н |
| `M3.04.r01` | Safe boundary steering order. | M3.03 | К+Н |
| `M3.04.r02` | Idle steers priority. | M3.04.r01 | К+Н |
| `M3.04.r03` | Compaction priority до move. | M3.04.r01 | К+Н |
| `M3.04.r04` | FIFO выдаёт ровно один queued item перед reevaluation. | M3.04.r01 | К+Н |
| `M3.05.r01` | Same Session resume joins active drain. | M2 | К+Н |
| `M3.05.r02` | Prompt wakeups coalesce. | M3.05.r01 | К+Н |
| `M3.05.r03` | Different Sessions run concurrently. | M3.05.r01 | К+Н |
| `M3.05.r04` | Coordinator keyed by Session ID; Location resolved at drain. | M3.05.r01 | К+Н |
| `M3.06.r01` | Один LLM stream на Physical Attempt и logical Step record. | M2 | К+Н |
| `M3.06.r02` | Generic pre-output retry не расходует следующий Step. | M3.06.r01 | К+Н |
| `M3.06.r03` | Новое user input сбрасывает allowance. | M3.06.r01 | К+Н |
| `M3.06.r04` | Batch of steers сбрасывает allowance единожды. | M3.06.r03 | К+Н |
| `M3.07.r01` | Reload projected history before continuation. | M3.06 | К+Н |
| `M3.07.r02` | Incomplete stream continuation counters. | M3.07.r01 | К+Н |
| `M3.07.r03` | Full-context retry ровно один раз после rejection. | M3.07.r01 | К+Н |
| `M3.07.r04` | Durable checkpoint сохраняет attempts/usage. | M3.07.r01–M3.07.r03 | К+Н |
| `M3.08.r01` | Completion/failure/user interrupt release claim. | M3.06 | К+Н |
| `M3.08.r02` | Shutdown/death preserves claim. | M3.08.r01 | К+Н |
| `M3.08.r03` | Live owner takeover rejected. | M3.08.r02 | К+Н |
| `M3.09.r01` | Startup обнаруживает claimed top-level Sessions. | M3.08 | К+Н |
| `M3.09.r02` | Resume сохраняет per-execution attempt limit. | M3.09.r01 | К+Н |
| `M3.09.r03` | Exhausted limit terminalizes; repeat effects explicitly at-least-once. | M3.09.r02 | К+Н |
| `M3.10.r01` | Interrupt active local ownership chain. | M3.05 | К+Н |
| `M3.10.r02` | Known idle/unowned session is no-op. | M3.10.r01 | К+Н |
| `M3.10.r03` | Unknown Session public error. | M3.10.r01 | К+Н |
| `M3.11.r01` | Runner/model/tool/permissions scoped to Location. | M3.05 | К+Н |
| `M3.11.r02` | Select plugin instance with isolated cache key. | M3.11.r01 | К+Н |
| `M3.11.r03` | Dispose/cleanup selected instance. | M3.11.r02 | К+Н |
| `M3.12.r01` | Compose built-in/discovery/guidance/entries into request. | M0.46 | К+Н |
| `M3.12.r02` | Persist blobs/state/hashes; epoch baseline and chronological updates. | M3.12.r01 | К+Н |
| `M3.12.r03` | One public producer leaf per M0 NI07 inventory, preserving observed domain. | M3.12.r01 | К+Н |
| `M3.12.r04` | Reconcile producer inventory and render order. | M3.12.r01–M3.12.r03 | К+Н |
| `M3.13.r01` | Unavailable source retains last known value. | M3.12 | К+Н |
| `M3.13.r02` | Only incomplete initial delta is blocked. | M3.13.r01 | К+Н |
| `M3.13.r03` | Recovery source produces chronological update. | M3.13.r01 | К+Н |
| `M3.14.r01` | Completed compaction moves instruction epoch. | M3.12,M3.15 | К+Н |
| `M3.14.r02` | Session move retains epoch and destination updates are chronological. | M3.12 | К+Н |
| `M3.14.r03` | Committed revert clears epoch. | M3.12, Session revert-контракт M0.46 (интеграция файлов позже в M4.14) | К+Н |
| `M3.14.r04` | Fork adopts newest values when history cutoff is earlier. | M3.12 | К+Н |
| `M3.15.r01` | Native strategy registration and latest-wins selection. | M3.12 | К+Н |
| `M3.15.r02` | Prepared request passed to strategy. | M3.15.r01 | К+Н |
| `M3.15.r03` | Replacement window persisted. | M3.15.r02 | К+Н |
| `M3.15.r04` | Core retains policy/usage/checkpoint ownership. | M3.15.r03 | К+Н |
| `M3.16.r01` | Overflow detected and one rebuild only. | M3.06–09,M3.15 | К+Н |
| `M3.16.r02` | Rejection/interruption paths have bounded terminal state. | M3.16.r01 | К+Н |
| `M3.16.r03` | Usage/checkpoint survives rebuild. | M3.16.r01 | К+Н |
| `M3.17.r01` | Move control conflict/cancel/result. | M3.01–04 | К+Н |
| `M3.17.r02` | Compaction control conflict/cancel/result. | M3.15 | К+Н |
| `M3.17.r03` | Pending control priority and delivery ordering. | M3.17.r01–M3.17.r02 | К+Н |
| `M3.18.r01` | Background job durable start/progress/result. | M3.01 | К+Н |
| `M3.18.r02` | Job cancellation releases owned resources. | M3.18.r01 | К+Н |
| `M3.18.r03` | Restart recovers job and Session relation. | M3.18.r01–M3.18.r02 | К+Н |
| `M3.19.r01` | Durable event contains irreducible fact only. | M3.01 | К+Н |
| `M3.19.r02` | Projection reconstructs derived state. | M3.19.r01 | К+Н |
| `M3.19.r03` | Replay cursor/order/reconnect. | M3.19.r02 | К+Н |
| `M3.19.r04` | Replay ownership separate from execution ownership. | M3.19.r03 | К+Н |
| `M3.20.r01` | Crash immediately before/after admission. | M3.01 | Н |
| `M3.20.r02` | Crash before/after delivery. | M3.20.r01 | Н |
| `M3.20.r03` | Crash around claim acquisition/release. | M3.08 | Н |
| `M3.20.r04` | Crash during provider/stream continuation. | M3.07 | Н |
| `M3.20.r05` | Crash during safe tool and job. | M3.18 | Н |
| `M3.20.r06` | Crash/restart host and reconcile duplicate effects/attempt limit. | M3.20.r01–M3.20.r05 | Н |
| `M3.21.r01` | Closure: R3 corpus, Instructions/compaction/controls/jobs, profiles, regression, review and act. | M3.01–20 | К+Н |


## M4: оставшиеся инструменты и ограничения

Приняты M4.02–04 и ограниченные дочерние акты read/shell/permissions/forms/search.
Ниже проверяется только остаток сверх их критериев; старый код и доказательства используются повторно.
Каждый результат включает фактический Rust case → сравнение с установленным эталоном выхода, состояния и cleanup. Новый Original нужен только для непокрытого вопроса.

| ID | Результат и критерий приёмки | Зависимости | Эталон Original |
|---|---|---|---|
| `M4.01.r01` | List директории: элементы и порядок совпали; результат и эффекты совпадают с reference. | M0.57 | К+Н |
| `M4.01.r02` | Чтение отсутствующего файла: та же ошибка без записи; результат и эффекты совпадают с reference. | M0.57 | К+Н |
| `M4.01.r03` | Один encoding/MIME case из inventory: те же bytes/text; результат и эффекты совпадают с reference. | M0.57 | К+Н |
| `M4.01.r04` | Большой файл: точные границы чтения/вывода; результат и эффекты совпадают с reference. | M0.57 | К+Н |
| `M4.05.r01` | cwd команды совпадает с заданным каталогом; результат и эффекты совпадают с reference. | M0.57 | К+Н |
| `M4.05.r02` | env override и unset наблюдаются в дочернем процессе; результат и эффекты совпадают с reference. | M0.57 | К+Н |
| `M4.05.r03` | stdin EOF и ввод данных дают ожидаемый выход; результат и эффекты совпадают с reference. | M0.57 | К+Н |
| `M4.05.r04` | Раздельные stdout/stderr pipes сохраняют потоки; результат и эффекты совпадают с reference. | M0.57 | К+Н |
| `M4.05.r05` | Exit/signal дочерней команды, следующий запрос к агенту успешен; результат и эффекты совпадают с reference. | M0.57 | К+Н |
| `M4.05.r06` | Вызов bash из реального агента/TUI и потоковый вывод; результат и эффекты совпадают с reference. | M0.57 | К+Н |
| `M4.05.r07` | Timeout/cancel: переиспользовать принятые a/b, проверить только ещё открытые границы; результат и эффекты совпадают с reference. | M0.57 | К+Н |
| `M4.06.r01` | Spawn возвращает стабильный ID процесса; результат и эффекты совпадают с reference. | M4.05 | К+Н |
| `M4.06.r02` | Status отражает running и terminal состояние; результат и эффекты совпадают с reference. | M4.05 | К+Н |
| `M4.06.r03` | Read возвращает нужный участок вывода; результат и эффекты совпадают с reference. | M4.05 | К+Н |
| `M4.06.r04` | Stop завершает принадлежащих потомков; результат и эффекты совпадают с reference. | M4.05 | К+Н |
| `M4.06.r05` | Повторный stop и неизвестный ID дают baseline исход; результат и эффекты совпадают с reference. | M4.05 | К+Н |
| `M4.07.r01` | Завершить сохранённый M4.07.c2: shell allow/deny и побочный эффект; результат и эффекты совпадают с reference. | M0.41, M0.57 | К+Н |
| `M4.07.r02` | Оставшиеся c3 gates: один tool/decision case по inventory; результат и эффекты совпадают с reference. | M0.41, M0.57 | К+Н |
| `M4.07.r03` | Сохранённое разрешение применяется в нужной области; результат и эффекты совпадают с reference. | M0.41, M0.57 | К+Н |
| `M4.07.r04` | Отмена pending запроса предотвращает запуск инструмента; результат и эффекты совпадают с reference. | M0.41, M0.57 | К+Н |
| `M4.08.r01` | Запись в разрешённый root проходит; результат и эффекты совпадают с reference. | M0.57 | К+Н |
| `M4.08.r02` | Traversal за root отклонён без эффекта; результат и эффекты совпадают с reference. | M0.57 | К+Н |
| `M4.08.r03` | Symlink за root отклонён без эффекта; результат и эффекты совпадают с reference. | M0.57 | К+Н |
| `M4.08.r04` | Один baseline boundary case вложенного пути воспроизведён; результат и эффекты совпадают с reference. | M0.57 | К+Н |
| `M4.09.r01` | Доступ к разрешённому loopback endpoint; результат и эффекты совпадают с reference. | M0.58 | К+Н |
| `M4.09.r02` | Запрещённый endpoint недоступен через relay; результат и эффекты совпадают с reference. | M0.58 | К+Н |
| `M4.09.r03` | Proxy применяет тот же запрет; результат и эффекты совпадают с reference. | M0.58 | К+Н |
| `M4.09.r04` | Redirect не обходит заданную policy; результат и эффекты совпадают с reference. | M0.58 | К+Н |
| `M4.10.r01` | Provider allow/deny на controlled endpoint; результат и эффекты совпадают с reference. | M4.09 | К+Н |
| `M4.10.r02` | MCP allow/deny на controlled endpoint; результат и эффекты совпадают с reference. | M4.09 | К+Н |
| `M4.10.r03` | Отмена provider закрывает соединение; результат и эффекты совпадают с reference. | M4.09 | К+Н |
| `M4.10.r04` | Отмена MCP закрывает соединение; результат и эффекты совпадают с reference. | M4.09 | К+Н |
| `M4.11.r01` | Разрешённый env передан только нужному subprocess; результат и эффекты совпадают с reference. | M0.57 | К+Н |
| `M4.11.r02` | Запрещённый credential/env не передан; результат и эффекты совпадают с reference. | M0.57 | К+Н |
| `M4.11.r03` | Secret redaction в stdout/error/public diagnostics; результат и эффекты совпадают с reference. | M0.57 | К+Н |
| `M4.12.r01` | Time limit завершает процесс, агент отвечает дальше; результат и эффекты совпадают с reference. | M4.05 | К+Н |
| `M4.12.r02` | Output limit сохраняет объявленный truncation marker; результат и эффекты совпадают с reference. | M4.05 | К+Н |
| `M4.12.r03` | Process limit отклоняет превышение без orphan; результат и эффекты совпадают с reference. | M4.05 | К+Н |
| `M4.12.r04` | Отмена при заполненном pipe завершается без зависания; результат и эффекты совпадают с reference. | M4.05 | К+Н |
| `M4.13.r01` | Snapshot фиксирует отслеживаемое рабочее состояние; результат и эффекты совпадают с reference. | M0.57 | К+Н |
| `M4.13.r02` | Исключённые файлы/секреты не попадают в snapshot; результат и эффекты совпадают с reference. | M0.57 | К+Н |
| `M4.13.r03` | Diff после одной правки соответствует baseline; результат и эффекты совпадают с reference. | M0.57 | К+Н |
| `M4.14.r01` | Revert восстанавливает изменённый файл; результат и эффекты совпадают с reference. | M4.13, M3.14 | К+Н |
| `M4.14.r02` | Revert восстанавливает добавление/удаление; результат и эффекты совпадают с reference. | M4.13, M3.14 | К+Н |
| `M4.14.r03` | Session revert и Instructions epoch согласованы; результат и эффекты совпадают с reference. | M4.13, M3.14 | К+Н |
| `M4.14.r04` | Отказ/отмена revert не выдаёт ложный success; результат и эффекты совпадают с reference. | M4.13, M3.14 | К+Н |
| `M4.15.r01` | Агент читает и меняет один тестовый проект; результат и эффекты совпадают с reference. | M4.01–14 | К+Н |
| `M4.15.r02` | Агент запускает проверку внесённой правки; результат и эффекты совпадают с reference. | M4.01–14 | К+Н |
| `M4.15.r03` | Denial запрещённого изменения сохраняет файлы; результат и эффекты совпадают с reference. | M4.01–14 | К+Н |
| `M4.15.r04` | Завершение задачи не оставляет принадлежащих процессов; результат и эффекты совпадают с reference. | M4.01–14 | К+Н |
| `M4.16.r01` | Сверить все обязательные positive/negative IDs M0-R6 с принятыми результатами; результат и эффекты совпадают с reference. | M4.01–15 | К+Н |
| `M4.16.r02` | Выполнить общий exit gate и записать акт с границами arbitrary JS/owned processes; результат и эффекты совпадают с reference. | M4.01–15 | К+Н |

## M0.29.c: выбор доказательств для каждого вопроса

| ID | Результат и критерий приёмки | Зависимости | Эталон Original |
|---|---|---|---|
| `M0.29.r01` | Сопоставить 80 вопросов c с документацией, source, тестами и принятыми результатами; для каждого указать К/Н, источник или конкретный пробел. Согласовать оба briefs на остаток; прежние пять замечаний учитывать только для используемого checker. Бюджет остаётся 9/14. | Существующий v3, review-r1; новых требований не добавлять | К+Н |
| `M0.29.r02` | Закрыть первый действительно непокрытый вопрос минимальным Original-запуском; если запусков не требуется, записать проверяемое обоснование по источникам. Capture adapter только в необходимом объёме. | M0.29.r01; только подтверждённый пробел | К+Н |
| `M0.29.r03` | Принять c по покрытию 21 parameter/65 variants доказательствами К/Н; 80 case IDs имеют источник или принятый нужный запуск. Число новых запусков определяется остатком, не прежним числом 72. | Все вопросы c с достаточными доказательствами; r02 только при наличии пробела | К+Н |
| `M0.29.r-param.<parameter-id>.<variant-id>` | Один оставшийся CLI вариант: контракт и ссылка К/Н связаны с ledger ID; только непокрытый исход/эффект получает запуск. | M0.29.r04; шаблон разворачивается по конечному ledger | К+Н |
| `M0.29.r-profile.<profile-id>.<case-id>` | Один обязательный исход профиля: достаточное доказательство К/Н; при новом запуске сохранены исход/эффекты и cleanup. | M0.29.r05–r06; шаблон разворачивается по исходным case IDs | К+Н |

Каждая следующая строка сохраняет существующий case ID frozen v3. Сначала определить
утверждения К/Н, найти документацию/source/тест и подходящий принятый результат.
Только непокрытые вопросы получают новый запуск с указанной причиной. Прежняя
execute mask остаётся историческим артефактом, новая таблица решений хранится отдельно.
Setup failure не заменяет target-наблюдение; чтение исходников не создаёт runtime PASS.

| ID | Результат и критерий приёмки | Зависимости | Эталон Original |
|---|---|---|---|
| `M0.29.c.auth-login-connection-omitted` | `auth-login-connection-omitted`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-login-connection-standalone` | `auth-login-connection-standalone`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-login-connection-explicit-false` | `auth-login-connection-explicit-false`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-login-connection-negated` | `auth-login-connection-negated`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-login-connection-empty-server` | `auth-login-connection-empty-server`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-login-connection-missing-server` | `auth-login-connection-missing-server`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-login-connection-conflict` | `auth-login-connection-conflict`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-login-connection-pre-command` | `auth-login-connection-pre-command`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-login-connection-refused` | `auth-login-connection-refused`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-login-connection-unauthorized` | `auth-login-connection-unauthorized`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-logout-connection-omitted` | `auth-logout-connection-omitted`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-logout-connection-standalone` | `auth-logout-connection-standalone`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-logout-connection-explicit-false` | `auth-logout-connection-explicit-false`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-logout-connection-negated` | `auth-logout-connection-negated`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-logout-connection-empty-server` | `auth-logout-connection-empty-server`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-logout-connection-missing-server` | `auth-logout-connection-missing-server`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-logout-connection-conflict` | `auth-logout-connection-conflict`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-logout-connection-pre-command` | `auth-logout-connection-pre-command`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-logout-connection-refused` | `auth-logout-connection-refused`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-logout-connection-unauthorized` | `auth-logout-connection-unauthorized`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-switch-connection-omitted` | `auth-switch-connection-omitted`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-switch-connection-standalone` | `auth-switch-connection-standalone`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-switch-connection-explicit-false` | `auth-switch-connection-explicit-false`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-switch-connection-negated` | `auth-switch-connection-negated`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-switch-connection-empty-server` | `auth-switch-connection-empty-server`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-switch-connection-missing-server` | `auth-switch-connection-missing-server`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-switch-connection-conflict` | `auth-switch-connection-conflict`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-switch-connection-pre-command` | `auth-switch-connection-pre-command`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-switch-connection-refused` | `auth-switch-connection-refused`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-switch-connection-unauthorized` | `auth-switch-connection-unauthorized`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-login-target-omitted` | `auth-login-target-omitted`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-login-target-empty` | `auth-login-target-empty`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-login-method-omitted` | `auth-login-method-omitted`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-login-method-empty` | `auth-login-method-empty`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-login-method-missing` | `auth-login-method-missing`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-login-answer-empty` | `auth-login-answer-empty`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-login-answer-missing` | `auth-login-answer-missing`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-login-answer-100` | `auth-login-answer-100`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-login-answer-101` | `auth-login-answer-101`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-logout-target-omitted` | `auth-logout-target-omitted`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-logout-target-empty` | `auth-logout-target-empty`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-logout-credential-omitted` | `auth-logout-credential-omitted`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-logout-credential-empty` | `auth-logout-credential-empty`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-switch-target-omitted` | `auth-switch-target-omitted`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-switch-target-empty` | `auth-switch-target-empty`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-switch-credential-omitted` | `auth-switch-credential-omitted`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.auth-switch-credential-empty` | `auth-switch-credential-empty`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-name-omitted` | `mcp-add-name-omitted`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-name-empty` | `mcp-add-name-empty`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-command-zero-remote` | `mcp-add-command-zero-remote`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-command-zero` | `mcp-add-command-zero`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-command-one` | `mcp-add-command-one`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-command-many` | `mcp-add-command-many`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-command-empty` | `mcp-add-command-empty`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-url-empty` | `mcp-add-url-empty`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-url-missing` | `mcp-add-url-missing`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-url-invalid` | `mcp-add-url-invalid`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-header-single` | `mcp-add-header-single`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-header-repeated` | `mcp-add-header-repeated`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-header-malformed` | `mcp-add-header-malformed`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-header-empty` | `mcp-add-header-empty`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-header-missing` | `mcp-add-header-missing`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-env-single` | `mcp-add-env-single`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-env-repeated` | `mcp-add-env-repeated`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-env-malformed` | `mcp-add-env-malformed`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-env-empty` | `mcp-add-env-empty`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-env-missing` | `mcp-add-env-missing`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-global-true` | `mcp-add-global-true`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-global-false` | `mcp-add-global-false`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-add-global-negated` | `mcp-add-global-negated`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-auth-name-empty` | `mcp-auth-name-empty`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |
| `M0.29.c.mcp-logout-name-empty` | `mcp-logout-name-empty`: установить ожидаемое поведение и источник К/Н; запускать только оставшийся недоказанный исход/эффект. | M0.29.r01; при новом запуске — reset recipe и проверка применимости v3 | К+Н |

## Правила развёртывания семейств

Строки, содержащие «per», «каждый», «один protocol/provider/operation», являются
шаблонами, а не одним огромным исполняемым пунктом. Конкретный ID:
`<ID-строки>.<inventory-id>.<case-id>`. В каждом — только один исход/вариант.
Это относится к M0.30–38, M0.43, M0.49–50, M0.53–56, M0.61–64, M3.12.r03,
M4.01.r03 и M4.07.r02. Протокол, операция, платформа, provider и case берутся
из указанного inventory; неизвестный inventory сначала получает конечный список.
Крупные reconciliation M0.37/M0.64 разворачиваются по одному capability/claim ID;
итоговая сверка проверяет полноту, не заменяя тысячи отдельных связей.

Составной пункт с независимыми исходами (например allow/deny или timeout/cancel)
разворачивается по каждому исходу отдельной строкой `<ID>.<outcome>` до исполнения.
Последовательность setup→target→readback одного исхода не дробится искусственно.
M3.14 проверяет Session/Instructions revert на своём публичном fixture; зависимость
от реализации filesystem revert M4.14 не вводится, чтобы не создать цикл этапов.

Колонка «Эталон Original»: [К — контракт по источникам, Н — подходящее фактическое наблюдение, К+Н — смешанные утверждения](rust-original-evidence-policy.md). Во всех случаях сначала используются существующие доказательства; новый запуск Original нужен только для остатка. Проверки реального Rust, совместимости неизменённых плагинов/клиентов, данных и платформ сохраняются.
