# 5-024 / M4.11.r01 — публичный контракт v1

Сначала представить план. Изменяемая область — тест `rust/e2e/tests/shell-network-policy/test_shell_network_policy.py`. Переиспользовать Agent/provider, counted listener, restricted profile и cleanup. Координатор предоставляет исполняемые файлы, test paths и owned lo-only namespace.

**ALLOWENV01.** Agent запускается с текущим restricted profile и отдельным `LANG=C.UTF-8` в argv `/usr/bin/env LANG=C.UTF-8` либо эквивалентным способом. Provider вызывает shell с `/usr/bin/python3 -c`. Команда читает только LANG, проверяет значение и различие network namespace с fixture. Stdout ровно `C.UTF-8\n`, stderr пустой, exit0, signal null, timedOut/cancelled/truncated false. Команда не создаёт witness files.

**ALLOWENV02.** Controller запускается с `LANG=C` и сохраняет его до Agent, после run и после cleanup. Доказательство явного launch mapping записывается отдельно. Переменная тестового процесса не меняется.

**ALLOWENV03.** Completion, история и второй provider request имеют тот же call ID и точный result. Два requests и `NET_DONE`. Fixture snapshots совпадают, listener получает ноль запросов. Captures сохраняются до assertions, cleanup receipts подтверждают завершение ресурсов. Первичная ошибка сохраняется при сбое capture/cleanup.

Координатор запускает Native и связывает принятый Original LANG receipt. Tester выполняет static/AST и compile пробы. Сохраняются предыдущие сетевые проверки.
