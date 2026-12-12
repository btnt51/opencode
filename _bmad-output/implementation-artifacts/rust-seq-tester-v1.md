# Публичный бриф тестирования v1.0 — REF-SEQ-CAP1

Сначала отправь план. Рабочее дерево /home/btnt51/ai/opencode/rust/target/seq-refactor-worktree. Разрешены только существующие тестовые модули, тестовые helpers и .opencode/skills/unit-tests/SKILL.md. Используй публичные интерфейсы, не читай исходники приложения, БД или операторы.

- SEQ-R01. Публичный durable Session log сохраняет возрастающие seq, порядок, cursor suffix и watermark при admission, delivery и reopen. Активность другой сессии не меняет этот журнал.
- SEQ-R02. Уведомление настоящего фонового Job сохраняет одну identity и payload после повторного восстановления и reopen. Проверять pending/visible согласно принятым публичным сценариям.
- SEQ-R03. Координатор самостоятельно подтверждает требование к стоимости операции.
- SEQ-R04. Использовать retained public suites rust/e2e/tests/{m3-session-log,m3-replay-ownership,m3-background-job,m3-job-restart}; вернуть план/команды, необходимые env и конкретные пробелы. Координатор выполняет запуск с кандидатным Rust бинарником, host, неизменённым SDK и публичными драйверами. Не запускать до передачи готовых артефактов. Из rust/: PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=e2e python3 -m unittest discover -s e2e/tests/<suite> -p 'test_*.py' -v. Собственные временные профили и локальные providers. Новые тесты только при конкретном существенном пробеле и только rust/e2e/tests или rust/cli/tests.
