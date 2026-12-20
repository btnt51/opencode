# Claude Agent · abort · публичные проверки v1.0

M5.04.r.claude-agent.abort, /operations/5, protocol:ai-sdk#stream.cancel. Публичный JSONL CLI.

## CA01. Локальный запуск

Настоящий Bun, Claude Agent SDK 0.3.301 и provider 3.0.19. Неявное локальное размещение, локальный запуск процессов, профиль M4 и только loopback. Воспроизведение протокола Claude Code с OPENCODE_CLAUDE_PATH. Без реальных ключей.

## CA02. Активная отмена

После native text-delta «1» отправить stream.cancel. За пять секунд ожидать единственный {type:"end",status:"cancelled"}, затем {id:CANCEL_ID,ok:true,result:null}. Непрерывная seq с нуля. Кадры отменённого потока после end, включая finish и text, недопустимы.

## CA03. Прерывание и продолжение

Удержать result после подтверждения interrupt. До завершения прерванного запроса успешного ответа на cancel быть не должно. Отпустить result в пределах общего пятисекундного окна. После отмены запустить второй поток на том же handle с полным прежним prompt, частичным assistant text «1» и новым user «Continue». Во втором свежем профиле повторить без partial assistant. Требуются один запуск Claude и ровно два пользовательских входа, второй содержит только Continue. Во втором потоке ожидать COPPER-OTT, ER, finish с finishReason.unified=stop, затем completed end.

## CA04. Границы

Неизвестный поток, повторная отмена и cancel уже успешно завершённого потока дают {id,ok:false,error:{code:"INVALID_HANDLE",message:"Unknown stream"}} без нового interrupt или terminal и без влияния на активный поток. Проверить все кадры вплоть до close, null reply, EOF, exit 0.

Сначала план. Писать только в /home/btnt51/ai/opencode/rust/target/seq-refactor-worktree/rust/e2e/tests/claude-agent-abort/. Публичный драйвер ../../test_m1b_bridge.py, тесты соседней claude-agent-stream и данные /tmp/e6s2-public-recordings/{text-cancel,text}.jsonl разрешены. Производство и зависимости не читать. Собственные ROOT/HOME/XDG/TMPDIR. Координатор предоставляет OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST и запускает unittest discover -s tests/claude-agent-abort -p 'test_*.py' -v из продуктового rust/e2e. Кандидата самому не запускать.

BIN bridge --bun ABS_BUN --host ABS_HOST
{"id":1,"op":"open","mode":"effect","directory":"ABS_ROOT","plugins":[]}
{"id":2,"op":"model.create","provider":"claude-agent","modelID":"haiku","settings":{}}
{"id":3,"op":"stream.start","handle":"HANDLE","prompt":[{"role":"user","content":[{"type":"text","text":"Write a very long numbered list of 500 different animal names. Start immediately."}]}],"maxTokens":512,"timeoutMs":45000}
{"id":4,"op":"stream.cancel","stream":"RETURNED_STREAM"}

Включить переносимую fixture. В своём executable пропускать metadata/spawn, привязать request/session ID, выдавать записанные ответы на соответствующий ввод SDK. Перепривязать второй записанный user text к Continue. Управлять задержкой result средствами executable. Чистое окружение, путь к fixture рядом с executable. Проверять итоговый полный журнал без подмены короткой паузой.
