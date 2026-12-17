# Публичный контракт M5.21.r03 v1.0 для 6-054

Новые файлы только rust/e2e/tests/goal-complete/. Разрешено повторно использовать неизменённый публичный драйвер tests/goal-instructions/.

**GC01. Входы и запуск.** Абсолютный OPENCODE_TEST_GOAL_COMPLETE указывает на публичный JSON, SHA-256 `d475a947110fe31e362ef9824140c1af2f83ab3e347c4d5881e657fd9cbb6f9b`. Также предоставлены прежние OPENCODE_TEST_GOAL_INSTRUCTIONS, BIN/BUN/HOST и зависимости публичного драйвера.

```text
BIN serve --port 0 --db DB --directory ROOT --base-url MODEL_V1_URL --model goal-model --bun BUN --host HOST --tui-compat on --model-route openai-chat --tool-policy none --max-steps 4 --step-accounting logical --instructions v2 --instruction-config EMPTY_DIR
```

Пути абсолютные, EMPTY_DIR существует. Два запуска с одной DB, ROOT и настройками, новые HOME/XDG/TMPDIR. Ready ≤70 с, HTTP ≤10 с, выполнение ≤35 с как прежде. Для /api/* использовать Basic opencode:TOKEN, без Origin, Location query ROOT.

**GC02. Публичная операция.** Создать новую сессию через POST /api/session с прежней схемой, например

```json
{"id":"SID","title":"Goal completion","location":{"directory":"ROOT"}}
```

HTTP 200, .data.id совпадает с SID. POST /api/rpc/opencode.goal/get с телом `{"input":{"sessionID":"SID"}}` первоначально возвращает HTTP 200 и output равный null. Затем POST /api/session/SID/command с телом

```json
{"name":"goal","text":"  “Make <CI> & ${feedback} pass”  "}
```

HTTP 204, пустое тело. Своя модель выполняет ровно четыре запроса из requests. Полные non-system messages соответствуют kickoff-continue прежней фикстуры. Удержав первый ответ, можно подтвердить armed через goal/get. Финальный goal/get содержит все поля after и динамические id, boot и updatedAt. Сохранить фактические непустые строки id и boot и числовой updatedAt.

**GC03. Результат.** После завершения active читать GET /api/session/SID/message?order=asc&limit=100, HTTP 200, .data — массив. Сравнить проекцию messages по всем указанным полям и порядку. GOAL_ID заменить фактическим id. Проверять отсутствие description у продолжения и отсутствие reviewer JSON и инструкций в истории. Inbox пуст, active .data равен {}. Сохранить полный фактический массив сообщений и Session id/title/location.

**GC04. Повторное открытие.** Штатно закрыть первый процесс. Запустить новый на той же DB. После клиентского подтверждения регистрации goal RPC прочитать ту же Session. Полный goal output и полный массив сообщений точно равны сохранённым, включая все динамические идентификаторы и времена. Session id/title/location те же, inbox и active пусты. Счётчик модели остаётся четырьмя вплоть до закрытия второго процесса.

**GC05. Закрытие.** Не читать или изменять DB напрямую. Проверить неизменность входов. Каждый M2 close использует прежнюю Bearer-аутентификацию, даёт успешный null, exit 0/EOF и cleanup ≤10 с. Зафиксированный реальный bridge-профиль исчезает до уборки TMPDIR. Повторное чтение является обязательным доказательством состояния. Доставка changed и replay проверяются отдельно.

Из продуктового rust/e2e выполнить

```bash
PYTHONPATH=tests/goal-instructions python3 -m unittest discover -s tests/goal-complete -p 'test_*.py' -v
```
