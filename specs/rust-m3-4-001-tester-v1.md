# Публичное задание тестировщику 4-001, версия 1.0

До изменений вернуть план тестов. Linux ARM64, временные профили и локальный тестовый провайдер. Координатор передаёт путь и хеш бинарника, BUN/HOST и синтетические данные авторизации.

| ID | Публичный критерий |
|---|---|
| DA-R01 | Новый prompt принимается долговременно до исполнения. |
| DA-R02 | Ошибка записи исключает приём и исполнение данного ввода. |
| DA-R03 | Штатное enqueue-событие относится к долговременному вводу и предшествует событиям его исполнения. |
| DA-R04 | Сохраняются текущие ответы и валидация, ранее принятый ввод доступен после повторного открытия. |

Запуск JSONL через opencode-rust agent --db ABS --directory ABS --base-url LOOPBACK --model TEST --bun BUN --host HOST. HTTP использует serve с --port 0 --tui-compat on. Готовность — m2a/2 и m2b/2 соответственно.

- Для JSONL и авторизованного POST /experimental/m2/command передать session.create с sessionID, затем session.prompt с sessionID, itemID, text и необязательным resume. Успех возвращает sessionID и itemID с исходным ID запроса.
- Для V2 создать сессию через POST /api/session с location.directory, подписаться на /api/event и вызвать POST /api/session/:sid/prompt с id и text. Ожидать 200 с data.id, sessionID, time.created, type=user, payload.text и delivery=steer.
- На свежих профилях проверить omit resume и resume:true. Для нового ID admit-A и текста durable-A провайдер получает этот ввод. SSE session.inbox.enqueued содержит нужные sessionID, inboxID, item и идентичность события, его порядок предшествует событиям исполнения этого prompt.
- На отдельном профиле resume:false оставляет ввод в GET /api/session/:sid/inbox. После reopen проверяются те же ID и payload. Независимые квитанции координатора до остановки и после reopen содержат sessionID, itemID, committed, enqueueCount, eventID, seq и text. Для успешного приёма идентичность стабильна, enqueueCount равен одному.
- Для отказа записи координатор готовит управляемый изолированный профиль после readiness. Проверить публичную ошибку, отсутствие enqueue, вызова провайдера и исполнения для отвергнутого ID. Квитанция должна показать committed=false, enqueueCount=0. После снятия отказа новый контрольный ввод исполняется.
- Пустой текст и невалидный resume отвергаются без приёма и исполнения. Завершить все принадлежащие сценарию процессы, дождаться выхода и очистить временные профили.

Внешнее наблюдение устанавливает порядок событий, работу провайдера и устойчивость состояния при reopen. Оно не измеряет момент входа в планировщик.

Тесты размещать в rust/e2e/tests/m3-durable-enqueue/. Использовать публичные интерфейсы, не читать реализацию и внутренние схемы. Команда из rust/ — PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s e2e/tests/m3-durable-enqueue -p 'test_*.py' -v. Перед записью ознакомиться с .opencode/skills/unit-tests/SKILL.md. Вернуть число тестов, коды возврата, длительность и границы доказательства.
