# Исполнителю 6-014 v1.0

Выполнить только этот атом в общем продуктовом дереве rust/target/seq-refactor-worktree ветки epic-six. По принятому M1c и исходникам корреляция уже реализована. Проверить статически достаточность существующего пути по C01–C04. Изменения кода и файлов не требуются. Не трогать тесты, входы, чужие изменения и акт. При дефекте сообщить координатору. Не запускать проверки.

К. В основном дереве specs/rust-m1c-public-contract.md и specs/rust-m1c-public-fixtures.md. Исходные модули в продуктовом rust/e2e/fixtures/m1c/. В обработчиках Rust и bridge проверить перенос внешнего id и результата реального callback. Н. Прежняя проверка M1c с reload включает близкий положительный сценарий. Его дополнит отдельный прогон без reload на текущем кандидате. Новый Original не нужен.

## Публичный контракт 6-014 / M5.13.r01 v1.0

Окружение Linux ARM64 предоставляет абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST и пути к двум неизменённым публичным плагинам M1c. Приватные workspace и TMPDIR. Исключить внешнюю сеть, модель, учётные данные и продуктовую БД. Сверить SHA-256 реально выбранных файлов до и после запуска.

```text
OPENCODE_TEST_M1C_PROMISE fd63e70801a1f4577cc87c14a2e74182d44e21488d9a27db080a4a3ded3b41ea
OPENCODE_TEST_M1C_EFFECT  a32ebc8bda25a72763191c4e4a777a7ac34a753d76cf3a1d58d6b914c3583110
```

**C01.** Запустить

```text
$OPENCODE_RUST_BIN bridge --bun "$OPENCODE_BUN" --host "$OPENCODE_BRIDGE_HOST"
```

Последовательно отправить по JSONL, подставляя абсолютные пути.

```jsonl
{"id":"open-p","op":"instance.open","mode":"promise","directory":"ABS_WORKSPACE","plugins":["ABS_PROMISE_FIXTURE"]}
{"id":"open-e","op":"instance.open","mode":"effect","directory":"ABS_WORKSPACE","plugins":["ABS_EFFECT_FIXTURE"]}
```

Дождаться каждого ответа перед следующей отправкой. На каждое открытие 60 секунд. Ответ с тем же id, ok true и result {instance:"HANDLE"}. Оба дескриптора непустые и разные.

**C02.** Последовательно вызвать реальные зарегистрированные методы. Первый пример с ответом

```jsonl
{"id":"promise-1","op":"rpc.call","instance":"P_HANDLE","rpcID":"fixture.m1c","method":"roundtrip","input":{"key":"a","value":{"correlation":"P1"}},"timeoutMs":5000}
{"id":"promise-1","ok":true,"result":{"revision":1,"value":{"correlation":"P1"}}}
```

Затем Effect с числовым id 101, E_HANDLE, rpcID fixture.m1c.effect и value {"correlation":"E1"}. Ожидается result {"revision":1,"value":{"correlation":"E1"}}. Затем Promise с id "promise-2", P_HANDLE, rpcID fixture.m1c и value {"correlation":"P2"}. Ожидается result {"revision":2,"value":{"correlation":"P2"}}. Остальные поля те же.

Ровно один ответ с тем же внешним id и своим точным результатом. Значение correlation внутри value — тестовые данные. Внутренние идентификаторы непрозрачны. Прямой вызов хранилища вместо roundtrip не засчитывается. В буфере JSONL сохранять неполную строку и все ещё не использованные полные ответы.

**C03.** Передать `{"id":"close","op":"close"}`. Ожидать `{"id":"close","ok":true,"result":null}`, exit 0, завершение host и детей, исчезновение обнаруженного профиля opencode-rust-bridge-* до тестовой уборки в пределах 5 секунд. Пустота TMPDIR не требуется. После чтения stdout до EOF убедиться в отсутствии повторных ответов.

**C04.** Перезагрузка, отмена, типизированная ошибка, разрыв соединения, параллельная нагрузка, перезапуск, продуктовая БД, дополнительные сценарии обратного вызова SDK и MCP проверяются отдельно.
