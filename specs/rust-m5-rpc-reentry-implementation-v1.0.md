# Реализация 6-033 v1.0

Проверить достаточность имеющегося пути в rust/target/seq-refactor-worktree без редактирования. В обоих неизменённых M1c roundtrip выполняется ctx.agent.list(), затем ctx.rpc(state).put/get до внешнего ответа. Прямой вызов state не заменяет вложенную операцию. При подтверждённом дефекте вернуть случай координатору до коррекции. Потенциальные пути изменений — rust/cli/src/ и rust/bridge-host/.

Основание — specs/rust-m1c-public-contract.md, specs/rust-m1c-public-fixtures.md и 6-014. Зависимость M3 принята. Данный вызов использует каталог SDK и временное состояние M1c. Он сам по себе не подтверждает обращение к Rust Session Core и БД. Новый Original не нужен. Нагрузка, отмена, типизированные ошибки и дополнительные сценарии жизненного цикла вне RR01–RR04.

## Публичный контракт 6-033 / M5.13.r04 v1.0

**RR01.** Сохранить проверки без изменений. Linux ARM64, приватные временные каталоги, без модели, внешней сети, учётных данных и продуктовой БД. Координатор предоставляет абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST и два неизменённых плагина с SHA-256

```text
OPENCODE_TEST_M1C_PROMISE fd63e70801a1f4577cc87c14a2e74182d44e21488d9a27db080a4a3ded3b41ea
OPENCODE_TEST_M1C_EFFECT a32ebc8bda25a72763191c4e4a777a7ac34a753d76cf3a1d58d6b914c3583110
```

**RR02.** В открытых экземплярах Promise и Effect метод roundtrip завершает вызовы SDK перед возвратом результата. Пример

```jsonl
{"id":"promise-1","op":"rpc.call","instance":"P_HANDLE","rpcID":"fixture.m1c","method":"roundtrip","input":{"key":"a","value":{"correlation":"P1"}},"timeoutMs":5000}
{"id":"promise-1","ok":true,"result":{"revision":1,"value":{"correlation":"P1"}}}
```

У Effect rpcID fixture.m1c.effect, первое значение с revision 1. Следующий вызов Promise возвращает своё значение с revision 2. Требуются точные результаты и совпадающие внешние идентификаторы. TIMEOUT, CALL_FAILED, зависание и повторный ответ недопустимы.

**RR03.** Сохранить timeoutMs 5000 для исполнения RPC и внешний предел ожидания ответа 10 с. Существующий тест отдельно не измеряет 5 с по часам клиента. Сохранить проверки открытия, хешей, закрытия, исчезновения замеченного профиля и отсутствия повторных ответов.

**RR04.** Из rust/e2e в окружении с предоставленными зависимостями выполнить

```text
python3 -m unittest discover -s tests/rpc-correlation -p 'test_*.py' -v
python3 -m unittest -v test_m1c_bridge.BridgeM1CTest.test_promise_and_effect_reentry_is_instance_scoped_and_reload_retains_state
```

Новых файлов не требуется. Существующая проверка reload выполняется без изменений. При сбое сообщить координатору вход, ожидаемое и наблюдаемое публичное поведение.
