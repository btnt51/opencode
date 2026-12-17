# Реализация M5.17.r05 v1.0

**EP01. Основания.** Зависимость 6-017 исправлена и принята, PA/RT приняты. Н 2.3.2 хранится в `specs/evidence/rust-m5/6-037/reference.json.gz`. Публичный эталон содержит восемь случаев, 4×404, 2×500, 2×204. Новый Original не нужен.

**EP02. Выбор.** Выполнять победившее определение из каталога, сохраняя исходную позицию ID. Поздний Markdown заменяет раннюю inline-команду, поздний document.skills source заменяет ранний skill. Не восстанавливать раннее определение при ошибке победителя.

**EP03. Ошибки.** Воспроизвести точные typed responses публичного эталона. Отсутствующий agent проверяется до admission. Запрещённый skill во вложении команды даёт подтверждённый `CommandExecutionError` с пустым message. Не заменять его диагностикой и не ограничивать логику именами fixture.

**EP04. Политика и атомарность.** Сохранить приоритет доверенной конфигурационной политики над проектным self-grant, wildcard allow с более поздним конкретным deny в одном документе и совместимость `integration.use` для `skill:ID`. Все шесть отказов оставляют Session, историю, inbox, active и модельные запросы неизменными. После отказов два положительных вызова работают на той же Session.

**EP05. Пути и границы.** Production только `rust/cli/src/`. Тесты принадлежат отдельному тестировщику. Использовать существующие native admission, каталог и проверки M4, без фиктивной TUI-записи. Разрешено повторное использование неизменённых публичных драйверов PA/RT. Сохранить discovery, параметры, rendering и cleanup. Shell, subagent, полноценная смена agent/model и остальные invocation-ветви r04 не входят.

## Публичный контракт M5.17.r05 v1.0

**EP01. Входы и запуск.** Новые файлы только `rust/e2e/tests/skill-priority/`. Координатор предоставляет прежние абсолютные runtime-пути и `OPENCODE_TEST_PRIORITY_CASES` с SHA-256 `0602994d910ee661de8acb6dfbf91a237310aa1ffec9f90f137e5e6c38b56308`.

Файл содержит восемь объектов `{operation,case,payload,http,body}`. Разрешено копировать безопасный эталон с проверкой SHA. Использовать PA serve-профиль с Basic-auth, logical, инструкции v2 с существующим пустым каталогом, синтетическая модель, tool-policy none, max-steps 2. Модель отвечает только `PRIORITY_DONE`, stop и `[DONE]`. Разрешено импортировать собственные неизменённые публичные PA/RT-драйверы.

**EP02. Точная конфигурация.** Собственные ROOT, HOME/XDG/TMPDIR, БД, CONFIG_DIR и LATE_DIR. Последние два и внешний CONFIG находятся вне ROOT.

`CONFIG_DIR/opencode.json`

```json
{"commands":{
  "collision":{"template":"EARLY_COMMAND","description":"Early command"},
  "failure-fixture":{"agent":"missing-fixture-agent","template":"MUST_NOT_BE_ADMITTED","description":"Agent failure"},
  "after-command":{"template":"AFTER","description":"After command"}
}}
```

`CONFIG_DIR/commands/collision.md`, UTF-8

```text
---\ndescription: Late command\n---\nLATE_COMMAND\n
```

Создать следующие `ORIGIN/ID/SKILL.md`.

| ORIGIN | ID | name | body |
|---|---|---|---|
| CONFIG_DIR/skills | collision-skill | Early skill | EARLY_SKILL |
| CONFIG_DIR/skills | zz-end | End skill | END_SKILL |
| CONFIG_DIR/skills | blocked-skill | Denied skill | DENIED_SKILL_BODY |
| CONFIG_DIR/skills | blocked-other | Allowed skill | ALLOWED_SKILL_BODY |
| CONFIG_DIR/skills | legacy-hidden | Legacy hidden | LEGACY_DENIED_BODY |
| LATE_DIR | collision-skill | Late skill | LATE_SKILL |

Каждый файл имеет точные LF.

```text
---\nname: NAME\ndescription: NAME description\n---\nBODY\n
```

Внешний `OPENCODE_CONFIG`

```json
{
  "skills":["ABS_LATE_DIR"],
  "policies":[
    {"action":"skill.use","resource":"blocked-*","effect":"allow"},
    {"action":"skill.use","resource":"blocked-skill","effect":"deny"},
    {"action":"integration.use","resource":"skill:legacy-hidden","effect":"deny"}
  ]
}
```

`ROOT/opencode.json`

```json
{"policies":[{"action":"skill.use","resource":"blocked-skill","effect":"allow"}]}
```

**EP03. Каталог.** До вызовов подтвердить порядок пользовательских команд collision, failure-fixture, after-command. Описание collision равно `Late command`. Идентификаторы навыков идут в порядке `opencode`, `report`, `browser`, `blocked-other`, `collision-skill`, `zz-end`. У collision-skill поздние name/description, абсолютный путь в LATE_DIR и content `LATE_SKILL\n`. blocked-skill и legacy-hidden отсутствуют, blocked-other присутствует. missing-fixture-agent отсутствует в `/api/agent`. Полный текст встроенных skills здесь заново не сравнивается.

**EP04. Восемь операций.** Создать одну настоящую Session. В порядке эталона выполнять

```text
command → POST /api/session/{sid}/command
skill   → POST /api/experimental/session/{sid}/skill
```

Сравнивать точные payload/status/body эталона. Порядок полей JSON несущественен, типы и строки существенны. Для обоих 204 тело имеет нулевую byte-длину. Особо сохранить 500 denied-attachment с `message:""`.

До и после каждого из первых шести отказов сравнить непосредственно предшествующий публичный снимок

```text
GET /api/session/{sid}
GET /api/session/{sid}/message?order=asc&limit=100
GET /api/session/{sid}/inbox
GET /api/session/active
```

и число запросов модели. Всё неизменно. Нет admission, переключения Session, запрещённого содержимого или модельного запроса.

Затем на **той же Session** command-winner даёт один модельный запрос с user content `LATE_COMMAND`, сохранённый user text и финальный assistant `PRIORITY_DONE`. Skill-winner с resume:false добавляет один `type:"skill"` с ID collision-skill, name `Late skill`, text `LATE_SKILL\n`, без нового модельного запроса.

Дополнительный небольшой профиль с другими собственными command/skill ID и тем же правилом замещения подтверждает независимость от fixture-имён. Неизвестные собственные имена дают соответствующие typed 404.

**EP05. Порядок и cleanup.** Подтвердить реальный запрос модели, затем idle, затем финальную history с обязательным 200. Не принимать 503 и не повторять POST для сокрытия сбоя. PA watchdog применяется к отдельной положительной операции. Штатный close и исчезновение заранее зафиксированного bridge-профиля до собственной уборки имеют общий срок ≤10 с.

Из продуктового `rust/e2e`

```text
python3 -m unittest discover -s tests/skill-priority -p 'test_*.py' -v
```

Без SQL, shell interpolation, внешних действий и вызовов браузера.
