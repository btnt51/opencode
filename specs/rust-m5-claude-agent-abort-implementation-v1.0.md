# Claude Agent · abort · реализация v1.0

M5.04.r.claude-agent.abort, /operations/5, protocol:ai-sdk#stream.cancel. Публичный JSONL CLI.

## CA01. Локальный запуск

Настоящий Bun, Claude Agent SDK 0.3.301 и provider 3.0.19. Неявное локальное размещение, локальный запуск процессов, профиль M4 и только loopback. Воспроизведение протокола Claude Code с OPENCODE_CLAUDE_PATH. Без реальных ключей.

## CA02. Активная отмена

После native text-delta «1» отправить stream.cancel. За пять секунд ожидать единственный {type:"end",status:"cancelled"}, затем {id:CANCEL_ID,ok:true,result:null}. Непрерывная seq с нуля. Кадры отменённого потока после end, включая finish и text, недопустимы.

## CA03. Прерывание и продолжение

Удержать result после подтверждения interrupt. До завершения прерванного запроса успешного ответа на cancel быть не должно. Отпустить result в пределах общего пятисекундного окна. После отмены запустить второй поток на том же handle с полным прежним prompt, частичным assistant text «1» и новым user «Continue». Во втором свежем профиле повторить без partial assistant. Требуются один запуск Claude и ровно два пользовательских входа, второй содержит только Continue. Во втором потоке ожидать COPPER-OTT, ER, finish с finishReason.unified=stop, затем completed end.

## CA04. Границы

Неизвестный поток, повторная отмена и cancel уже успешно завершённого потока дают {id,ok:false,error:{code:"INVALID_HANDLE",message:"Unknown stream"}} без нового interrupt или terminal и без влияния на активный поток. Проверить все кадры вплоть до close, null reply, EOF, exit 0.

Продукт rust/target/seq-refactor-worktree, 90f989830911a39c7341939c15937c41d8be7679. Эталон 2.3.2, 0cb1d0f04eade50562487292f53f5146cb07734d, claude/sessions.test.ts и text-cancel.jsonl, source_case_ids пуст. Изменять при необходимости только rust/bridge-host/ (generation.ts, claude-stream.ts, claude-agent/) и транспорт rust/cli/src/main.rs, если затронута гарантия транспорта. Не маскировать сбой очистки. Прежняя семантика M1b сохраняется. Без новых тестовых API. Вне задачи startup, tools, restart, fork, idle, общие ресурсы и ошибки провайдера. Оценить наличие пробела и исправить только при необходимости. Проверки и отдельный акт выполняет координатор.
