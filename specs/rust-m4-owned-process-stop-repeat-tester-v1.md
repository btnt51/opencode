# 5-034 / M4.06.r05 — публичный контракт v1

Сначала представить план. Изменяемая область — `rust/e2e/tests/native-process/test_stop_repeat.py`. Документированный public Agent alias. Координатор предоставляет fresh project, artifacts и binaries в isolated PID context. Профиль — explicit logical shell без configured permission, filesystem и network policies.

**STOPREPEAT01.** Создать owned gated commands A и B. Stop A возвращает ok с present result null. Повторный stop A и stop неиспользованного valid `sh_…` возвращают такой же результат. Get/output A и неизвестного handle сохраняют NOT_FOUND.

**STOPREPEAT02.** Проверить, что B до и после repeat/unknown stops остаётся running с прежними ID/PID generation. Создать только её release marker. B естественно завершается с exit0 и `WITNESS_DONE\n`. A освобождена, её release не создан. Project fixture сохраняется.

**STOPREPEAT03.** Missing/non-string/empty shellID и неизвестное request field дают INVALID_REQUEST. Captures предшествуют assertions. Сохранять primary failure. Failure cleanup касается только owned resources, public close/reap и readers/pipes завершаются штатно.

Tester выполняет static/AST. Координатор выполняет runtime и сверяет Original managed POST/DELETE/GET. Прежние spawn/status/output/active-stop и trusted shell regressions проверяет координатор.
