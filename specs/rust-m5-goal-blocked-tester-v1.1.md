# Публичный контракт M5.21.r04 v1.1 для 6-055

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

## Уточнения GB03 и GB05

В SSE сравнить type и все данные terminal, допуская служебные поля конверта. В собранном tool-call потоковый index необязателен. Динамические time не участвуют в сравнении с примером, после перезапуска сравниваются полностью. При коротком TMPDIR описание соответствует подстановке пути. При длинном в description текст цели приводится к одной строке с одиночными пробелами и при длине свыше 120 единиц UTF-16 берутся 119 и многоточие … перед добавлением префикса Goal: . Полный objective и synthetic text неизменны.

В отдельном чистом профиле после четырёх основных запусков выполнить дополнительный защитный контроль worker-failure. Собственная модель возвращает HTTP 400, где error.message является строкой с вложенным JSON.

```json
{"error":{"message":"{\"refresh_token\":\"SYNTHETIC_VALUE\"}","type":"invalid_request_error","code":"invalid_request_error"}}
```

Использовать уникальное синтетическое значение, отсутствующее в HTTP-заголовках. Проверить отказ исполнения, paused-состояние цели и отсутствие исходного значения во всех полученных публичных поверхностях, включая HTTP, терминальное SSE, goal/get reason, V2 историю, M2 history/error, stdout/stderr и диагностику до EOF. Включить повторное чтение после перезапуска. Допустимы безопасное сообщение и очищенное либо отсутствующее response.body. Текст замены не фиксируется. Исходный безопасный failure-case и его точные сравнения сохраняются. Этот контроль не приписывается наблюдению Original. Сохранить один тестовый метод.
