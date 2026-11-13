# Атомарный реестр задач M5–M8 и будущих возможностей

Это дополнение к [исполняемому плану](rust-migration-tasks.md), оно не меняет статусы и критерии родителей. Текущая очерёдность: весь M0 → M2 → M3 → M4; M5–M8 идут после зависимостей. Уже принятые результаты сохраняются. Каждый ID ниже — отдельный результат с отдельной приёмкой. Реализация, проверка по установленному эталону исходного OpenCode, ревью и акт входят в приёмку этого результата, не заводятся повторными общими задачами.

Для неизвестных семейств сначала создаётся конечный manifest из указанного принятого M0 inventory. После утверждения manifest создаётся одна строка на каждый точный inventory ID: `M5.03.r.<protocol-id>.<case-id>` и аналогично ниже. `protocol-id`/`case-id` — стабильные ключи, закреплённые в manifest; удаление или добавление ID не переименовывает существующие задачи. Приёмка manifest означает только готовый перечень, не закрытие поведения. У каждого конкретного листа проверяется один обозначенный outcome на неизменённом fixture.

| ID | Результат | Критерий приёмки | Зависимость | Эталон Original |
|---|---|---|---|---|
| `M5.01.r01` | Merge provider config/defaults | Значения и приоритет источников равны M0.32 reference | M0.32 | К+Н |
| `M5.01.r02` | Каталог provider/model metadata | Один запрос каталога возвращает те же записи/поля | M5.01.r01, M0.32 | К+Н |
| `M5.01.r03` | Выбор настроенной модели | Та же модель/provider разрешены и выбраны | M5.01.r01–02 | К+Н |
| `M5.01.r04` | Ошибка неизвестной модели/provider | Тот же public error/status, побочные изменения отсутствуют | M5.01.r01–03 | К+Н |
| `M5.02.r01` | Login hook success | Контрактный login завершает тот же переход состояния | M0.32, M4 policy | К+Н |
| `M5.02.r02` | Token read/write | Значение доступно нужному запросу; секрет не попадает в public output | M5.02.r01 | К+Н |
| `M5.02.r03` | Refresh success | Истёкший token обновляется как reference | M5.02.r02 | К+Н |
| `M5.02.r04` | Refresh refusal/expiry | Ошибка и состояние совпадают; secret redacted | M5.02.r02 | К+Н |
| `M5.02.r05` | Logout/revocation | Повторный read подтверждает удаление/отзыв | M5.02.r02 | К+Н |
| `M5.03.r000` | Manifest native protocol IDs и требуемых capabilities | Зафиксирован полный M0.33 перечень protocol ID × text/tools/usage/cache/reasoning/continuation/errors; каждый атом снабжён source case ID | M0.33 | К+Н |
| `M5.03.r.<protocol-id>.text` | Text request/stream для указанного протокола | Все назначенные text cases совпали с reference | M5.03.r000, M2 adapter (если тот же protocol) | К+Н |
| `M5.03.r.<protocol-id>.tools` | Tool call/results для указанного протокола | Аргументы, вызов и ответ совпали | M5.03.r000 | К+Н |
| `M5.03.r.<protocol-id>.usage-cache` | Usage/cache поля | Поля, единицы и пропуски совпали | M5.03.r000 | К+Н |
| `M5.03.r.<protocol-id>.reasoning-continuation` | Reasoning и continuation | Границы/порядок продолжения совпали | M5.03.r000 | К+Н |
| `M5.03.r.<protocol-id>.errors` | Ошибки/interrupt | Каждый объявленный case даёт ожидаемую ошибку без зависшего stream | M5.03.r000 | К+Н |
| `M5.04.r000` | Manifest JS AI SDK provider IDs × model/stream/abort/resource/errors | Источники — M0.33 и реально поддерживаемые SDK; versions pinned | M0.33 | К+Н |
| `M5.04.r.<sdk-id>.models` | Один SDK provider: model listing/selection | Совместимые данные и errors | M5.04.r000, M5.01 | К+Н |
| `M5.04.r.<sdk-id>.stream` | Один SDK provider: stream frames | Порядок, content и terminal frame совпадают | M5.04.r000 | К+Н |
| `M5.04.r.<sdk-id>.abort` | Один SDK provider: abort | Cancel завершает stream/ресурсы с ожидаемым исходом | M5.04.r000 | К+Н |
| `M5.04.r.<sdk-id>.resources` | Один SDK provider: resource lifecycle | Ресурсы создаются/освобождаются как reference | M5.04.r000 | К+Н |
| `M5.04.r.<sdk-id>.errors` | Один SDK provider: errors | Provider error переводится в совместимую явную ошибку | M5.04.r000 | К+Н |
| `M5.05.r000` | Manifest каждого inline media route из M0.34 | Заморожены route/model/body/result/error case IDs | M0.34 | К+Н |
| `M5.05.r.<route-id>.body-result` | Inline request/response одного route | Body/result точны для каждого закреплённого model case | M5.05.r000 | К+Н |
| `M5.05.r.<route-id>.errors` | Inline ошибки одного route | Model-specific и transport failures совпали | M5.05.r000 | К+Н |
| `M5.06.r000` | Manifest streaming media routes | Есть конечные cases framing/decoder/end/cancel/error | M0.34 | К+Н |
| `M5.06.r.<route-id>.frames` | Framing/decoder одного route | Каждый frame декодируется в ожидаемый порядок/значение | M5.06.r000 | К+Н |
| `M5.06.r.<route-id>.termination` | Natural end и truncation | Завершение/неполный поток различаются как reference | M5.06.r000 | К+Н |
| `M5.06.r.<route-id>.cancel` | Cancel одного stream route | Cancel останавливает источник и освобождает ресурсы | M5.06.r000, M4 | К+Н |
| `M5.06.r.<route-id>.errors` | Stream errors одного route | Ошибка видна потребителю, stream закрыт | M5.06.r000 | К+Н |
| `M5.07.r000` | Manifest queued media routes и состояния | M0.34 submit/poll/resume/cancel/terminal error cases перечислены | M0.34 | К+Н |
| `M5.07.r.<route-id>.submit` | Submit одного route | Request и возвращённый job ID/state совпали | M5.07.r000 | К+Н |
| `M5.07.r.<route-id>.poll-resume` | Poll/resume одного route | Промежуточные и terminal states совпали | M5.07.r000 | К+Н |
| `M5.07.r.<route-id>.cancel-error` | Cancel/error одного route | Cancel/final error останавливают дальнейшую работу | M5.07.r000, M4 | К+Н |
| `M5.08.r01` | Package plugin source | Установка/загрузка по pinned package fixture успешна | M0.53–56 | К+Н |
| `M5.08.r02` | Local plugin source | Локальный plugin загружается из того же пути/версии | M0.53–56 | К+Н |
| `M5.08.r03` | Git source/ref | Зафиксированный ref разрешается в тот же plugin | M0.53–56 | К+Н |
| `M5.08.r04` | Dependency resolution | Lock/dependency graph и import результат совпали | M5.08.r01–03 | К+Н |
| `M5.08.r05` | Options defaults/validation | Один valid и каждый declared invalid option дают ожидаемый результат | M5.08.r01–03 | К+Н |
| `M5.08.r06` | Source/dependency failures | Отказ одного источника не оставляет частично зарегистрированный plugin | M5.08.r01–05 | К+Н |
| `M5.09.r000` | Manifest Promise domain/method IDs из M0.53 | Каждая пара domain/method и transform/hook/error cases имеет stable ID | M0.53 | К+Н |
| `M5.09.r.<domain>.<method>.transform-order` | Одно Promise method с hooks/transforms | Значение и порядок совпали с unchanged plugin | M5.09.r000 | К+Н |
| `M5.09.r.<domain>.<method>.error` | Ошибка одного Promise method | Та же ошибка/cleanup на fixture | M5.09.r000 | К+Н |
| `M5.10.r000` | Manifest Effect domain/method/scope IDs | Все M0.53 cases и finalizer expectations записаны | M0.53 | К+Н |
| `M5.10.r.<domain>.<method>.scope` | Один Effect method normal scope | Результат и закрытие scope совпали | M5.10.r000 | К+Н |
| `M5.10.r.<domain>.<method>.finalizer` | Один Effect method interrupted/error scope | Finalizer вызван ровно согласно baseline | M5.10.r000 | К+Н |
| `M5.11.r01` | Plugin source/open | Открытие публикует те же регистрации | M5.08 | К+Н |
| `M5.11.r02` | Reload/replacement | Новая версия активна, прежняя registration закрыта | M5.11.r01 | К+Н |
| `M5.11.r03` | Dispose | Registrations/process/resources освобождены | M5.11.r01 | К+Н |
| `M5.11.r04` | Failed registration rollback | Частичная регистрация отсутствует после отказа | M5.11.r01 | К+Н |
| `M5.12.r01` | Storage read/write через RPC | Значения видны plugin, host не открывает product DB | M3 durable state, M1 bridge | К+Н |
| `M5.12.r02` | Storage scan/revision | Порядок/ревизии совпали | M5.12.r01 | К+Н |
| `M5.12.r03` | Storage restart readback | Записанное переживает restart | M5.12.r01 | К+Н |
| `M5.12.r04` | Unauthorized/direct DB access | Запрещённый доступ отклонён и не меняет state | M5.12.r01, M4 | К+Н |
| `M5.13.r01` | RPC callback correlation | Один callback получает свой correlation/result | M1 bridge | К+Н |
| `M5.13.r02` | Callback cancellation | Отмена видна обоим концам и освобождает ожидание | M5.13.r01 | К+Н |
| `M5.13.r03` | RPC error propagation | Типизированная ошибка проходит round trip | M5.13.r01 | К+Н |
| `M5.13.r04` | Reentrant SDK callback | Обратный вызов при pending RPC завершается в deadline без deadlock | M5.13.r01, M3 | К+Н |
| `M5.14.r000` | Manifest M0.54 unchanged legacy plugin fixtures × legacy entrypoint | Все entrypoint IDs и fixture hashes закреплены | M0.54 | К+Н |
| `M5.14.r.<fixture-id>.entrypoint` | Один fixture: legacy entrypoint | Plugin загружается без изменения его файлов | M5.14.r000 | К+Н |
| `M5.14.r.<fixture-id>.hooks-options` | Один fixture: hooks/options callbacks | Результат и hook order совпали | M5.14.r000 | К+Н |
| `M5.14.r.<fixture-id>.tools-bunshell` | Один fixture: tools/BunShell | Tool calls и process output совпали, cleanup подтверждён | M5.14.r000, M4 | К+Н |
| `M5.14.r.<fixture-id>.auth-sdk` | Один fixture: auth и SDK callbacks | Callback/result/error совместимы | M5.14.r000 | К+Н |
| `M5.15.r000` | Manifest baseline MCP transport IDs | Все transport IDs из M0.31/.34 pinned | M0.31, M0.34 | К+Н |
| `M5.15.r.<transport-id>.connect-list` | Один transport connect/list | Список и lifecycle совпали | M5.15.r000, M4 | К+Н |
| `M5.15.r.<transport-id>.call` | Один transport tool call | Args/result/error совпали | M5.15.r000, M4 | К+Н |
| `M5.15.r.<transport-id>.cancel-disconnect` | Один transport cancellation/disconnect | Process/socket закрыт в deadline | M5.15.r000, M4 | К+Н |
| `M5.16.r01` | MCP auth success | Controlled provider выдаёт то же credential state | M5.15, M4 | К+Н |
| `M5.16.r02` | MCP refresh success/failure | Обе ветки имеют reference outcome | M5.16.r01 | К+Н |
| `M5.16.r03` | MCP logout/persistence | Logout удаляет credential после restart | M5.16.r01 | К+Н |
| `M5.16.r04` | MCP reconnect | Reconnect после потери соединения без дублированной регистрации | M5.15, M5.16.r01 | К+Н |
| `M5.16.r05` | MCP refused auth | Controlled refusal redacted, state preserved | M5.16.r01, M4 | К+Н |
| `M5.17.r01` | Skills/commands discovery/precedence | Найден тот же набор и порядок источников | M0.56 | К+Н |
| `M5.17.r02` | Parameters | Valid/invalid invocation даёт те же validation outcomes | M5.17.r01 | К+Н |
| `M5.17.r03` | Rendering | Rendered instruction/command text совпадает | M5.17.r01 | К+Н |
| `M5.17.r04` | Invocation | Один command вызывает ожидаемый operation/result | M5.17.r02–03, M4 | К+Н |
| `M5.17.r05` | Errors/priority | Conflict и failure дают ожидаемые выбор/ошибку | M5.17.r01 | К+Н |
| `M5.18.r01` | Git worktree create/select | Создана ожидаемая ветка/worktree на отдельном fixture | M0.55, M4 | К+Н |
| `M5.18.r02` | Git diff | Diff совпадает с внесёнными изменениями | M5.18.r01 | К+Н |
| `M5.18.r03` | VCS plugin callback | Callback получает правильный repo/ref/diff | M5.18.r01–02 | К+Н |
| `M5.18.r04` | Cleanup | Только принадлежащие задаче процессы/ресурсы закрыты | M5.18.r01, M4 | К+Н |
| `M5.18.r05` | Conflict/failure | Занятая ветка не перезаписывается, исходник сохранён | M5.18.r01 | К+Н |
| `M5.19.r01` | Omitted workspaceID | Сессия остаётся implicit-local | M3 placement | К+Н |
| `M5.19.r02` | Explicit existing placement | Разрешённая Location используется | M3 placement | К+Н |
| `M5.19.r03` | Move | Move переносит state/cleanup как reference | M3 placement | К+Н |
| `M5.19.r04` | Cleanup/failure | Ошибка move не теряет session и удаляет только owned state | M5.19.r03, M4 | К+Н |
| `M5.20.r000` | Manifest websearch/codemode/reference operation IDs из M0.55–56 | Каждый public operation/error case закреплён | M0.55–56 | К+Н |
| `M5.20.r.<operation-id>.success` | Один extension operation | Public result совпал | M5.20.r000, M4 | К+Н |
| `M5.20.r.<operation-id>.failure-policy` | Ошибка/policy одного operation | Ошибка и deny behavior совпали | M5.20.r000, M4 | К+Н |
| `M5.21.r01` | `/goal` registration/discovery | Tool/command видно в тех же условиях | M0.59, M3 | К+Н |
| `M5.21.r02` | Goal instructions | Состав/порядок инструкции совпадает | M5.21.r01 | К+Н |
| `M5.21.r03` | Goal complete | Complete state/output совпадают | M5.21.r01–02 | К+Н |
| `M5.21.r04` | Goal blocked/error | Blocked/error состояние фиксируется корректно | M5.21.r01–02 | К+Н |
| `M5.22.r01` | Сверка всех V2 M5 IDs | Manifest не содержит незакрытых обязательных V2 cases | M5.01–21 | К |
| `M5.22.r02` | Сверка legacy IDs и реально доступных plugins | Каждый unchanged fixture принят; отсутствующее обязательное evidence явно открыто | M5.22.r01 | К |
| `M5.22.r03` | Итоговый M5 candidate review | Один candidate проходит все обязательные domain cases | M5.22.r01–02 | К |

