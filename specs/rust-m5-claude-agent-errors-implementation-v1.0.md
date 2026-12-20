# Claude Agent · errors · реализация v1.0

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

Продукт rust/target/seq-refactor-worktree, 58021c6bfb58a459dff7e5606073536e59e390a0. В 6-004 source_case_ids пуст. Эталон 0cb1d0f04eade50562487292f53f5146cb07734d, language-model/error.test.ts и billing-error.jsonl. Нормализация ошибки определена M1b. Изменять при подтверждённом пробеле только продуктовый rust/bridge-host/, Rust supervisor лишь при доказанном транспортном дефекте. Без тестовых API. Остальные статусы, транспорт, повторная квалификация abort/resources вне задачи. Координатор запускает проверки и ведёт акт. Не запускать Original.
