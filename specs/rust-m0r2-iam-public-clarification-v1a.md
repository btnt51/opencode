# Public clarification v1a — порядок завершения child

IAM01–06 и oracle неизменны. Parent/child handshake не требуется.

Child выполняет по порядку:
1. Дожидается фактического завершения Effect.scoped, сохраняет scopeCloseStartMs
   и scopeCloseEndMs.
2. Сохраняет числовой bound port до остановки receiver, await stop(true),
   фиксирует receiverStoppedAtMs.
3. Выполняет настоящий node:net connect к 127.0.0.1:сохранённый_port, принимает
   только ECONNREFUSED, фиксирует listenerRefusedAtMs.
4. Дожидается записи outcome/captures/cleanup record, затем выходит.

Parent сохраняет childPID, observedExitAtMs, exitCode и reaped; копирует child
record до удаления root. Проверяется порядок scopeEnd≤receiverStop≤listenerRefusal
≤observedExit, scope elapsed≤10s и все status flags. Для межпроцессных timestamps
использовать UTC epoch milliseconds, не смешивать разные monotonic clocks.

TCP timeout, connect success либо другой TCP error — cleanup failure и первый
failed gate. Parent всё равно собирает child и удаляет owned root, сохраняя
primary failure отдельно. Дополнительный IPC roundtrip не нужен.