## M6 — API, CLI и потребители

Для finite M0.38–42 route, method, request variant, outcome, platform/client tuples сначала фиксируются в parent inventory. Каждый отдельный tuple получает самостоятельную строку стабильного вида `M6.<parent>.r.<route-id>.<method>.<outcome>`; нельзя считать общий маршрут принятым по одному методу. При изменении Protocol/Server HttpApi запускается штатный `bun run generate` в `packages/client`; generated files вручную не редактируются.

| ID | Результат | Критерий приёмки | Зависимость | Эталон Original |
|---|---|---|---|---|
| `M6.01.r000` | Inventory HTTP routes × method × success/error/default/OpenAPI cases M0.38 | Каждая route/method/outcome имеет stable key | M0.38 | К+Н |
| `M6.01.r.<route>.<method>.<outcome>` | Один HTTP tuple | Status/body/headers/error/OpenAPI tuple совпадает с baseline; при protocol change client generated штатной командой | M6.01.r000 | К+Н |
| `M6.02.r000` | Inventory auth × CORS × Location route matrix | Конечные allowed/denied/preflight/location combinations перечислены | M0.38 | К+Н |
| `M6.02.r.<case-id>` | Один access/routing outcome | Существующий клиент получает ожидаемый status/route; denied request не меняет state | M6.02.r000 | К+Н |
| `M6.03.r01` | SSE cursor/order | Replay и live последовательность соответствует M0.39 | M0.39 | К+Н |
| `M6.03.r02` | SSE framing | Каждый frame кодируется/декодируется в ожидаемый event | M0.39 | К+Н |
| `M6.03.r03` | Reconnect | Reconnect продолжает правильный cursor | M6.03.r01–02 | К+Н |
| `M6.03.r04` | Backpressure | Медленный reader не теряет/переупорядочивает события | M6.03.r02 | К+Н |
| `M6.03.r05` | Cancel/disconnect | Ресурс закрывается, retry не скрывает отказ | M6.03.r03–04 | К+Н |
| `M6.04.r01` | WS handshake/correlation | Existing client maps response to request | M0.40 | К+Н |
| `M6.04.r02` | Pending request disconnect | Pending callers receive expected error | M6.04.r01 | К+Н |
| `M6.04.r03` | WS cancel | Cancel stops operation, connection remains valid when expected | M6.04.r01 | К+Н |
| `M6.04.r04` | Reconnect/errors | Reconnect/error outcomes match baseline | M0.40 | К+Н |
| `M6.05.r01` | Form render/schema | Existing form consumer sees same schema | M0.41, M4.07 | К+Н |
| `M6.05.r02` | Submit/validation | Valid/invalid submissions match | M6.05.r01 | К+Н |
| `M6.05.r03` | Cancel/permissions | Cancel and denied submit match M4 policy | M6.05.r01, M4 | К+Н |
| `M6.06.r01` | PTY create/read/write | Bytes and ordering match M0.42 | M0.42 | К+Н |
| `M6.06.r02` | Resize | Terminal size event visible | M6.06.r01 | К+Н |
| `M6.06.r03` | Exit/signal | Exit status/signal delivered exactly once | M6.06.r01 | К+Н |
| `M6.06.r04` | Cleanup/error | Owned process/PTY ends on failure | M6.06.r01, M4 | К+Н |
| `M6.07.r01` | Attach/detach | Session reconnects to same terminal | M0.42 | К+Н |
| `M6.07.r02` | Reconnect | Stream resumes with correct output boundary | M6.07.r01 | К+Н |
| `M6.07.r03` | Server restart | Declared persistence/termination behavior matches baseline | M6.07.r01 | К+Н |
| `M6.07.r04` | Retention/exit | Retention and terminal exit are exact | M6.07.r01 | К+Н |
| `M6.08.r01` | LSP startup/shutdown | Server lifecycle and owned children verified | Public LSP interface | К+Н |
| `M6.08.r02` | Diagnostics | Known fixture produces same diagnostics/order | M6.08.r01 | К+Н |
| `M6.08.r03` | Request response | Each pinned request returns same result | M6.08.r01 | К+Н |
| `M6.08.r04` | Cancel/errors | Cancellation and failure release resources | M6.08.r01, M4 | К+Н |
| `M6.09.r01` | Watch subscription/change | Create/change events match | Public watcher API | К+Н |
| `M6.09.r02` | Delete/rename | Exact event pair/order | M6.09.r01 | К+Н |
| `M6.09.r03` | Unsubscribe/cleanup | No events/resources after close | M6.09.r01 | К+Н |
| `M6.10.r01` | ACP handshake | Existing client negotiates same capabilities | M0.16 | К+Н |
| `M6.10.r02` | Session/prompt | Session and prompt outcome match | M6.10.r01 | К+Н |
| `M6.10.r03` | Cancel/errors | Cancellation/error surfaced, resources closed | M6.10.r01 | К+Н |
| `M6.11.r01` | Election/discovery | One elected service and correct endpoint | Service reference | К+Н |
| `M6.11.r02` | Credentials/channel | Client authenticates on selected channel | M6.11.r01 | К+Н |
| `M6.11.r03` | Update/replacement | Version replacement has same warning/preservation | M6.11.r01 | К+Н |
| `M6.11.r04` | Stop/failure | Service stops and owned generation exits | M6.11.r01, M4 | К+Н |
| `M6.12.r.<inventory-id>` | One remaining CLI command/flag/env/default tuple from M0.02–30 | Exact output/exit/state and Rust TUI launch where applicable match reference | M0.02–30; inventory key fixed before leaf | К+Н |
| `M6.12.r.RUN09.success` | JSON successful completion | Each successful JSON branch emits required step_start/text/step_finish | Existing RUN09 contract | К+Н |
| `M6.12.r.RUN09.provider-error` | JSON provider failure | step_start/error; source defect not copied | RUN09 | К+Н |
| `M6.12.r.MODELS06` | Configured standalone model catalog | Full sorted catalog after init without private endpoint discovery | MODELS06 | К+Н |
| `M6.13.r01` | Solid app start/session | Existing web app uses Rust server and sees same session | M0.43 | К+Н |
| `M6.13.r02` | Web stream | Stream renders expected events | M6.13.r01 | К+Н |
| `M6.13.r03` | Web forms | Submit/validation behavior matches | M6.13.r01, M4.07 | К+Н |
| `M6.13.r04` | Web terminal | Terminal input/output/exit matches | M6.13.r01, M6.06 | К+Н |
| `M6.14.r01` | Production TUI start/session | Existing TUI connects to Rust service | M0.03, M3 | К+Н |
| `M6.14.r02` | Render/actions | Production component output/action matches | M6.14.r01 | К+Н |
| `M6.14.r03` | Reconnect/dispose | State and resources close correctly | M6.14.r01 | К+Н |
| `M6.14.r.<plugin-id>` | One unchanged TUI plugin | Plugin works without source modification | M6.14.r01, M5 | К+Н |
| `M6.15.r01` | Electron startup/server lifecycle | Existing desktop starts/stops correct server | Existing app baseline | К+Н |
| `M6.15.r02` | Session/terminal | Desktop session and terminal behave as baseline | M6.15.r01, M6.06 | К+Н |
| `M6.15.r03` | Update integration | Update completion/failure preserves working app | M6.15.r01, M8.05 | К+Н |
| `M6.16.r.<method-id>.promise` | One Promise client SDK method | Public result/error matches V2 corpus | V2 route inventory, M1 | К+Н |
| `M6.16.r.<method-id>.effect` | One Effect client SDK method | Result/error/scope matches V2 corpus | V2 route inventory, M1 | К+Н |
| `M6.16.r.DEPENDENCY-BOUNDARY` | Client package dependency graph | No runtime edge from Client to Core/Server | Dependency rule | К+Н |
| `M6.17.r01` | Embedded router | Existing host invokes same routes in process | M1 bridge | К+Н |
| `M6.17.r02` | Embedded callbacks | Callback/reentry/error return correctly | M6.17.r01 | К+Н |
| `M6.17.r03` | Plugin registration | Host registers/disposes same plugin interface | M5 | К+Н |
| `M6.17.r04` | asyncDispose | Shutdown awaits all owned tasks/resources | M6.17.r01–03 | К+Н |
| `M6.17.r05` | Native bridge | Selected bridge passes same-process integration without HTTP detour | M6.17.r01 | К+Н |
| `M6.18.r01` | Workerd artifact | Prepared artifact builds for Workerd | M0.36, M6.16 | К+Н |
| `M6.18.r.<entrypoint-id>` | One existing Workerd entrypoint | Entry executes without local Bun subprocess | M6.18.r01 | К+Н |
| `M6.18.r.API-BOUNDARY` | Runtime unsupported API failures | Unsupported runtime behavior is explicit and bounded | M6.18.r01 | К+Н |
| `M6.19.r.<legacy-call-id>.success` | One legacy client call | Response matches legacy corpus | M0.35 | К+Н |
| `M6.19.r.<legacy-call-id>.error` | One legacy client failure | Error/status matches; V2 remains unaffected | M0.35 | К+Н |
| `M6.20.r01` | Telegram notification success | Message/content/destination match M0.60 | M0.60, M4 policy | К+Н |
| `M6.20.r02` | Telegram send failure | Retry/error behavior matches and is bounded | M6.20.r01 | К+Н |
| `M6.20.r.<destination-id>` | One destination proxy route | Route uses only that destination’s configured proxy | M6.20.r01, network policy | К+Н |
| `M6.21.r000` | Inventory remaining consumer integration calls | Stable consumer/call IDs from simulation/plugin-browser/util/theme/codemode/console/billing/stats/sites/infra; exclude product rewrites | M0.43+ source inventory | К+Н |
| `M6.21.r.<consumer-id>.<call-id>` | One consumer API call | Caller response/error matches without rewriting consumer product | M6.21.r000 | К+Н |
| `M6.22.r01` | V2/legacy route coverage | Every required method/outcome leaf closed | M6.01–12,19–21 | К |
| `M6.22.r02` | Consumer/SDK coverage | Every consumer method leaf closed | M6.13–18,21 | К |
| `M6.22.r03` | Integrated candidate review | One candidate passes required corpus and review | M6.22.r01–02 | К |

