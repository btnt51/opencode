# Реализация M5.17.r02 v1.0

Текущий результат ограничен 6-035. Продуктовое дерево rust/target/seq-refactor-worktree, ветка epic-six.

**PA01. Основания и область.** Использовать pinned 2.3.2 и Н specs/evidence/rust-m5/6-035/reference.json.gz. Публичный эталон public.json в том же каталоге содержит 44 случая, из них 36×400, 2×404, 6×204. Классифицировать по http независимо от названия группы сборщика. Нового Original не требуется.

**PA02. Публичные операции.** Реализовать существующие маршруты

```text
POST /api/session/{sid}/command
POST /api/experimental/session/{sid}/skill
```

Command принимает name, text, необязательные delivery/files/agents/skills. Skill принимает id, resume. Валидация, сообщения ошибок и различие отсутствующего поля/null соответствуют публичному эталону. В частности, delivery:null и resume:null допустимы. Первоначальное предположение об их отклонении заменено наблюдением.

**PA03. Настоящее принятие.** Использовать выбранные определения из действующего каталога 6-017 и реальный Native Session admission. Не имитировать успешный 204 записью только в TUI-проекцию. Команды с постоянным безопасным template запускают обычное выполнение. Skill resume:false сохраняет skill-сообщение без выполнения. При resume:null оно сохраняется с реальным запуском модели. Поддержка не ограничивается именами fixture.

**PA04. Отказ без изменений.** Все 400/404 происходят до admission. Сообщения, inbox, active и число модельных запросов сохраняются относительно непосредственно предшествующего снимка. Не ослаблять проверку HTTP history и не принимать 503. Пустая строка имени проходит типовую проверку и даёт точный not-found.

**PA05. Пути и границы.** Production только rust/cli/src/. Конфигурация и состояние принадлежат Rust. Тесты только rust/e2e/tests/skill-parameters/, у другого исполнителя. Разрешено повторно использовать неизменённые публичные HTTP-драйверы WL/WC и discovery. r02 не квалифицирует placeholder rendering, shell interpolation, смену agent/model, subagent, сложные вложения, приоритеты или полный invocation lifecycle r03–05. Сохранить M4, discovery и обычные prompt-regressions. Не добавлять диагностический validate endpoint и не читать evidence из runtime.

Исполнитель выполняет только cargo fmt --all из рабочего каталога /home/btnt51/ai/opencode/rust/target/seq-refactor-worktree/rust. При первой неуспешной проверке остановиться и сообщить координатору. Остальные проверки выполнит координатор.

## Публичный контракт M5.17.r02 v1.0

Псевдоним 6-035.

**PA01. Входы.** Писать только rust/e2e/tests/skill-parameters/. Координатор предоставляет абсолютные runtime-пути OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST и OPENCODE_TEST_PARAMS_CASES с SHA-256

```text
1de3a435bb05de28572dbb08badfa9b972e84e812ddac04c076f47277da2adfd
```

Это JSON-массив 44 записей {operation,case,payload,http,body}. Разрешено копировать безопасный файл в тестовый каталог, проверяя SHA. Обязательны все записи, включая 204 с названиями delivery_null и resume_null.

**PA02. Профиль.** Собственные ROOT, HOME/XDG/TMPDIR, БД и loopback-модель. Внешний OPENCODE_CONFIG

```json
{"commands":{"fixture-params":{"template":"PARAMETERS_ACCEPTED"}}}
```

В собственном OPENCODE_CONFIG_DIR/skills/params-one/SKILL.md

```markdown
---
name: Param skill
description: Param validation fixture
---
PARAM_SKILL_BODY
```

Последняя строка заканчивается LF. ROOT пустой. INSTRUCTIONS — существующий пустой каталог.

```text
BIN serve --port 0 --db ABS_DB --directory ABS_ROOT --base-url LOOPBACK_V1_URL --model fixture-model --bun BUN --host HOST --tui-compat on --model-route openai-chat --tool-policy none --max-steps 2 --step-accounting logical --instructions v2 --instruction-config ABS_INSTRUCTIONS
```

Прежний синтетический HTTP token. Для /api/* используется Basic base64(opencode:TOKEN). Ready ≤70 с. Через GET /api/command и /api/skill подтвердить выбранные записи до invocation. Допустимо импортировать собственные неизменённые публичные драйверы WL/WC и discovery.

Модель отвечает только SSE-текстом PARAMS_DONE, finish_reason "stop" и [DONE]. Никаких tool calls или внешних действий.

**PA03. Точные ответы.** Создавать настоящие Session через POST /api/session, ID брать из data.id. Для каждой записи

```text
command → POST /api/session/{sid}/command
skill   → POST /api/experimental/session/{sid}/skill
```

Передавать JSON точно из payload. Для payload null отправить байты null. Тело обязательно.

Сравнивать status и body с эталоном. Для 400/404 разобрать JSON и сравнить все поля, типы и точные строки, включая LF/пробелы в message. Порядок ключей несущественен. Boolean не равен number. Для 204 читать сырые байты и требовать нулевую длину. JSON-строка "", null и {} не подходят.

**PA04. Побочные эффекты.** 38 отклонённых случаев удобно выполнить первыми на существующей idle Session. До и после каждого сравнить публичные ответы

```text
GET /api/session/{sid}/message?order=asc&limit=100
GET /api/session/{sid}/inbox
GET /api/session/active
```

и счётчик запросов синтетической модели. Изменений нет.

Шесть успешных случаев выполнять на свежих Session.

- Четыре command дают реальный запрос модели и сохранённый обычный user/assistant результат.
- resume_null сохраняет сообщение type "skill", skill "params-one", name "Param skill", text "PARAM_SKILL_BODY\n" и действительно вызывает модель.
- skill_deferred сохраняет такое же skill-сообщение, без нового модельного запроса. Inbox пуст и active свободен.

Для автоматически выполняемых случаев сначала подтвердить реальный запрос модели, затем освобождение active и только потом финальную history с обязательным HTTP 200 и assistant finish "stop", текст PARAMS_DONE. Не требовать у assistant itemID. Точный rendered command text здесь не сравнивается.

Добавить минимальный положительный контроль с другим собственным command name и skill ID из того же каталога. Прежние fixture-имена не являются единственными допустимыми.

**PA05. Сроки и cleanup.** HTTP timeout 10 с. Общий watchdog ожидания положительного исхода 35 с ограничивает только тест. Не повторять POST после неожиданного ответа. Штатный close даёт успешный ответ, exit 0 и исчезновение заранее зафиксированных обычных каталогов TMPDIR/opencode-rust-bridge-* до собственной уборки, общий срок ≤10 с.

Из продуктового rust/e2e выполнить

```text
python3 -m unittest discover -s tests/skill-parameters -p 'test_*.py' -v
```

Без SQL, чтения production и новых требований к Rendering/Invocation/Errors.
