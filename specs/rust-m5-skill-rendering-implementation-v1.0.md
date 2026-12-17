# Реализация M5.17.r03 v1.0

Текущий результат ограничен 6-036. Продуктовое дерево rust/target/seq-refactor-worktree, ветка epic-six.

**RT01. Основания и область.** Зависимости r01/r02 приняты. К по pinned 2.3.2 — документация commands, packages/core/src/config/plugin/command.ts и его тесты, config/plugin/skill-file.ts, session/runner/to-llm-message.ts, plugin/command.ts и test/plugin/command.test.ts. Н 6-035 подтверждает реальные command/skill admission, текст истории и модельного запроса. Для детерминированных статических преобразований дополнительный Original не нужен. Не выдавать новые Unicode-примеры за наблюдённые исполнения Original.

**RT02. Command rendering.** Реализовать одинаковую семантику выбранных JSON- и Markdown-команд. Полный $ARGUMENTS, позиционные аргументы, поглощение остатка последним номером, пустые отсутствующие позиции, буквальная вставка без повторной интерполяции, fallback и итоговый ECMAScript trim. Markdown frontmatter не попадает в template. Markdown body обрезается до fallback, JSON template только при окончательном обрезании собранного текста. Unicode и управляющие пробелы не нормализуются произвольно. [Image 12] распознаётся без учёта регистра с сохранением написания. Пустая позиция в кавычках остаётся позицией.

У встроенных init/review отдельное правило. ${path} заменяется на project.directory. Вход сначала обрезается по ECMAScript trim. Затем $ARGUMENTS заменяется буквально этим входом. Если placeholder отсутствует, непустой вход добавляется через два LF. Сам встроенный ресурс не обрезается. Не пропускать встроенные команды через пользовательский positional renderer.

**RT03. Реальный путь.** Выбирать определения через действующий каталог и выполнять существующие публичные маршруты r02. Сравнивать сохранённый текст и настоящий запрос синтетической модели. Не добавлять renderer/diagnostic endpoint, не ограничивать поддержку fixture-именами.

**RT04. Skill rendering.** При самостоятельной активации skill его исходный Markdown body сохраняется в истории без trim и передаётся модели как user content без дополнительной обёртки. Не подменять форматом результата инструмента skill, где используется иной <skill_content> renderer.

**RT05. Пути и границы.** Production только rust/cli/src/ и точные статические ресурсы rust/cli/assets/initialize.txt и rust/cli/assets/review.txt из packages/core/src/plugin/command/ на 0cb1d0f04eade50562487292f53f5146cb07734d. Runtime не читает evidence. Тесты в rust/e2e/tests/skill-rendering/ у другого исполнителя. Только статические templates. Shell interpolation требует реального запуска и M4-разрешений, относится к последующему invocation. Здесь её не запускать, не объявлять literal-поддержкой и не квалифицировать. Смена agent/model, subagent, сложные attachments, конфликты и failure priority исключены.

Выполнить только cargo fmt --all из рабочего каталога /home/btnt51/ai/opencode/rust/target/seq-refactor-worktree/rust. При первой неуспешной проверке остановиться и сообщить координатору. Проверки PA, discovery и остальные запуски выполнит координатор.

## Публичный контракт M5.17.r03 v1.0

Псевдоним 6-036.

**RT01. Настройка.** Писать только rust/e2e/tests/skill-rendering/. Использовать публичные runtime-пути, serve-профиль, Basic-auth, синтетическую модель и порядок завершения [PA01–PA05 v1.0](rust-m5-skill-parameters-tester-v1.0.md). Разрешено импортировать собственный неизменённый публичный драйвер. Модель отвечает только RENDER_DONE, stop и [DONE]. Никаких tools или внешних действий.

В собственном ROOT создать обычный Git-репозиторий. Перед вызовами проверить через Basic GET /api/location равенство directory и project.directory пути ROOT.

Создать две группы команд с различными именами. В JSON задавать commands.NAME.template. В OPENCODE_CONFIG_DIR/commands/NAME.md поместить frontmatter с description и тот же body-template. Подтвердить discovery. Каждую строку проверить обоими источниками на новой Session через POST /api/session/{sid}/command с {"name":NAME,"text":INPUT}. Ожидается 204 с пустым byte-body.

**RT02. Публичные преобразования.** Ниже JSON-строки [template, INPUT, ожидаемый текст].

