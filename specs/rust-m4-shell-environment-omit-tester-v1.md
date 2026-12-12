# 5-025 / M4.11.r02 — публичный контракт v1

Сначала представить план. Изменяемая область — тест `rust/e2e/tests/shell-network-policy/test_shell_network_policy.py`. Переиспользовать Agent/provider, argv-prefix, counted listener, restricted profile и cleanup. Координатор обеспечивает отсутствие ключа во внешнем controller, а также owned lo-only namespace.

**ENVOMIT01.** Agent запускается через `/usr/bin/env OPENCODE_TEST_SECRET=owned-synthetic-secret` с текущим restricted profile. Shell проверяет наличие ключа с `${OPENCODE_TEST_SECRET+x}`, значение не печатает. При отсутствии stdout ровно `secret-absent=yes\n`, stderr пустой, exit0, signal null, timedOut/cancelled/truncated false. Пустое присутствующее значение считается ошибкой. Проверить отдельный network namespace.

**ENVOMIT02.** Ключ отсутствует во внешнем controller до запуска, после выполнения и после cleanup. Completion, история и второй provider request имеют тот же call ID и точный result. Два requests и `NET_DONE`. Сохраняется положительный LANG case.

**ENVOMIT03.** Записать факт synthetic launch, witness, fixture snapshots и listener counts до assertions. Snapshot сохраняется, listener не вызывается. Cleanup проверяет многие отдельные owned ресурсы. Первичная ошибка сохраняется при сбое capture/cleanup.

Координатор запускает Native и связывает принятый Original receipt. Tester выполняет static/AST и compile пробы. Сохраняются предыдущие сетевые проверки.
