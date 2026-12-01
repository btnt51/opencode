# 4-004 / M3.12.r01 — публичное задание, v1.0

До изменений вернуть план. Временный проект содержит AGENTS.md с уникальным маркером ASSEMBLY-DISCOVERY-A и завершающим переводом строки. Изолированные home/config/data, свежая сессия, локальный провайдер и default allow. Штатный runtime предоставляет встроенные навыки opencode и report. Не создавать для них тестовые файлы навыков.

Запустить opt-in профиль --instructions v2 --step-accounting logical --instruction-config ABS с предоставленными db/directory/provider/model/BUN/HOST. Через JSONL либо авторизованный POST /experimental/m2/command создать Session, вызвать session.instructions.entry.put с key=test, value=A, затем session.prompt с собственным itemID и resume=true.

- **IA-R01.** Фактический запрос содержит environment с этой Session, каталогом и датой.
- **IA-R02.** Содержит путь project AGENTS.md и точный маркер.
- **IA-R03.** Содержит настоящую guidance с available_skills и идентичностями и summaries встроенных opencode/report.
- **IA-R04.** Содержит entry в виде <context key="test">, перевод строки, A, перевод строки, закрывающий тег.
- **IA-R05.** Все четыре группы находятся в одном выбранном primary request в порядке guidance, discovery, builtins, entry. Координатор предоставляет квитанцию 2.3.2 для выбранного профиля. Сохранять реальный порядок частей.

Существующие публичные тесты test_native_instructions.BaselineUnreadableInstructions.test_native_discovery_rendering_and_canonical_hashes и test_native_instructions_http.NativeInstructionsHTTP.test_instructions_observation_updates_history_and_leaves_unchanged_revision покрывают отдельные группы. В rust/e2e/tests/m3-instruction-assembly/ нужен один combined case с проверкой реального запроса. При уточнении исторического порядка сохранить остальные assertions существующего discovery case. Исходники приложения не читать. Запуск из rust/ — PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s e2e/tests/m3-instruction-assembly -p 'test_*.py' -v. Отчитаться о результате, версии, времени, контрольных значениях и завершении всех процессов.
