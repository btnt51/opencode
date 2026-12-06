# Epic 4 Context: Сессия продолжает работу после очередей и сбоев

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Обеспечить корректное продолжение сессии при очередях, steering, прерывании, рестарте процесса и compaction. События admission/delivery, история, инструкции, попытки и фоновые jobs должны восстанавливаться согласованно, чтобы пользовательский ввод не терялся и агент продолжал работу с правильным контекстом.

## Stories

- Story 4.1: Durable enqueue опубликован до wake
- Story 4.2: Same Session resume joins active drain
- Story 4.3: Один LLM stream на Physical Attempt и logical Step record
- Story 4.4: Compose built-in/discovery/guidance/entries into request
- Story 4.5: Inbox consume и visible message атомарны
- Story 4.6: resume:false только admit
- Story 4.7: Prompt wakeups coalesce
- Story 4.8: Different Sessions run concurrently
- Story 4.9: Coordinator keyed by Session ID; Location resolved at drain
- Story 4.10: Generic pre-output retry не расходует следующий Step
- Story 4.11: Новое user input сбрасывает allowance
- Story 4.12: Persist blobs/state/hashes; epoch baseline and chronological updates
- Story 4.13: One public producer leaf per M0 NI07 inventory, preserving observed domain
- Story 4.14: Pending user duplicate: first wins
- Story 4.15: Cancel queued item до delivery
- Story 4.16: Batch of steers сбрасывает allowance единожды
- Story 4.17: Interrupt active local ownership chain
- Story 4.18: Runner/model/tool/permissions scoped to Location
- Story 4.19: Reconcile producer inventory and render order
- Story 4.20: Background job durable start/progress/result
- Story 4.21: Durable event contains irreducible fact only
- Story 4.22: Crash immediately before/after admission
- Story 4.23: Delivered duplicate из projection также first wins
- Story 4.24: Synthetic duplicate и cross-session/type conflicts
- Story 4.25: Update queued item до delivery
- Story 4.26: Promote queue↔steer до delivery
- Story 4.27: Reload projected history before continuation
- Story 4.28: Completion/failure/user interrupt release claim
- Story 4.29: Known idle/unowned session is no-op
- Story 4.30: Unknown Session public error
- Story 4.31: Select plugin instance with isolated cache key
- Story 4.32: Unavailable source retains last known value
- Story 4.33: Session move retains epoch and destination updates are chronological
- Story 4.34: Committed revert clears the instruction epoch when the cutoff removes its last observation
- Story 4.35: Fork adopts newest values when history cutoff is earlier
- Story 4.36: Выбор нативного сжатия по возможностям маршрута модели
- Story 4.37: Job cancellation releases owned resources
- Story 4.38: Projection reconstructs derived state
- Story 4.39: Crash before/after delivery
- Story 4.40: Safe boundary steering order
- Story 4.41: Incomplete stream continuation counters
- Story 4.42: Full-context retry ровно один раз после rejection
- Story 4.43: Shutdown/death preserves claim
- Story 4.44: Dispose/cleanup selected instance
- Story 4.45: Only incomplete initial delta is blocked
- Story 4.46: Recovery source produces chronological update
- Story 4.47: Подготовленный запрос передаётся выбранному механизму маршрута
- Story 4.48: Restart recovers job and Session relation
- Story 4.49: Replay cursor/order/reconnect
- Story 4.50: Idle steers priority
- Story 4.51: Compaction priority до move
- Story 4.52: FIFO выдаёт ровно один queued item перед reevaluation
- Story 4.53: Durable checkpoint сохраняет attempts/usage
- Story 4.54: Live owner takeover rejected
- Story 4.55: Сохранение и повторная загрузка окна нативного сжатия
- Story 4.56: Replay ownership separate from execution ownership
- Story 4.57: Crash during safe tool and job
- Story 4.58: Startup обнаруживает claimed top-level Sessions
- Story 4.59: Политика сжатия, usage и публикация checkpoint принадлежат Core
- Story 4.60: Move control conflict/cancel/result
- Story 4.61: Crash around claim acquisition/release
- Story 4.62: Crash during provider/stream continuation
- Story 4.63: Resume сохраняет per-execution attempt limit
- Story 4.64: Completed compaction moves instruction epoch
- Story 4.65: Compaction control conflict/cancel/result
- Story 4.66: Crash/restart host and reconcile duplicate effects/attempt limit
- Story 4.67: Exhausted limit terminalizes; repeat effects explicitly at-least-once
- Story 4.68: Pending control priority and delivery ordering
- Story 4.69: Ограниченное восстановление после переполнения контекста
- Story 4.70: Rejection/interruption paths have bounded terminal state
- Story 4.71: Usage/checkpoint survives rebuild
- Story 4.72: Closure: R3 corpus, Instructions/compaction/controls/jobs, profiles, regression, review and act

