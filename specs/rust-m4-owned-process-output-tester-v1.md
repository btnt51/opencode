# 5-032 / M4.06.r03 — публичный контракт v1

Сначала представить план. Изменяемая область — `rust/e2e/tests/native-process/test_output.py`. Документированный public Agent alias. Координатор предоставляет fresh project, artifacts и binaries. Профиль — explicit logical shell без configured permission, filesystem и network policies.

**OUTPUT01.** Через `shell.create` запустить benign owned command `printf 'A\n'; /usr/bin/sleep 0.15; printf 'B\n' >&2; /usr/bin/sleep 0.15; printf 'ЯZ\n'`. Дождаться `exited` и exit0. `shell.output {shellID,cursor?,limit?}` возвращает четыре поля. Default — `"A\nB\nЯZ\n"`, cursor8. Окна 0/2 → `"A\n"`/2, 2/2 → `"B\n"`/4, 4/1 → `"Я"`/6, 5/2 → `"Z"`/7, 4/0 → empty/4, 8/1 и 99/1 → empty/8. Для всех size8 и truncated false. Повторное чтение совпадает. Expected JSON, который поставляет координатор, содержит точные строки и окно для каждого case.

**OUTPUT02.** Проверить чередование stdout/stderr и точные byte cursors без нормализации или потери переносов. Unknown ID даёт NOT_FOUND. Неверный тип и отрицательные cursor/limit дают INVALID_REQUEST.

**OUTPUT03.** Reads не изменяют stable ID, status, duration fields, outcome или fixture. Сохранять captures до assertions. Cleanup закрывает Agent, подтверждает reap/readers/pipes и сохраняет primary failure. Только owned PID может наблюдаться. Overflow и stop/cancel вне текущего scope.

Координатор выполняет runtime. Tester выполняет static/AST. Прежние spawn/status и trusted-shell regressions проверяет координатор.
