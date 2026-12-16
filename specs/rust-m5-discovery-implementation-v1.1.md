# Дополнение 6-017 v1.1

Объём v1.0 сохранён. Применить следующие уточнения.

**D04.** Сначала выбирается OPENCODE_CONFIG_PROJECT_DISABLE. Только при отсутствии основной переменной используется OPENCODE_DISABLE_PROJECT_CONFIG. Строка 1 или true без учёта регистра отключает проектные источники. При отсутствии основной и резервной 1 они выключены. При основной 0 и резервной 1 они включены. При основной 1 и резервной 0 они выключены. Глобальные источники присутствуют во всех трёх профилях.

**D03.** Корень источника имеет глубину 0. В двух независимых ветках разместить SKILL.md на глубинах 6 и 7 без промежуточного SKILL.md. Первый навык находится, второй отсутствует. Отдельно создать stop/SKILL.md и stop/child/SKILL.md. В каталоге виден только stop из этих двух. У всех четырёх навыков уникальные ID, отсутствующие в других источниках.

# Реализация 6-017 v1.0

Продукт в rust/target/seq-refactor-worktree. Только rust/cli/src/, rust/cli/assets/ (точные ресурсы), rust/cli/Cargo.toml, rust/Cargo.lock. Другие изменения сохранять, тесты и управление не трогать. Config, discovery и порядок принадлежат Rust, HTTP только отдаёт каталог. Не запускать второй TS Backend. Сохранить M3 summaries и M4 policy, не ждать JS plugins в handlers. Для YAML подготовлен serde_yaml_ng = "=0.10.0". Для lock разрешён cargo metadata --offline --format-version 1 --filter-platform aarch64-unknown-linux-gnu в rust/ с выводом в /dev/null. Только редактирование и rustfmt изменённых файлов. При первом сбое остановиться. Проверки у координатора.

К. git show 0cb1d0f04eade50562487292f53f5146cb07734d, packages/core/src/config{,/discovery}.ts, config/plugin/{command,skill,skill-file,skill-scan,compatibility}, skill/discovery, skill, command, plugin/{internal,skill,command,goal}. Сохранить настоящие встроенные тексты и описания, диагностика report соответствует текущей среде. Применить безопасный индекс URL и контроль доступа M4, не запрашивать произвольные адреса в проверках. Вклады динамических регистраций относятся к M5.09–11 и M5.15. Оставить возможность их слияния в общий каталог. Самостоятельно Original не запускать.

## Каталоги 6-017 / M5.17.r01 v1.0

**D01.** Начальный каталог через HTTP. Запуск в собственном профиле с отдельными HOME, OPENCODE_TEST_HOME (совпадает с HOME), XDG и синтетическим OPENCODE_RUST_HTTP_TOKEN из 32–128 букв/цифр. Пути абсолютные.

```text
$OPENCODE_RUST_BIN serve --db ABS_DB --directory ABS_PROJECT --base-url LOOPBACK_URL --model fixture-unused --bun $OPENCODE_BUN --host $OPENCODE_BRIDGE_HOST --port 0 --timeout-ms 15000 --max-steps 1 --tool-policy none --tui-compat on
```

Дождаться JSON event=ready с url до 70 с. Клиенту можно опрашивать каталоги до 10 с с ограничением запросов остатком времени. GET /api/skill и /api/command с URL-кодированным location[directory]=ABS_PROJECT и Basic base64(opencode:TOKEN). HTTP 200 и {location:{directory:ABS_PROJECT,…},data:[…]}. Навыки {id,name,description?,autoinvoke?,path,content}. Команды {name,description?}.

**D02.** Порядок ввода — OPENCODE_CONFIG_DIR (иначе $XDG_CONFIG_HOME/opencode, иначе $HOME/.config/opencode), файл OPENCODE_CONFIG, прямые документы предков до проекта, каталоги .opencode от дальнего предка к проекту, OPENCODE_CONFIG_CONTENT, управляемый каталог /etc/opencode. В каталоге сначала opencode.json, затем opencode.jsonc, затем файлы навыков и команд. Использовать корректные документы. Порядок JSON-ключей сохраняется. Поздняя запись заменяет значение, первая позиция ID сохраняется.