```jsonl
["Explain $ARGUMENTS.","α \"β γ\" 🙂","Explain α \"β γ\" 🙂."]
["Explain $ARGUMENTS.","","Explain ."]
["First $1. Rest $2.","\"alpha beta\" gamma delta","First alpha beta. Rest gamma delta."]
["<$1>|<$2>","'alpha beta' gamma delta","<alpha beta>|<gamma delta>"]
["<$1>|<$2>","","<>|<>"]
["$1/$3","one two three four","one/three four"]
["$1|$2|$1","a b c","a|b c|a"]
["Run awk '{print $0}' on $1.","app.log","Run awk '{print $0}' on app.log."]
["Explain.","alpha beta","Explain.\n\nalpha beta"]
["  Explain.\n"," \t ","Explain."]
["First $1. Rest $2.","\"$ARGUMENTS\" tail","First $ARGUMENTS. Rest tail."]
["<$1>|<$2>","a\u00a0b\ufeffc","<a>|<b c>"]
["<$1>|<$2>","a\u0085b c","<a\u0085b>|<c>"]
["\ufeff  Keep e\u0301 🙂  \ufeff","","Keep e\u0301 🙂"]
["$1|$2","[iMaGe 12] tail more","[iMaGe 12]|tail more"]
["$1|$10","1 2 3 4 5 6 7 8 9 10 11","1|10 11"]
["<$1>|<$2>","\"\" two three","<>|<two three>"]
```

Для каждого значения "$&", "$$", "$`", "$'" дополнительно проверить буквальную вставку. Для шаблона "Explain $ARGUMENTS." INPUT равен самому значению. Для шаблона "Explain $1." INPUT — значение в двойных кавычках. Выход — "Explain VALUE." без специальных replacement-эффектов и повторной подстановки. Не использовать INPUT или template с shell interpolation.

Для строки шаблона "  Explain.\n" и входа " one " ожидаются разные результаты. В JSON это "Explain.\n\n\n one", в Markdown — "Explain.\n\n one".

**RT03. История и модель.** Для каждой команды подтвердить реальный запрос модели с отдельным user content, точно равным ожидаемому тексту. После завершения active читать V2 history с HTTP 200. Соответствующий type "user" имеет тот же text. Финальный assistant имеет finish "stop", RENDER_DONE. Frontmatter, лишние краевые пробелы и подмена Unicode недопустимы. Не сравнивать случайные ID/timestamps.

Координатор предоставляет полные ожидаемые тексты init и review через абсолютный OPENCODE_TEST_RENDER_CASES, SHA-256 c8fc43289d13a3dc9c29e6b3a679f05440b3356c71ecd9365d14e7ff637a0611. Обе записи cases содержат id, command, input, expected. В expected разрешена только замена маркера $ROOT на фактический ROOT. Не применять дополнительный trim или нормализацию LF. Сравнить полный user text истории и модели. Инструкции init/review не исполняются инструментами.

**RT04. Skill.** Создать skill с именем Render α и body с точными байтами в записи JSON

```json
"\n  Skill α\n\n$1 \"$ARGUMENTS\"\n  \n"
```

После discovery активировать через POST /api/experimental/session/{sid}/skill с {"id":ID,"resume":null}. Ожидаются 204 без тела, реальный запрос модели и история type "skill" с выбранным ID/name и точным исходным body в text. В запросе модели это отдельный user content с тем же body без trim, placeholder replacement и <skill_content>.

**RT05. Проверка.** Watchdog PA05 35 с применяется к каждому отдельному положительному сценарию, включая создание его Session и завершение. HTTP timeout 10 с. Idle перед финальной history, 503 не принимать. Native close и исчезновение зафиксированного bridge-профиля до собственной уборки ≤10 с.

Из продуктового rust/e2e выполнить

```text
python3 -m unittest discover -s tests/skill-rendering -p 'test_*.py' -v
```

Shell execution, смена agent/model и остальные invocation-эффекты здесь не проверяются.

### Уточнение RT04 v1.0

Полные байты UTF-8 файла SKILL.md без BOM в записи JSON

```json
"---\nname: Render α\n---\n\n  Skill α\n\n$1 \"$ARGUMENTS\"\n  \n"
```

После закрывающего --- имеется LF разделителя и ещё один LF, принадлежащий body.

В публичной истории ожидается сообщение type "skill" с точным text, равным body. Отдельное user-сообщение в истории для этой активации не требуется. В запросе модели тот же текст передаётся как role "user". Это два представления одного содержимого.

Для ROOT использовать новый собственный обычный Git-репозиторий, например git init -b fixture ABS_ROOT и пустой начальный commit с явно заданными тестовыми user.name/email. Исключить пользовательские Git-конфигурации. Не использовать linked worktree. Перед invocation подтвердить через GET /api/location, что directory и project.directory равны каноническому ABS_ROOT.
