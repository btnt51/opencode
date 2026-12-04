# M3.07.model-ws-checkpoint v1.0

Product worktree /home/btnt51/ai/opencode/rust/target/continuation-worktree.

WC-R01. Штатный logical native serve принимает --model-transport openai-responses-ws; default http сохраняется. В WS-профиле --base-url http://127.0.0.1:PORT/v1/responses — полный endpoint, соединение ws://.../v1/responses. Поддерживаемый проверяемый профиль — logical, --tool-policy none, локальный провайдер без credentials. Неподдерживаемые accounting/tool комбинации — INVALID_ARGUMENTS при запуске. Реальный Responses wire response.create, model, input.

WC-R02. Один канал с opaque checkpoint на Session. Успешный первый запрос A -> resp_A1. Следующий совместимый запрос A использует тот же socket, previous_response_id и только новый input. B имеет свой socket и полный контекст без A checkpoint. Установка только после успешного decoded completion, очистка при full rebuild, ротация закрывает старое соединение. Пока A ожидает ответ, B обслуживается; interrupt A и close прерывают ожидание.

WC-R03. До вывода previous_response_not_found вызывает retry-full на том же socket, websocket_connection_limit_reached — rotate-and-retry-full на новом. Ровно одна немедленная полная отправка с предыдущими User/Assistant и новым User, без checkpoint, один logical step/два physical attempts. Второе отклонение -> terminal failure, без третьей отправки или generic scheduled retry.

WC-R04. Обычные 401 invalid_api_key и 400 content_policy_violation дают terminal failure без полной повторной отправки. Rejection после model-visible output тоже terminal, частичный текст сохраняется. Default HTTP сохраняет совместимость.

В штатном Bun bridge использовать существующие @opencode/ai Responses provider/exchange APIs (LLMClient, WebSocketTransport, WebSocketChannelExecutor, ChannelCheckpoint). Передаётся только provider I/O; Rust владеет coordinator, reload/commit, logical counters и retry policy. Не удерживать глобальный bridge mutex весь streaming exchange. Нужен lifecycle owner с отменой и удалением state при остановке. Использовать фактический driver для typed recovery и его unclassified incremental InvalidRequest, без generic эвристик. Не передавать через bridge произвольные сетевые операции. Сопоставить закреплённый эталон M0.45.r05, pinned AI Responses continuation/channel с реально используемой версией AI: сигнатуры могут отличаться. Координатор фиксирует hashes бинарника, bridge, AI и Effect sources.

Production ownership rust/cli/src/{agent.rs,serve.rs,agent/logical.rs}, требуемые session-step/execution bindings, rust/bridge-host/ bounded model adapter and dispatch. Использовать уже имеющиеся зависимости. Проверки включают new public WС cases, retained m3d_step::{immediate_rebuild_is_separate_from_ten_scheduled_recoveries,rotate_rebuild_and_repeated_rejection_follow_distinct_public_paths} и native HTTP retry.

Решение по ресурсам. При переносе сокетного I/O в отдельный Bun worker нужен один лениво создаваемый worker на native host. В нём соединения и checkpoints принадлежат Session. Новый процесс для каждой idle Session оставлял бы процессы после каждого drain. Успешные обычные HTTP-сессии не запускают WS worker.
