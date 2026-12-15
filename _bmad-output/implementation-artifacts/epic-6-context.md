# Epic 6 Context: Поддерживаемые модели и плагины доступны без переписывания

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

На этапе M5 пользователь должен получить доступ к поддерживаемым провайдерам и моделям, мультимодальным возможностям, MCP, публичным plugin domains и legacy adapters, skills/commands, VCS/worktree и `/goal`, сохраняя совместимость без переписывания существующих плагинов. Это расширяет Rust backend после завершения основного пути сессии и проектных инструментов.

## Stories

- Story 6.1: Merge provider config/defaults
- Story 6.2: Login hook success
- Story 6.3: Manifest native protocol IDs и требуемых capabilities
- Story 6.4: Manifest JS AI SDK provider IDs × model/stream/abort/resource/errors
- Story 6.5: Manifest каждого inline media route из M0.34
- Story 6.6: Manifest streaming media routes
- Story 6.7: Manifest queued media routes и состояния
- Story 6.8: Package plugin source
- Story 6.9: Local plugin source
- Story 6.10: Git source/ref
- Story 6.11: Manifest Promise domain/method IDs из M0.53
- Story 6.12: Manifest Effect domain/method/scope IDs
- Story 6.13: Storage read/write через RPC
- Story 6.14: RPC callback correlation
- Story 6.15: Manifest M0.54 unchanged legacy plugin fixtures × legacy entrypoint
- Story 6.16: Manifest baseline MCP transport IDs
- Story 6.17: Skills/commands discovery/precedence
- Story 6.18: Git worktree create/select
- Story 6.19: Omitted workspaceID
- Story 6.20: Explicit existing placement
- Story 6.21: Move
- Story 6.22: Manifest websearch/codemode/reference operation IDs из M0.55–56
- Story 6.23: `/goal` registration/discovery
- Story 6.24: Каталог provider/model metadata
- Story 6.25: Token read/write
- Story 6.26: Dependency resolution
- Story 6.27: Options defaults/validation
- Story 6.28: Storage scan/revision
- Story 6.29: Storage restart readback
- Story 6.30: Unauthorized/direct DB access
- Story 6.31: Callback cancellation
- Story 6.32: RPC error propagation
- Story 6.33: Reentrant SDK callback
- Story 6.34: MCP auth success
- Story 6.35: Parameters
- Story 6.36: Rendering
- Story 6.37: Errors/priority
- Story 6.38: Git diff
- Story 6.39: Cleanup
- Story 6.40: Conflict/failure
- Story 6.41: Cleanup/failure
- Story 6.42: Goal instructions
- Story 6.43: Выбор настроенной модели
- Story 6.44: Refresh success
- Story 6.45: Refresh refusal/expiry
- Story 6.46: Logout/revocation
- Story 6.47: Source/dependency failures
- Story 6.48: MCP refresh success/failure
- Story 6.49: MCP logout/persistence
- Story 6.50: MCP reconnect
- Story 6.51: MCP refused auth
- Story 6.52: Invocation
- Story 6.53: VCS plugin callback
- Story 6.54: Goal complete
- Story 6.55: Goal blocked/error
- Story 6.56: Ошибка неизвестной модели/provider
- Story 6.57: Plugin source/open
- Story 6.58: Reload/replacement
- Story 6.59: Dispose
- Story 6.60: Failed registration rollback
- Story 6.61: Сверка всех V2 M5 IDs
- Story 6.62: Сверка legacy IDs и реально доступных plugins
- Story 6.63: Итоговый M5 candidate review

## Requirements & Constraints

- Сохранить работу неизменённых Promise/Effect/host/TUI плагинов и старых JS/TS plugin entrypoints; также сохранить provider discovery/auth/refresh/logout, каталог и выбор моделей, LLM streaming/tools/errors/cancellation и inline, streaming и queued media.
- Сохранить MCP connect/list/call/cancel/disconnect и auth/refresh/reconnect, а также публичные операции skills/commands, VCS/worktree/workspace, websearch/codemode/reference и `/goal` complete/blocked.
- Permissions и ограничения networking/resource должны сохранять исходную политику: deny не отменяется allow, а отсутствие обязательной изоляции завершается явным отказом. Плагины должны сохранять cleanup, cancellation, reentry и корректную обработку ошибок.
- Доказательства совместимости должны охватывать неизменённый corpus плагинов; неизвестные inventory значения нельзя подменять предположениями. Общие критерии миграции, evidence и проверки применяются только в относящейся области и не расширяют принятие одного результата на весь этап.

## Technical Decisions

- Rust владеет execution/state; Bun не должен скрывать за собой TS SessionRunner. Плагины и callbacks интегрируются через явные protocol/RPC контракты с correlation, отменой, propagation ошибок и безопасной reentrant работой.
- Для плагинов поддерживаются package, local и Git source/ref, dependency resolution, валидация options и lifecycle replacement/dispose с cleanup и rollback неудачной регистрации.
- MCP и plugin storage проходят через RPC; прямой неавторизованный доступ к DB исключается. MCP transport/auth имеет явные состояния persistence и reconnect.
- Сохранять отдельный Workerd runtime и same-process embedding; не заменять SDK/Workerd скрытым HTTP. Исторически принятые M1 bridge/readiness результаты переиспользуются в пределах их точного scope.

## UX & Interaction Patterns

Пользователь выбирает настроенную модель и видит каталог доступных provider/model metadata. Ошибки неизвестной модели/provider, отказ auth, ошибки и приоритеты плагина должны быть явными; login/refresh/logout и MCP reconnect отражают успешные и отказные исходы. `/goal` сообщает корректный результат complete либо blocked/error; discovery skills/commands сохраняет precedence. Неподдерживаемые обязательные действия явно отклоняются.

## Cross-Story Dependencies

Эпик зависит от M3 и M4; общий порядок миграции также требует завершённых M0 контрактов и принятой M1 compatibility foundation. Provider/auth и каталог опираются на manifest и discovery; media breadth — на зафиксированные route IDs; plugin domains — на Promise/Effect и legacy fixture manifests; MCP операции — на transport IDs и persistence; skills, VCS/workspace и `/goal` требуют своих публичных operation manifests. Lifecycle, callback/RPC и storage истории образуют основу для invocation и завершающих compatibility/candidate reviews. Точные исходные зависимости отдельных историй остаются в stories catalog.
