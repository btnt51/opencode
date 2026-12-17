# Публичный контракт M5.17.r03 v1.0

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
