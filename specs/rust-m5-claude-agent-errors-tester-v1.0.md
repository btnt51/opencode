# Claude Agent · errors · публичные проверки v1.0

M5.04.r.claude-agent.errors, /operations/6, protocol:ai-sdk#provider.error.

## CE01. Окружение

Настоящий Bun, SDK 0.3.301 и provider 3.0.19. Неявное локальное размещение, локальный запуск процессов, профиль M4 и только loopback. Публичный JSONL CLI и собственный исполняемый файл Claude Code. Синтетические данные без внешнего API.

## CE02. Отказ провайдера

Дождаться настоящего initialize, ответить с перепривязанным request_id. После единственного user воспроизвести сообщения Claude из billing-error.jsonl в исходном порядке. Сохранить ошибку assistant и результат с subtype="success", is_error=true, api_error_status=400. Добавить в diagnostic assistant text и result.result уникальный тестовый секрет. После result выдать записанное session_state_changed idle до ожидания следующего входа. Программа продолжает читать stdin, на штатный interrupt отвечает success с актуальным id и завершается по EOF. Не имитировать отказ аварийным выходом, таймаутом или отсутствием SDK.

## CE03. Публичный результат

После ответа start со stream ожидается stream-start и ровно один terminal
{"type":"end","status":"failed","error":{"code":"STREAM_FAILED","message":"Stream failed"}}

Диагностика не попадает в текст ответа. Нет finish, completed end или TIMEOUT. Нет тестового секрета, authToken, тела отказа или трассировки в stdout и stderr. Один start даёт один запуск и ровно один пользовательский ввод до закрытия, без повтора. Штатный interrupt не считается повтором.

## CE04. Закрытие

После failed end отправить close. За пять секунд дождаться успешного ответа с null, stdout EOF и exit 0. Проверить полный журнал до EOF. Все кадры {stream,seq,event} с непрерывным seq от 0, ответ start до событий. Единственный end является последним кадром потока. Подтвердить по журналу своего executable передачу фактического отказа и idle и отсутствие лишних запусков и запросов.

Сначала план. Тесты писать только в /home/btnt51/ai/opencode/rust/target/seq-refactor-worktree/rust/e2e/tests/claude-agent-errors/. Разрешены публичный ../../test_m1b_bridge.py, все файлы публичных сценариев и fixtures соседних claude-agent-stream/ и claude-agent-resources/, /tmp/e6s2-public-recordings/{billing-error,startup}.jsonl. Использовать переносимую локальную fixture. Инициализацию взять из разрешённых записей. Производство и зависимости не читать. Свои ROOT/HOME/XDG/TMPDIR. OPENCODE_CLAUDE_PATH указывает на собственный executable. Журнал и fixture относительно скопированного executable. Использовать отдельные синтетические маркеры для настройки и ошибки. Подстановка PUBLIC_BILLING_FAILURE вместо текста входа из записи разрешена.

BIN bridge --bun ABS_BUN --host ABS_HOST
{"id":1,"op":"open","mode":"effect","directory":"ABS_ROOT","plugins":[]}
{"id":2,"op":"model.create","provider":"claude-agent","modelID":"haiku","settings":{"authToken":"UNIQUE_SYNTHETIC_SECRET"}}
{"id":3,"op":"stream.start","handle":"RETURNED_HANDLE","prompt":"PUBLIC_BILLING_FAILURE","maxTokens":512,"timeoutMs":45000}
{"id":4,"op":"close"}

Успех {id,ok:true,result}, create даёт {handle}, start даёт {stream}. Координатор предоставляет абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST и запускает unittest discover -s tests/claude-agent-errors -p 'test_*.py' -v из продуктового rust/e2e. Кандидата самому не запускать.