## M7 — пользовательские данные и обратный переход

Реализация после M0-R4; приёмка после M6. Только versioned копии: TS и Rust не пишут одну БД одновременно; recovery-copies работают без provider/tool credentials. Для каждой source schema из M0.49 manifest содержит stable schema ID, таблицы/поля и evidence.

| ID | Результат | Приёмка | Зависимость | Эталон Original |
|---|---|---|---|---|
| `M7.01.r01` | Source schema inventory | Все поддерживаемые версии M0.49 имеют immutable ID и fixture | M0.49 | К+Н |
| `M7.01.r.<schema-id>.mapping` | Mapping одной версии | Каждая таблица/колонка имеет target mapping или явный отказ | M7.01.r01 | К+Н |
| `M7.01.r02` | Version router/manifest | Один и тот же input выдаёт byte-stable migration manifest | Все mappings | К+Н |
| `M7.02.r01` | Stop old writer | Активных писателей нет до backup | M7.01 | К+Н |
| `M7.02.r02` | WAL-consistent backup | Backup проходит integrity check, оригинал hash-неизменен | M7.02.r01 | К+Н |
| `M7.02.r03` | Restore backup copy | Копия восстанавливается без изменения исходника | M7.02.r02 | К+Н |
| `M7.03.r01` | Compatible dry-run | Показывает counts/changes без записи в источник | M7.02 | К+Н |
| `M7.03.r02` | Unknown schema rejection | Нет изменений, ошибка называет версию | M7.03.r01 | К+Н |
| `M7.03.r03` | Corrupt DB rejection | Нет изменений, bounded diagnostic | M7.03.r01 | К+Н |
| `M7.04.r.session` | Sessions/IDs/relations | ID и связи сверены против manifest | M7.03 | К+Н |
| `M7.04.r.messages` | Messages/order | Все сообщения и их порядок совпали | M7.03 | К+Н |
| `M7.04.r.events` | Events/order | Все durable события и порядок совпали | M7.03 | К+Н |
| `M7.04.r.projections` | Confirmed projection state | Folded state совпал с source readback | M7.04.r.session/messages/events | К+Н |
| `M7.05.r.blobs` | Instruction blobs | Bytes/hash совпадают | M7.03 | К+Н |
| `M7.05.r.state` | Instruction state/entries/epochs | Keys, values, chronology совпадают | M7.05.r.blobs | К+Н |
| `M7.05.r.render` | Instruction history rendering | Public render совпадает на fixture | M7.05.r.state | К+Н |
| `M7.06.r.storage` | Plugin durable storage | Values/revisions сохраняются | M7.03, M5.12 | К+Н |
| `M7.06.r.options` | Plugin options | Config values и defaults совпадают | M7.03 | К+Н |
| `M7.06.r.instances` | Instance relations | Все instance references разрешаются | M7.06.r.storage/options | К+Н |
| `M7.07.r.pending` | Pending inbox items | ID/type/payload/delivery mode сохраняются | M7.03, M3 | К+Н |
| `M7.07.r.conflicts` | Conflict/idempotency | Повторные IDs дают прежнюю first-admission семантику | M7.07.r.pending | К+Н |
| `M7.07.r.controls` | Pending controls | Control order/state совпадают | M7.07.r.pending | К+Н |
| `M7.08.r.claims` | Recovery claims | Busy/recovery ownership flags корректны | M7.03, M3 | К+Н |
| `M7.08.r.attempts` | Attempt counts/budgets | Retry accounting не увеличивает allowance ошибочно | M7.08.r.claims | К+Н |
| `M7.08.r.jobs` | Durable jobs/restart | Jobs resume согласно at-least-once contract | M7.08.r.claims/attempts | К+Н |
| `M7.09.r.public-read` | TS/Rust read-only copies | Эквивалентные запросы не меняют данные | M7.04–08 | Н |
| `M7.09.r.manifest` | Dataset-wide verification | Все counts, keys, links и hashes из manifest сверены | M7.09.r.public-read | Н |
| `M7.09.r.failures` | Validation failure report | Повреждённый элемент точно идентифицируется без записи | M7.09.r.manifest | Н |
| `M7.10.r.schema` | Forward export schema | Переносимые поля и формат документированы | M7.09 | К+Н |
| `M7.10.r.complete` | Full export | Export counts/hashes совпали с source manifest | M7.10.r.schema | К+Н |
| `M7.10.r.unsupported` | Unsupported row/error | Неизвестные данные не теряются молча | M7.10.r.schema | К+Н |
| `M7.11.r.mapping` | Reverse TS schema mapping | Каждая новая Rust row отображена или явно rejected | M7.10 | Н |
| `M7.11.r.readback` | TS reads new Rust writes | Все подтверждённые новые записи видны TS | M7.11.r.mapping | Н |
| `M7.11.r.unsupported` | Reverse unsupported writes | Ошибка явная, предыдущие записи сохранены | M7.11.r.mapping | Н |
| `M7.12.r.backup-import` | Backup→dry-run→import | Rehearsal проходит на versioned copy | M7.02–04 | Н |
| `M7.12.r.rust-write` | New writes after import | Записи фиксируются в отдельной Rust-owned copy | M7.12.r.backup-import | Н |
| `M7.12.r.reverse-read` | Reverse export→TS read | TS видит каждую новую запись | M7.11, M7.12.r.rust-write | Н |
| `M7.12.r.rollback` | Rollback with new writes | Возврат не теряет новые записи; replay/merge воспроизводим | M7.12.r.reverse-read | Н |
| `M7.12.r.external-effects` | External side-effect reconciliation | Неопределённые эффекты перечислены и разрешены до rehearsal acceptance | M7.12.r.rollback | Н |
| `M7.13.r.corpus` | Full success corpus | Все migration cases accepted | M7.01–12 | К+Н |
| `M7.13.r.failure` | Failure/rollback corpus | Corruption и rollback cases accepted; новые записи сохранены | M7.13.r.corpus | К+Н |
| `M7.13.r.acceptance` | M7 act | Evidence/review clear на полном dataset manifest | M7.13.r.corpus/failure | К+Н |

