# Claude Agent · resources · реализация v1.0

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

Продукт rust/target/seq-refactor-worktree, 2959246bfddc3c5203e0db847058d7518a3b18b1. Эталон 2.3.2 — 0cb1d0f04eade50562487292f53f5146cb07734d. В 6-004 source_case_ids пуст. Изменять при подтверждённом пробеле только продуктовые rust/bridge-host/ (generation.ts, claude-stream.ts, lifecycle Claude) и rust/cli/src/main.rs. Не добавлять API для тестов. Вне объёма startup, tools, idle, restart, файлы транскриптов, производительность, лимит 64 и ошибки провайдера. Проверки, акт с PID и привязкой ячеек выполняет координатор. Без нового запуска Original.
