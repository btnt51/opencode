# Реализация 6-031 v1.0

Сначала проверить существующий продукт rust/target/seq-refactor-worktree без изменений. При найденном дефекте координатор направит узкую коррекцию в rust/cli/src/ и rust/bridge-host/. Не менять тесты, плагины, задания и журнал.

Прежний сценарий M1c для reload и slow.ts подтверждает только клиентский исход и порядок. Нужна метка обработчика. Неизменённый synthetic-disconnect.ts из M0.40.r04, SHA-256 9df4f49ecc4c2faebebb2f68c956cc7b9d16abc1769deeed1db821bdfa85b46e, при закрытии создаёт файл однократно с флагом wx, поэтому применить instance.dispose. Существующий контракт M1c различает отмену и TIMEOUT.

Н. Наблюдение M0.40.r04 относится к историческому HTTP disconnect на 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. К. Публичный Promise AbortSignal и прерывание Effect проверяются на продуктовом JSONL M1c. Новый запуск Original не нужен. Типизированные ошибки и расширенная проверка повторного входа относятся к 6-032 и 6-033.

## Публичный контракт 6-031 / M5.13.r02 v1.0

**RC01.** Для Promise и Effect выполнить отдельный чистый процесс `BIN bridge --bun BUN --host HOST`. Новые workspace и TMPDIR. Без внешней сети, модели, учётных данных и продуктовой БД. Открыть два явных экземпляра по JSONL. Первое открытие

```json
{"id":"open-target","op":"instance.open","mode":"promise","directory":"ABS_WORKSPACE","plugins":["ABS_CANCELLABLE_FIXTURE"]}
```

Затем открыть контрольный экземпляр с соответствующим неизменённым плагином M1c. У Effect оба mode равны effect. Каждое открытие за 60 с, ответ с тем же id и непустым result.instance. Контрольный rpc.call с rpcID fixture.m1c для Promise и fixture.m1c.effect для Effect, method roundtrip, input {"key":"probe","value":{"phase":"before"}} возвращает {"revision":1,"value":{"phase":"before"}}.

**RC02.** Отправить для Promise

```json
{"id":"held","op":"rpc.call","instance":"TARGET","rpcID":"fixture.rpc.disconnect","method":"hold","input":{"case":"cancel","value":23},"timeoutMs":45000}
```

За 3 с дождаться WORKSPACE/disconnect-started.json с точным {"input":{"case":"cancel","value":23},"signalAborted":false}. До отмены вызов остаётся в ожидании.

У Effect rpcID fixture.rpc.cancel.effect, метод hold и тот же input. Обработчик пишет cancel-effect-started.json со входом, затем ожидает через Effect.never. Его собственный Effect.onInterrupt пишет cancel-effect-terminal.json с {"outcome":"interrupted","input":{"case":"cancel","value":23}}. Одного завершения плагина недостаточно.

Разъяснение RC02. Публичный Rpc.define принимает methods с hold, input и output типа Schema.Unknown. И ctx.rpc.register(definition, handlers), и hold(input) возвращают Effect. Для метки старта можно использовать JSON.stringify(input). Установить Effect.onInterrupt на Effect самого hold.

**RC03.** После старта отправить {"id":"dispose","op":"instance.dispose","instance":"TARGET"}. За 5 с получить в указанном порядке

```jsonl
{"id":"held","ok":false,"error":{"code":"CALL_CANCELLED","message":"Call cancelled"}}
{"id":"dispose","ok":true,"result":null}
```

В тот же срок для Promise получить disconnect-terminal.json с точным {"outcome":"aborted","signalAborted":true,"input":{"case":"cancel","value":23}} и disconnect-cleanup-marker с текстом done. У Effect проверить метку прерывания обработчика. TIMEOUT не заменяет CALL_CANCELLED.

**RC04.** После dispose вызвать контрольный roundtrip с {"key":"probe","value":{"phase":"after"}}. За 5 с ожидать {"revision":2,"value":{"phase":"after"}} с собственным внешним id. Для held ровно один ответ. Наблюдать stdout минимум 0,7 с после подтверждения dispose и до EOF. Исключить поздние ответы. Проверить неизменность итоговой метки.

**RC05.** Передать {"id":"close","op":"close"}. За 5 с получить успешный null, exit 0, завершение хоста и потомков и исчезновение конкретных opencode-rust-bridge-* до уборки TMPDIR. Хеши плагинов не меняются.

Область проверки — завершение ожидающего вызова при dispose. HTTP/WS disconnect, все варианты reload/close, некооперативные обработчики и передача типизированных ошибок проверяются отдельно.
