# M3.07.model-ws-checkpoint v1.0

Product worktree /home/btnt51/ai/opencode/rust/target/continuation-worktree.

WC-R01. Штатный logical native serve принимает --model-transport openai-responses-ws; default http сохраняется. В WS-профиле --base-url http://127.0.0.1:PORT/v1/responses — полный endpoint, соединение ws://.../v1/responses. Поддерживаемый проверяемый профиль — logical, --tool-policy none, локальный провайдер без credentials. Неподдерживаемые accounting/tool комбинации — INVALID_ARGUMENTS при запуске. Реальный Responses wire response.create, model, input.

WC-R02. Один канал с opaque checkpoint на Session. Успешный первый запрос A -> resp_A1. Следующий совместимый запрос A использует тот же socket, previous_response_id и только новый input. B имеет свой socket и полный контекст без A checkpoint. Установка только после успешного decoded completion, очистка при full rebuild, ротация закрывает старое соединение. Пока A ожидает ответ, B обслуживается; interrupt A и close прерывают ожидание.

WC-R03. До вывода previous_response_not_found вызывает retry-full на том же socket, websocket_connection_limit_reached — rotate-and-retry-full на новом. Ровно одна немедленная полная отправка с предыдущими User/Assistant и новым User, без checkpoint, один logical step/два physical attempts. Второе отклонение -> terminal failure, без третьей отправки или generic scheduled retry.

WC-R04. Обычные 401 invalid_api_key и 400 content_policy_violation дают terminal failure без полной повторной отправки. Rejection после model-visible output тоже terminal, частичный текст сохраняется. Default HTTP сохраняет совместимость.

Только новые rust/e2e/tests/m3-model-ws-checkpoint/test_checkpoint.py и фиксированный Bun fixture в его fixtures/. План первым. Реальный Bun.serve localhost WebSocket upgrade, изолированные временные каталоги, без ручного RFC6455, провайдерских ключей и внешней сети. Coordinator runs checks.

Задать native serve --db "$PROFILE/state.sqlite" --directory "$PROJECT" --base-url "$PROVIDER_HTTP_URL/v1/responses" --model fixture --model-transport openai-responses-ws --step-accounting logical --max-steps 1 --tool-policy none --bun "$OPENCODE_BUN" --host "$OPENCODE_BRIDGE_HOST" --port 0. Token 32–128 допустимых символов. POST /experimental/m2/command; session.create, session.prompt, session.awaitIdle, session.history, session.interrupt, close. Сопоставить response IDs и Session/item. При проверке параллельной B явно --max-active-sessions 2.

test_checkpoint_is_session_scoped; test_checkpoint_rejection_retries_full_once; test_nonrecoverable_errors_and_cancellation. Wire JSON WebSocket frames: для успеха согласованная последовательность response.created, output-item/content-part/text, response.output_item.done, response.completed с одним response ID и assistant output. Эталонные публичные recordings /home/btnt51/ai/opencode/rust/target/v2-base-upgrade/packages/ai/test/fixtures/recordings/openai-responses-websocket/. Error frame {"type":"error","error":{"code":"previous_response_not_found","message":"fixture stale"}}; аналогично rotate и ошибки доступа/содержимого. Зафиксировать реальные sockets и все отправки, позицию partial delta, physical attempts в history, полный/добавочный input; успех только при terminal completed и точном тексте. Выход сервера/провайдера проверить штатно.

Запуск из product rust/: python3 -m unittest discover -s e2e/tests/m3-model-ws-checkpoint -p test_checkpoint.py -v.
