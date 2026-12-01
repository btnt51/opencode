# 4-004 / M3.12.r01 — публичное задание, v1.1

До изменений вернуть план. Временный проект содержит AGENTS.md с уникальным маркером ASSEMBLY-DISCOVERY-A и завершающим переводом строки. Изолированные home/config/data, свежая сессия, локальный провайдер и default allow. Штатный runtime предоставляет встроенные навыки opencode и report. Не создавать для них тестовые файлы навыков.

Запустить opt-in профиль --instructions v2 --step-accounting logical --instruction-config ABS с предоставленными db/directory/provider/model/BUN/HOST. Через JSONL либо авторизованный POST /experimental/m2/command создать Session, вызвать session.instructions.entry.put с key=test, value=A, затем session.prompt с собственным itemID и resume=true.

- **IA-R01.** Фактический запрос содержит локальную дату, затем environment с каталогом, workspace root, git, platform и временным каталогом.
- **IA-R02.** Содержит путь project AGENTS.md и точный маркер.
- **IA-R03.** Содержит настоящую guidance с available_skills и идентичностями и summaries встроенных opencode/report.
- **IA-R04.** Содержит entry в виде <context key="test">, перевод строки, A, перевод строки, закрывающий тег.
- **IA-R05.** Все четыре группы находятся в одном выбранном primary request в порядке guidance, discovery, date, environment, entry. Координатор предоставляет квитанцию 2.3.2 для выбранного профиля. Сохранять реальный порядок частей.

Существующие публичные тесты test_native_instructions.BaselineUnreadableInstructions.test_native_discovery_rendering_and_canonical_hashes и test_native_instructions_http.NativeInstructionsHTTP.test_instructions_observation_updates_history_and_leaves_unchanged_revision покрывают отдельные группы. В rust/e2e/tests/m3-instruction-assembly/ нужен один combined case с проверкой реального запроса. При уточнении исторического порядка сохранить остальные assertions существующего discovery case. Исходники приложения не читать. Запуск из rust/ — PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s e2e/tests/m3-instruction-assembly -p 'test_*.py' -v. Отчитаться о результате, версии, времени, контрольных значениях и завершении всех процессов.


## Уточнение по наблюдению OpenCode 2.3.2

Существующий opt-in профиль --instructions v2 с logical accounting получает актуальный initial renderer. Дата предшествует environment, строка имеет форму Today's date: Tue Dec 01 2026 и вычисляется из локального времени подготовки. Environment начинается фразой Here is some useful information about the environment you are running in: и содержит <env> с рабочим каталогом, workspace root, yes/no для Git, linux и фактическим runtime temp. В свежем environment отсутствует прежняя строка Current conversation session ID:. Проверять наличие всех маркеров до сравнения смещений. В одной system части порядок — guidance, discovery, date, environment, entry. Контекстные блоки разделены двумя LF.

Исторические history, blobs, hashes и frozen baseline остаются исходными. При следующей подготовке прежней сессии применяется текущий механизм observation/update. Проверить через публичные операции на профиле, созданном прежней сборкой, что новый prepare сохраняет исходные identity/content и корректно показывает обновление. Для fresh v2 корректировать только устаревшие значения/порядок в существующих assertions; проверки hashes, chronology, JSON, counters, off/physical и cleanup остаются обязательными.