## M8 — доставка и переключение

OS/arch берутся из M0.36. Стабильный ключ платформы — `<os>-<arch>` в утверждённом manifest; явно неподдерживаемая комбинация требует принятого обоснования. Добавление платформы не сдвигает старые IDs.

| ID | Результат | Приёмка | Зависимость | Эталон Original |
|---|---|---|---|---|
| `M8.01.r000` | Platform inventory manifest | Все M0.36 OS/arch keyed и имеют runner/runtime target | M0.36 | К+Н |
| `M8.01.r.<os-arch>.build` | Сборка одной платформы | Reproducible artifact/hash | M8.01.r000 | К+Н |
| `M8.01.r.<os-arch>.runtime` | Запуск одной платформы | Runtime checks проходят на target OS/arch | M8.01.r.<os-arch>.build | К+Н |
| `M8.02.r01` | Bun runtime install | Совместимый pinned Bun встроен/устанавливается | M8.01 | К+Н |
| `M8.02.r02` | JS assets packaging | Assets находятся по установленным путям | M8.02.r01 | К+Н |
| `M8.02.r03` | No-checkout launch | Старт без dev repository успешен | M8.02.r01–02 | К+Н |
| `M8.03.r.opentui` | OpenTUI assets | Installed UI launches and renders | M8.02 | К+Н |
| `M8.03.r.electron` | Electron assets | Desktop starts from packaged assets | M8.02 | К+Н |
| `M8.03.r.native` | Native dependencies | Each required addon loads on declared platform | M8.01, M8.02 | К+Н |
| `M8.03.r.retained` | Retained assets | Required compatible assets exist and load | M8.02 | К+Н |
| `M8.04.r.clean-install` | Clean install/path/permissions | Fresh account installs and paths/modes match delivery spec | M8.01–03 | К+Н |
| `M8.04.r.channels` | Channels | Each declared release channel selects expected artifacts | M8.04.r.clean-install | К+Н |
| `M8.04.r.offline-start` | Offline installed start | Starts without dev checkout/network dependency | M8.04.r.clean-install | К+Н |
| `M8.05.r.update` | Binary/host/assets update | All packaged components advance to compatible version | M6.11, M8.04 | К+Н |
| `M8.05.r.schema` | Service/schema compatibility | Existing data upgraded or rejected before destructive action | M7, M8.05.r.update | К+Н |
| `M8.05.r.interrupted` | Interrupted update recovery | Failed update leaves prior working version launchable | M8.05.r.update | К+Н |
| `M8.06.r.service` | Service removal | Owned service/process stopped | M8.04 | К+Н |
| `M8.06.r.artifacts` | Owned artifact removal | Only application-owned files removed | M8.06.r.service | К+Н |
| `M8.06.r.user-data` | User data preservation | Baseline user-data policy honored byte-for-byte where required | M8.06.r.artifacts | К+Н |
| `M8.07.r.artifact-rollback` | Installed artifact rollback | Prior version restored from package | M7, M8.05 | К+Н |
| `M8.07.r.data-rollback` | Data rollback after new Rust writes | New writes survive through reverse/replay; no old-backup data loss | M7.12, M8.07.r.artifact-rollback | К+Н |
| `M8.07.r.repro` | Installed rollback rehearsal | Steps reproduce from installed package | M8.07.r.artifact/data-rollback | К+Н |
| `M8.08.r000` | Performance metric/environment manifest | M0.62 metric IDs, limits, machine/runtime/load conditions frozen before measurement | M0.62 | Н |
| `M8.08.r.<metric-id>` | One performance metric | Repeated comparable measurements satisfy its predeclared limit and store raw summary | M8.08.r000 | Н |
| `M8.08.r.comparison` | Aggregate performance report | Every metric has result; no absent metric implied PASS | All M8.08.r.<metric-id> | Н |
| `M8.09.r.deterministic` | Deterministic suite | Required deterministic checks pass on release candidate | M6/M7, M8.01–08 | К+Н |
| `M8.09.r.plugins` | Plugin suite | Required unchanged plugin cases pass | M5, M8.09.r.deterministic | К+Н |
| `M8.09.r.transport` | Transport suite | HTTP/SSE/RPC/PTY cases pass | M6 | К+Н |
| `M8.09.r.consumer` | Consumer suite | Web/TUI/Desktop/SDK/ACP cases pass | M6 | К+Н |
| `M8.09.r.migration` | Migration suite | Import/export/rollback cases pass | M7 | К+Н |
| `M8.09.r.platform` | Platform suite | Each M8.01 platform job ran, not merely configured | M8.01 | К+Н |
| `M8.09.r.live-smoke` | Live smoke | Bounded installed candidate smoke and evidence recorded | M8.09.r.* suites | К+Н |
| `M8.09.r.proxy-cleanup` | TUI HTTP proxy cleanup exception | M4.07.a cleanup exception resolved and regression passes | M4.07.a, M8.09.r.consumer | К+Н |
| `M8.10.r01` | Install/start docs | Instructions match installed artifact | M8.04 | К+Н |
| `M8.10.r02` | Plugins/runtime docs | Compatibility/runtime behavior documented | M5, M8.02 | К+Н |
| `M8.10.r03` | Migration/rollback docs | Steps verified against M7/M8.07 rehearsal | M7, M8.07 | К+Н |
| `M8.10.r04` | Limits/diagnostics docs | Known limits and troubleshooting reflect tested behavior | M8.09 | К+Н |
| `M8.11.r.criteria` | Canary manifest | Success/stop/rollback criteria approved before rollout | M6–8.10 | К+Н |
| `M8.11.r.rollout` | Limited canary | Only manifest-selected cohort runs and signals recorded | M8.11.r.criteria | К+Н |
| `M8.11.r.rollback` | Canary stop/rollback | Stop threshold triggers tested restore path | M8.11.r.rollout, M8.07 | К+Н |
| `M8.12.r.gates` | M0–M7 and M8.01–11 gate check | Every parent evidence pointer accepted on same candidate | M0–M8.11 | К+Н |
| `M8.12.r.default` | Rust default switch | Default launches Rust and existing consumer smoke works | M8.12.r.gates | К+Н |
| `M8.12.r.rollback` | Switch rollback confirmation | Previous working path restored with new data reconciled | M8.12.r.default, M7 | К+Н |
| `M8.12.r.act` | M8 acceptance act | Switch and rollback evidence/review accepted | M8.12.r.rollback | К+Н |
| `M8.13.r.inventory` | Replaced TS backend path inventory | Each path classified retained/delete with consumer/dependency evidence | M8.12 | К+Н |
| `M8.13.r.delete` | Remove replaced backend paths | Only approved replaced paths removed; UI/Bun/compatibility retained | M8.13.r.inventory | К+Н |
| `M8.13.r.regression` | Post-removal regression | Required suites pass on deletion candidate | M8.13.r.delete | К+Н |

