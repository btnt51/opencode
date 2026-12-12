# Публичная приёмка 5-009, версия 1

Переиспользовать `test_shell.NativeShellTests.test_native_shell_public_scenarios` с заданными coordinator путями Rust, Bun, host и evidence. Использовать свежую DB, принадлежащий тесту проект и локальный provider.

**OUTCOME01**. В существующем тесте проверить две точные команды.

```bash
printf 'BEFORE\n'; printf 'ERR7\n' >&2; exit 7
```

stdout `BEFORE\n`, stderr `ERR7\n`, exit 7, signal null.

```bash
ulimit -c 0; kill -SEGV $$
```

Пустые stdout и stderr, exit null, signal 11. В обоих случаях timedOut/cancelled/truncated false.

**OUTCOME02**. После каждого случая новый prompt в том же native процессе и Session завершается `NEXT_DONE`. Проверить свежий provider request и запись ответа в истории. Координатор повторяет обе команды через Original Shell API. Exit7 имеет status exited, exit 7 и оба output components с точными LF. SIGSEGV имеет status exited и пустой output. Зафиксировать точное наличие и значения exit/signal. Для закреплённого прямого профиля ожидаются отсутствие exit и signal `SIGSEGV`. После каждого исхода новая команда `printf 'SURVIVED\n'` в том же Original server process возвращает exit 0 и `SURVIVED\n`.

**OUTCOME03**. Подтвердить корреляцию tool result, истории и provider, сохранить фактические наблюдения, проверить закрытие принадлежащих тесту процессов и каналов. Original shell records удаляются после чтения результата. Если существующий тест покрывает требования, новых тестов не нужно.