## Requirements & Constraints

- Приём запроса durable: enqueue фиксируется до планирования wake; доставка атомарно удаляет inbox item и добавляет видимое сообщение. Повторный ID того же Session/type идемпотентен с first-admission-wins; конфликт между Session или типами завершается ошибкой.
- Очередь и steering сохраняют заданную семантику при изменении/отмене до доставки. В безопасной точке steered compaction имеет приоритет до первого move control; прочие steers идут в порядке enqueue. На idle steers приоритетны; иначе доставляется ровно один queued item перед новой оценкой продолжения.
- Один logical Step — один вызов LLM stream; Physical Attempts, retries, continuation, usage и allowance учитываются устойчиво. Новое user input сбрасывает allowance, пакет steers — один раз.
- Перезапуск восстанавливает claims, историю, instructions/epochs и jobs с ограничением повторных попыток. Завершение, ошибка и пользовательское прерывание освобождают claim; shutdown interruption и смерть процесса сохраняют его для восстановления. Повторные внешние эффекты могут быть at-least-once.
- Replay ownership отделён от ownership исполнения; terminal outcomes для отказов и прерываний ограничены и восстанавливаемы. Нельзя молча подменять UI, Bun/schema authority или security guarantees.

## Technical Decisions

- `SessionExecution` — process-global coordinator по Session ID; локальный Session drain остаётся process-local. Размещение определяется из `SessionStore` и `LocationServiceMap` только при старте drain; передавать ID в layer запрещено.
- `SessionRunner`, разрешение модели, registry инструментов, permissions и файловая Location-scoped. Отсутствующий workspaceID означает implicit-local размещение.
- Admission и execution раздельны: `Session.prompt(...)` публикует `session.inbox.enqueued`, затем запускает advisory wake, кроме `resume:false`; доставка публикует `session.inbox.delivered`. `session_inbox` хранит только ещё не потреблённую работу.
- История является источником восстановления: перед continuation перечитывать projected history. Durable events хранят только новые необратимые факты; вычисляемое состояние восстанавливает projection.
- Write-ahead execution claim служит маркером восстановления, а не distributed ownership/fencing или exactly-once гарантией. Startup восстанавливает claimed Sessions с durable per-execution attempt accounting; Jobs отвечают за recovery представляемых ими дочерних Sessions.
- Один шаг — модельно видимый span одной явной `llm.stream` операции; in-memory tool loop не вводить. Существующие неизменённые плагины и клиенты сохраняют runtime-проверки.
- Сохранять различие между source-derived контрактом и наблюдаемым runtime-эффектом; повторно использовать принятые свидетельства, а новые Original runs выполнять только для конкретного неразрешённого вопроса.

## Cross-Story Dependencies

Эпик зависит от завершённого M2 (Epic 3) и принятых входных gates. Внутренние истории опираются на общий порядок admission → delivery → execution/recovery; инструкции, compaction и controls должны согласовываться с epoch/history projection. Producer inventory и наблюдаемый domain берутся из M0 NI07. Эпик 5 (M4) зависит от M3; его работа с инструментами и сбоями команд предполагает сохранённые здесь семантики Session, interruption и recovery.