**D03.** Сначала opencode и report (OpenCode и Report, пути skill://ID/SKILL.md). Затем .claude/skills из дома и предков от дальнего к проекту, затем .agents/skills аналогично. Потом для всех каталогов D02 сначала skill, затем skills внутри каждого. Лишь после них — массивы skills из документов в порядке документов и элементов. Точный повтор источника не перемещается. Проверить относительный путь от проекта, ~/ от дома, абсолютный и URL на loopback с новым кешем. Отдавать index.json с {"skills":[{"name":"url-one","files":["SKILL.md"]}]} и url-one/SKILL.md. Обязательны фактические запросы, метаданные, содержимое и абсолютный путь в кеше без фиксирования хеша пути.

Пути файлов сортируются. В корне подходят *.md, в глубине до шести каталогов включительно — SKILL.md. Каталог с SKILL.md завершает поиск внутри него. Скрытые имена, node_modules, venv и __pycache__ пропускать. ID равен имени каталога или плоского файла без расширения. У skills/example/SKILL.md с YAML name: Display, description: FROM_SOURCE и телом BODY с LF ожидаются id example, name Display и исходное тело с LF. При отсутствии name брать ID. Не отбрасывать записи без description или с autoinvoke=false (disable-model-invocation: true).

**D04.** Команды начинаются с init, review, goal. Затем document commands вида {"example":{"template":"BODY","description":"FROM_SOURCE"}} и отсортированные command/**/*.md, commands/**/*.md в порядке D02. У Markdown описание из YAML, имя из относительного пути без command(s)/ и .md, с вложенными /.

Каждый из OPENCODE_DISABLE_CLAUDE_CODE и OPENCODE_DISABLE_CLAUDE_CODE_SKILLS при значении 1 убирает Claude, сохраняя agents. OPENCODE_DISABLE_CLAUDE_CODE_PROMPT=1 сохраняет Claude. OPENCODE_CONFIG_PROJECT_DISABLE=1 или OPENCODE_DISABLE_PROJECT_CONFIG=1 отключает проектные источники, глобальные остаются.

**D05.** Не обращаться к модели. Закрыть POST /experimental/m2/command с Bearer TOKEN и {"id":"close","op":"close"}. Успех, exit 0 и очистка до 10 с.

**D06.** У профиля нет активных внешних плагинов, MCP prompts и документов интеграций. Здесь проверяется начальное обнаружение и выбор при совпадении имён. Выполнение, параметры, ошибки и слежение за изменениями отдельно.

### Уточнение D02 и D03 к v1.0

В документе skills — массив строк. Пример с переменным адресом собственного HTTP-сервера

```json
{"skills":["./team-skills","~/shared-skills","/sandbox/company-skills","http://127.0.0.1:49380/catalog/","./team-skills"]}
```

Абсолютный локальный путь записан как путь ОС. Файлы team-skills/release/SKILL.md и team-skills/release.md дают ID release. Поле name меняет отображаемое имя. Повтор первой строки не даёт ей приоритет над последующими источниками. Точные описания встроенных команд

- init — `guided AGENTS.md setup`
- review — `review changes [commit|branch|pr], defaults to uncommitted`
- goal — `keep working until an objective is met [pause|resume|clear]`

### Профили D01–D04

В штатном документе использовать поле commands. Начальный глобальный документ

```json
{"commands":{"collision":{"template":"GLOBAL","description":"GLOBAL"},"after":{"template":"AFTER","description":"AFTER"}}}
```

Явный документ `{"commands":{"collision":{"template":"EXPLICIT","description":"EXPLICIT"}}}` меняет описание на EXPLICIT. В отдельном профиле добавить более поздний .opencode/commands/collision.md с YAML description: FILE и текстом FILE. Тогда описание FILE. В обоих профилях collision перед after, поле template не возвращается.

Когда последняя запись навыка collision поступает из managed-skills с телом `MANAGED\n`, её путь и содержимое заменяют ранний `COLLISION\n`. Первая позиция сохраняется.

После ready дождаться полного ожидаемого каталога с url-one в пределах общего срока 10 с. Если корректный первый ответ ещё неполон, повторить запрос с таймаутом в оставшихся пределах. По истечении срока отсутствие элемента означает провал. Ошибки HTTP, JSON и схемы считать ошибками сразу.
