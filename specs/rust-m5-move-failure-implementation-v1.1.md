# Реализация M5.19.r04 v1.1

Зависимости r03 и M4 приняты. Цель MF01–MF05 — отказ move сохраняет Session, ранее принятый ввод и чужие файлы. Последующее выполнение продолжается в SOURCE.

**MF01–03.** Для двух ошибок передаются абсолютные пути файла и отсутствующего назначения. Не пытаться канонизировать несуществующий путь. К для 2.3.2 в `packages/core/src/session/move.ts` проверяет назначение до admission. Различать отсутствие пути и обычный файл. Сохранить M3 placement/admission и границы доступа M4. Не ослаблять M3-ошибки для иных условий. Неизвестная Session — отдельный случай.

**MF04–05.** Выполняется именно ранее принятый ввод через PATCH inbox. Использовать текущие механизм исполнения и путь продолжения. Не требовать удаления общей Location или создавать фиктивные owned-ресурсы ради уборки. Recovery/source loss, добавление workspaceID, кластеризация и общий перенос файлов исключены.

Менять production только в `rust/cli/src/` продукта. Тесты пишет отдельный тестировщик. Применяется [Н 2.3.2](evidence/rust-m5/6-041/reference.json.gz) с SHA-256 `f47b6b983387782b6e9914688d3942e96ed6829a2be1f995dd0704ed18d2cb77`. Новый запуск Original не нужен. Повторить две прежние проверки M3 без изменений.

**Уточнение MF02/MF04.** В GET inbox текст находится в `data[0].payload.text`, а идентификатор в `data[0].id`. Н 6-041 подтверждает пользовательскую последовательность второго запроса и порядок истории из публичного задания. Сохранение сообщения assistant между двумя вводами во втором запросе проверяется по К сохранения модельного контекста. Н не содержит полного массива сообщений на проводе.

## Публичный контракт M5.19.r04 v1.1

Проверить отказ назначения для известной Session, сохранность состояния и продолжение. Новые файлы только `rust/e2e/tests/move-failure/`. Можно переиспользовать неизменённый публичный драйвер skill-parameters.

**MF01. Запуск.** Создать собственные канонические SOURCE и DEST с контрольными файлами. `DEST/target.txt` существует как обычный файл, `DEST/missing` отсутствует. Сохранить набор файлов и их байты.

```text
BIN serve --port 0 --db ABS_DB --directory SOURCE --base-url LOOPBACK_V1_URL --model move-model --bun BUN --host HOST --tui-compat on --model-route openai-chat --tool-policy none --max-steps 2 --step-accounting logical --instructions v2 --instruction-config EMPTY_DIR
```

Предоставленные BIN/BUN/HOST абсолютные. EMPTY_DIR — существующий пустой каталог. Собственные HOME/XDG/TMPDIR. `OPENCODE_RUST_HTTP_TOKEN` состоит из 32–128 букв/цифр. Ready с URL ≤70 с. Для `/api/*` использовать Basic `opencode:TOKEN`, без Origin. HTTP timeout 10 с.

Локальная модель принимает `/v1/chat/completions`, сохраняет запросы и отвечает корректным SSE с текстом `FIRST_DONE`, затем `QUEUED_DONE`, finish `stop`, `[DONE]`. Инструменты и внешние действия не запрашиваются.

**MF02. Подготовка.** POST `/api/session` с собственным title → 200, SID из `data.id`. Выполнить POST `/api/session/{sid}/prompt`.

```json
{"text":"MOVE_FIRST"}
```

Ожидается 200. Дождаться реального запроса модели и ответа `FIRST_DONE`. До чтения истории подтвердить `/api/session/active` с `data:{}`.

Затем выполнить POST prompt.

```json
{"text":"MOVE_QUEUED","delivery":"queue","resume":false}
```

Ожидается 200. GET `/api/session/{sid}/inbox` возвращает в `data` единственный ожидающий элемент.

```json
{"id":"ITEM","sessionID":"SID","time":{"created":123},"type":"user","payload":{"text":"MOVE_QUEUED"},"delivery":"queue"}
```

Проверить `data[0].payload.text`. Сохранить `data[0].id` для PATCH. ID и время динамические. Проверить типы и связь с Session. Корневое поле `text` не требуется. Запрос модели пока только один.

**MF03. Отказы.** Снять полные ответы GET Session, `/message?order=asc&limit=100`, `/inbox`, `/api/session/active`. Выполнить два POST `/api/session/{sid}/move` с `{"directory":"ABS_PATH"}`.

| directory | HTTP | Точный JSON |
|---|---:|---|
| абсолютный `DEST/missing` | 400 | `{"_tag":"InvalidRequestError","message":"Directory does not exist: ABS_MISSING"}` |
| абсолютный `DEST/target.txt` | 400 | `{"_tag":"InvalidRequestError","message":"Not a directory: ABS_FILE"}` |

Подставить собственные абсолютные пути. После **каждого** отказа все снятые ответы, число запросов модели и файловый снимок прежние. Путь missing не создан. Не использовать неизвестный SID.

**MF04. Сохранённый ввод выполняется.** PATCH `/api/session/{sid}/inbox/{id}`

```json
{"delivery":"steer"}
```

Ожидается 204 с нулевым телом. Дождаться второго запроса модели, затем idle и истории 200. Во втором запросе модели сообщения переписки идут в таком порядке.

```json
[{"role":"user","content":"MOVE_FIRST"},{"role":"assistant","content":"FIRST_DONE"},{"role":"user","content":"MOVE_QUEUED"}]
```

Каждое из трёх сообщений встречается ровно один раз. Системные сообщения допустимы. В GET истории проверить относительный порядок MOVE_FIRST, FIRST_DONE, MOVE_QUEUED, QUEUED_DONE. Между ними допустимы записи `type:"idle"`.
 В истории user определяется `type:"user"` и полем `text`, assistant — `type:"assistant"`, `content:[{"type":"text","text":"…"}]`, `finish:"stop"`. Сохранены `FIRST_DONE` и `QUEUED_DONE`, Session SID/title/location SOURCE прежние, inbox пуст. Не требовать `itemID` у assistant. Контрольные файлы неизменны.

**MF05. Запуски и закрытие.** Из `rust/e2e`

```text
python3 -m unittest discover -s tests/move-failure -p 'test_*.py' -v
PYTHONPATH=tests/m3-control-admission python3 -m unittest -v test_control_admission.ControlAdmission.test_non_git_identity_trim_and_rejected_destinations
PYTHONPATH=tests/m3-move-control python3 -m unittest -v test_move_control.MoveControl.test_v2_move_cancellation_errors_and_invalid_destinations
```

Для прежних проверок использовать их существующие параметры окружения и ожидания без изменений. Watchdog каждого нового модельного сценария 35 с. Штатный Native close ≤10 с, exit 0. Фактически созданный bridge-профиль исчезает до собственной уборки TMPDIR. Преждевременный выход недопустим. После close повторно сверить файлы. Удаление SOURCE/DEST продуктом не ожидается.
