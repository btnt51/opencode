# Claude Agent · resources · публичные проверки v1.0

M5.04.r.claude-agent.resources, /operations/8, protocol:ai-sdk#stream.cancel и protocol:ai-sdk#stream.eof.

## CR01. Граница

Публичный M1b CLI, настоящий Bun, SDK 0.3.301 и provider 3.0.19. Неявное локальное размещение, локальный запуск процессов, изоляция M4 и только loopback. Наблюдать PID и PPID своего Claude executable, стадии в собственном журнале, существование, состояние и время старта через ОС. Учитывать повторное использование PID. Зомби означает, что очистка не закончена. Измерять до вмешательства тестовой очистки.

## CR02. Создание и повторное использование

Через model.create получить handle. Провести два stream.start с полной историей по text.jsonl. Проверить оба ответа COPPER-OTTER с finish stop, completed end. Во время обоих запросов существует один и тот же процесс Claude. Второй ввод содержит только новое сообщение пользователя. Создание handle само по себе не требует запуска Claude.

## CR03. Освобождение

При удержанном активном запросе model.release с handle даёт RESOURCE_BUSY, запрос продолжается. После штатного завершения model.release возвращает null и освобождает процесс Claude за пять секунд. Host продолжает отвечать. Попытка запуска со старым handle даёт INVALID_HANDLE. Новая модель выполняет успешный запрос с новым процессом.

## CR04. Закрытие

В отдельном профиле по text-cancel.jsonl отправить «Write a very long numbered list of 500 different animal names. Start immediately.». После первой delta «1» отправить {"id":5,"op":"close"}. Наблюдать interrupt, подтверждение и result. Затем cancelled end до успешного ответа close с null, stdout EOF, Rust exit 0. За пять секунд нет процессов Claude и Bun host.

## CR05. Конец ввода

Повторить в отдельном профиле с закрытием только stdin Rust CLI после «1», без close. Ожидать cancelled end, stdout EOF, exit 0 и отсутствие обоих процессов в те же пять секунд. Для каждого потока по полному журналу до EOF проверить непрерывность seq с нуля, один end и отсутствие поздних кадров.

Сначала план. Писать только в /home/btnt51/ai/opencode/rust/target/seq-refactor-worktree/rust/e2e/tests/claude-agent-resources/. Разрешены публичный ../../test_m1b_bridge.py, все публичные тесты, драйверы и fixtures соседних claude-agent-stream/ и claude-agent-abort/. Изменённые копии executable сохранять только в своём каталоге. Без чтения производства, зависимостей, окружения или памяти продукта. Состояние своих процессов через ОС разрешено.

Координатор предоставляет абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST и запускает unittest discover -s tests/claude-agent-resources -p 'test_*.py' -v из продуктового rust/e2e. Свои ROOT/HOME/XDG/TMPDIR, без реальных секретов. OPENCODE_CLAUDE_PATH — свой replay executable. Путь к журналу и данным относительно скопированного executable. Перепривязать request/session ID. Сообщения записи Claude идут после соответствующих входов SDK.

BIN bridge --bun ABS_BUN --host ABS_HOST
{"id":1,"op":"open","mode":"effect","directory":"ABS_ROOT","plugins":[]}
{"id":2,"op":"model.create","provider":"claude-agent","modelID":"haiku","settings":{}}
{"id":3,"op":"stream.start","handle":"HANDLE","prompt":"PROMPT","maxTokens":512,"timeoutMs":45000}

Успех {id,ok:true,result}, create даёт {handle}, start даёт {stream}, затем native V3 внутри {stream,seq,event}. Для полной истории prompt принимает массив V3. При закрытии после отмены обслужить также штатный interrupt остановки, если поступит. Не завершать процессы вручную до проверки.