## Отдельные будущие возможности после миграции

Не являются критериями M0–M8. Источники: [межсессионная координация](agent-collaboration.md), [Git workspaces](subagent-git-workspaces.md), а блок Air описан в первом документе.

| ID | Результат | Приёмка | Зависимость | Эталон Original |
|---|---|---|---|---|
| `AC.01` | Existing subagent call без мастера | Старый сценарий запускает одного child и возвращает прежний результат | Rust migration accepted | К+Н |
| `AC.02` | Создание поручения с собственным ID и полями | ID поручения отдельно от ID child; сохраняются owner/receiver/description/profile/dependencies/state/result | AC.01 | К+Н |
| `AC.03` | Повторная доставка поручения | Один task ID создаёт максимум одного child | AC.02 | К+Н |
| `AC.04` | Независимое новое поручение | Новый task ID создаёт новый child | AC.02 | К+Н |
| `AC.05` | Уточнение существующего поручения | Ответ/контекст продолжает существующий child | AC.02 | К+Н |
| `AC.06` | Dependency scheduling | Неисполненная dependency ждёт; failed/cancelled блокирует до решения автора | AC.02 | К+Н |
| `AC.07` | Parallelism limit | Лишние tasks остаются queued у receiver, чужие sessions не забирают их | AC.06 | К+Н |
| `AC.08` | Task state machine | Queued/running/completed/error/cancelled переходы проверены отдельно | AC.02 | К+Н |
| `AC.09` | Result attribution | Только завершение назначенного child завершает task и доставляет результат poster | AC.02 | К+Н |
| `AC.10` | Cancel task | Отмена поручения прерывает связанный child | AC.09 | К+Н |
| `AC.11` | Cancel result wait | Ожидание прекращается, поручение/child продолжаются | AC.09 | К+Н |
| `AC.12` | Координатор по умолчанию | Выбран профиль; подпоручение и зависимости созданы по одному решению координатора | AC.02 | К+Н |
| `AC.12.role` | Выбор по роли | Роль однозначно сопоставлена настроенному профилю | AC.02 | К+Н |
| `AC.12.capabilities` | Выбор по роли и возможностям | Требования выбирают профиль; неоднозначность приводит к уточнению | AC.12.role | К+Н |
| `AC.13` | Durable inter-session messages/access | Sender/receiver/task identity persists; authorization enforced by server; replay does not duplicate message | AC.02 | К+Н |
| `AC.14` | Autowake through inbox, no second drain | Authorized new message wakes address session via durable inbox; busy session processes at safe boundary and no concurrent second execution drain appears | AC.13, M3 inbox | К+Н |
| `AC.15` | Receipts do not wake model | Delivery receipt updates task state without an inbox item/model execution | AC.14 | К+Н |
| `AC.16` | Interruptible event wait | Wait has timeout/cancel; incoming question can be answered then wait resumes | AC.09 | К+Н |
| `AC.17` | Profile/model/permission/depth policy | Every delegated launch revalidates access and nesting bound | AC.12, M4 | К+Н |
| `AC.18` | Loop prevention across relayed tasks | Forwarded task cannot bypass delegation constraints | AC.17 | К+Н |
| `AC.19` | Config inheritance/global/project/team/command | Effective source is displayed and precedence matches scope rules | AC.02 | К+Н |
| `AC.20` | Wizard atomic apply | Cancel leaves all config unchanged; apply writes all changes once | AC.19 | К+Н |
| `AC.21` | JSONC/comment preservation | Updating config preserves unrelated values/comments | AC.20 | К+Н |
| `AC.22` | Noninteractive missing-config failure | Clear error returns without waiting for interaction | AC.20 | К+Н |
| `AC.23` | Wizard runs action once | After apply, original command resumes exactly once | AC.20 | К+Н |
| `AC.24` | Restart ambiguity recovery | Restart does not blindly repeat task whose external completion is uncertain | AC.03, AC.13 | К+Н |
| `GW.01` | Resolve target path repository | Existing and not-yet-created target maps to correct Git root | Rust migration accepted | К+Н |
| `GW.02` | Ordinary nested directory/outside Git | Nested folder maps to parent repo; outside Git asks/configures without auto-init | GW.01 | К+Н |
| `GW.03` | Git directory/gitfile/worktree/submodule | Each repository identity class is detected correctly | GW.01 | К+Н |
| `GW.04` | Current working copy/current branch mode | Uses current checkout/ref; writes may alter original working tree by design | GW.01 | К+Н |
| `GW.05` | New branch in same copy | Creates branch from recorded HEAD; files remain in shared checkout, so concurrent writes are not isolated | GW.01 | К+Н |
| `GW.06` | New branch plus separate worktree | Isolated checkout is created at recorded base commit and child runs there | GW.01 | К+Н |
| `GW.07` | Per-repository saved choice | Choice keyed to actual repo identity; another nested repo does not inherit it accidentally | GW.03 | К+Н |
| `GW.08` | First-use wizard | Cancel/noninteractive/parallel first request outcomes match; no file write or branch switch before choice | GW.07 | К+Н |
| `GW.09` | One-time override | Explicit per-task selection does not alter saved default unless user saves it | GW.07 | К+Н |
| `GW.10` | Dirty source checkout | Current-copy mode preserves existing dirty changes; same-copy branch requires explicit user decision; worktree excludes dirty data and reports omission | GW.04–06 | К+Н |
| `GW.11` | Detached HEAD/no first commit | No branch/base is guessed; request explicit decision | GW.04–06 | К+Н |
| `GW.12` | Existing branch/name collision | No ref overwritten; bounded error or user-selected alternate name | GW.05–06 | К+Н |
| `GW.13` | Concurrent task branch safety | Active jobs prevent branch switch in shared copy; separate worktrees may proceed independently | GW.04–06 | К+Н |
| `GW.14` | Multi-repo task | Resolve and record one environment per repo before first write; outer worktree does not imply nested repo copy | GW.01, GW.06 | К+Н |
| `GW.15` | Submodule limitation | Gitlink is not changed automatically; unsupported worktree behavior gives explicit limitation | GW.03 | К+Н |
| `GW.16` | Child location/access | Runtime paths/instructions/access use allocated environment without expanding child authority | GW.06, M3 Location | К+Н |
| `GW.17` | Completion retention | Result/branch/workspace IDs retained; no automatic merge/push/delete | GW.04–06 | К+Н |
| `GW.18` | Retry after crash | Git state compared with stored allocation before retry; no duplicate branch/worktree | GW.17 | К+Н |
| `GW.19` | Workspace integration review | Backend/frontend/test repos run on pinned versions; tests repo changes explicit, never copied implicitly | GW.14 | К+Н |
| `AIR.01` | Shared OpenCode server connection | ACP Air and CLI sessions connect to same server; server identity readback confirms shared endpoint | Rust migration accepted; recheck ACP handler no longer starts private server | К+Н |
| `AIR.02` | Stable ACP session identity | Multiple Air windows reconnect to intended existing session, not silently create unrelated server/session | AIR.01 | К+Н |
| `AIR.03` | ACP access validation | Session/task routing checks identity/authorization for each operation | AIR.02, AC.13 | К+Н |
| `AIR.04` | Task to repository mapping | Root task maps to declared backend/frontend/tests repo by repo identity | AC.02, GW.01 | К+Н |
| `AIR.05` | Single workspace owner | Air-created workspace stays Air-owned; OpenCode-created task workspace stays OpenCode-owned; no duplicate allocation/deletion | GW.06, AIR.04 | К+Н |
| `AIR.06` | Capability validation | Actual Air ACP support for showing child sessions/results/changes is tested; unsupported display documented | AIR.01–02 | К+Н |
| `AIR.07` | Pinned multi-repo integration run | Backend/frontend/tests versions and joint launch command are pinned; no implicit cross-worktree file propagation | AIR.04–05 | К+Н |
| `AIR.08` | Air IDE version matrix | Each supported specific IDE version runs connection/session/result smoke | AIR.01–07 | К+Н |

Правила исполнения, статусов и коммитов: [общая очередь](rust-atomic-plan.md). Если в строке перечислены независимые исходы (success/error, отмена/тайм-аут, несколько режимов), перед исполнением каждый получает строку `<ID>.<outcome>` с отдельной приёмкой. Для платформенных install/update/uninstall/rollback применяется `<ID>.<os-arch>.<case-id>` по M0.36; семейство не закрывается единичным запуском.

Колонка «Эталон Original»: [К — контракт по источникам, Н — подходящее фактическое наблюдение, К+Н — смешанные утверждения](rust-original-evidence-policy.md). Во всех случаях сначала используются существующие доказательства; новый запуск Original нужен только для остатка. Проверки реального Rust, совместимости неизменённых плагинов/клиентов, данных и платформ сохраняются.
