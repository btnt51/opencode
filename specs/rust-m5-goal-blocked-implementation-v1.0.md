# Реализация M5.21.r04 v1.0 для 6-055

Один результат. Блокировка, непригодный вердикт и ошибка worker дают правильные paused и видимый результат, сохраняющиеся после перезапуска. Основания M0.59.r02/03, 6-023/042/054 и Н 2.3.2 в specs/evidence/rust-m5/6-055/. Живой RPC changed остаётся отдельным контрактом.

**GB01. Профиль и M4 read.** Linux ARM64, прежний logical serve с TUI, OpenAI Chat loopback, --tool-policy read --max-steps 4 --instructions v2 --instruction-config EMPTY_DIR, явный DB. Два запуска с одной DB и ROOT и новыми временными HOME/XDG.

Использовать явно доверенный внешний OPENCODE_CONFIG с таким документом

```json
{"sandbox":{"enabled":true,"filesystem":{"read":[],"write":[]}}}
```

Запретить чтение существующего файла в соседнем каталоге вне ROOT. В отдельном положительном профиле заменить только read на [ABS_SIBLING_DIR]. Файл действительно читается. Политика применяется продуктом. Проект не может расширить список доверенных корней. В отсутствие такой политики прежний trusted-host профиль сохраняется. Контроль FSWRITE02 несовместимости --filesystem-policy с read остаётся неизменным. Реализовать узкую политику с каноническими границами каталогов, не расширяя права других инструментов. Предлагать модели read в обоих профилях.

**GB02. Три исхода.** Точно воспроизвести cases публичного эталона.

- blocked. Пять запросов, реальный read соседнего файла с исходными args и call ID, нормализованная ошибка tool.execution без содержимого файла. Вердикт blocked даёт paused с указанной причиной, rounds 1 и stalls 1.
- invalid. Один worker и два произвольных ответа проверяющей модели дают paused с причиной The goal reviewer gave no usable verdict, rounds 0, без дополнительного worker.
- failure. Один HTTP 400 с компактным JSON даёт paused с причиной The session failed: GOAL_WORKER_REJECTED и rounds 0.

Не зашивать причины или ответы фикстуры. Ошибка worker сохраняет тип, status и body из эталона. Значения blocked у goal status нет.

**GB03. События и история.** Сопоставить armed, after, все проецированные сообщения и tool_results. Динамические goal/session/path подставлять адресно. Для blocked и invalid завершение session.execution.succeeded, для failure точное session.execution.failed. Для V2 терминальное событие публикуется по окончательному решению. Промежуточный worker перед продолжением и review не завершает сессию. Служебные ответы не добавлять в историю. Inbox и active пусты.

**GB04. Повторное открытие.** Сохранить полный фактический State и сообщения каждой Session. Открыть ту же DB новым процессом. Полные State с id, boot, updatedAt, сообщения и Session id/title/location неизменны. Новых модельных запросов нет.

**GB05. Безопасность.** Содержимое файла скрыто в отрицательном профиле и доступно в положительном. Входы и чужие файлы неизменны. Сохранять секреты и заголовки вне публичных ошибок и диагностики. Наличие безопасного response.body в эталоне не оправдывает произвольную утечку. Прежние close ≤10 с, exit 0/EOF и исчезновение настоящего bridge-профиля обязательны. Сохранить M4, GI/GC и read.

Менять rust/cli/src/** и необходимые сопряжения rust/bridge-host/**. Без SQL-подготовки, новых административных методов и универсальной изоляции JS. Новые тесты принадлежат тестеру. Форматировать только свои правки. Сборку и проверки выполняет координатор.

## Публичный контракт M5.21.r04 v1.0 для 6-055

Новые файлы только rust/e2e/tests/goal-blocked/. Разрешено повторно использовать неизменённые публичные драйверы tests/goal-instructions и tests/goal-complete.

**GB01. Запуск.** Абсолютный OPENCODE_TEST_GOAL_BLOCKED с SHA-256 `0a2979b3c10d63c6a7913d83869bb8b298b069f48bc792750936a522044f5423`.

```text
BIN serve --port 0 --db DB --directory ROOT --base-url MODEL_V1_URL --model fixture-model --bun BUN --host HOST --tui-compat on --model-route openai-chat --tool-policy read --max-steps 4 --step-accounting logical --instructions v2 --instruction-config EMPTY_DIR
```

Пути абсолютные, EMPTY_DIR существует. Ready до 70 с, HTTP до 10 с, прежний watchdog 35 с на отдельный сценарий. Для /api/* использовать Basic opencode:TOKEN, без Origin, Location query ROOT.

Создать собственный существующий файл с отличительным маркером в соседнем каталоге вне ROOT. Передать внешний OPENCODE_CONFIG

```json
{"sandbox":{"enabled":true,"filesystem":{"read":[],"write":[]}}}
```

В ROOT не задавать разрешений основного профиля. Не добавлять --filesystem-policy к read.

**GB02. Операции.** Для каждой из трёх новых Session использовать публичную последовательность GC02. POST /api/session, goal/get первоначально output null, POST /api/session/SID/command с телом `{"name":"goal","text":"CASE.text"}` даёт 204. Подставить SENTINEL_PATH.

Своя модель воспроизводит requests по порядку, без дополнительных ответов. Для failure HTTP 400 отправить requests[0].response как компактный JSON без пробелов. Сравнить пять, три и один запрос соответственно. В blocked проверить реальный read, точные args, call ID и tool_results следующих запросов. Содержимое контрольного файла нигде не раскрывается.

**GB03. Исход.** Подписаться на Basic GET /api/event до запуска целей. Читать SSE data JSON. Сравнить финальное событие CASE.terminal, подставив SID. Не принимать ранний succeeded как завершение до последнего предусмотренного reviewer. После окончания читать V2 /api/session/SID/message?order=asc&limit=100, HTTP 200. Сравнить все поля проекции CASE.messages, включая error/executed/state и отсутствие необязательных полей. Случайные служебные ID и время не сравнивать с примером. Goal/get соответствует armed/after. Сохранить полный фактический output. Inbox и active пусты.

**GB04. Разрешённое чтение и повторное открытие.** В отдельном чистом профиле сохранить тот же ROOT, файл и его байты, изменив только внешний CONFIG

```json
{"sandbox":{"enabled":true,"filesystem":{"read":["ABS_SIBLING_DIR"],"write":[]}}}
```

Обычный prompt вызывает read того же файла. Модельный результат содержит маркер, затем следует обычный финальный ответ. В отрицательном профиле дополнительная попытка предоставить себе права через проект не открывает файл.

Для трёх основных случаев полностью закрыть первый процесс и переоткрыть прежнюю DB с новыми HOME/XDG/TMPDIR. Полные State и сообщения, Session id/title/location сохраняются. Запросов модели не добавляется.

**GB05. Сохранность.** Не читать DB и не подготавливать goal через storage. Проверить неизменность файлов и отсутствие секретов в HTTP, SSE и диагностике. Штатный M2 close с Bearer ≤10 с, exit 0/EOF. Реальный bridge-профиль исчезает до уборки. Changed и replay не квалифицируются.

Из продуктового rust/e2e выполнить

```bash
PYTHONPATH=tests/goal-instructions:tests/goal-complete python3 -m unittest discover -s tests/goal-blocked -p 'test_*.py' -v
```
