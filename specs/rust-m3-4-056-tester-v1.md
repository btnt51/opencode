# 4-056 / M3.19.r04 — публичное задание, v1.0

Сначала вернуть план. После 4-049, RO-R01–05. Public opencode_rust::session_replay экспортирует SerializedEvent {id:String,created:u64,event_type:String,aggregate_id:String,seq:u64,data:serde_json::Value}, ReplayOptions {owner_id:Option<String>,strict_owner:bool}, ReplayError::{InvalidInput,Storage,OwnerConflict,SequenceConflict,DivergentReplay}; ReplayRuntime::open(&Path), .replay(SerializedEvent,ReplayOptions), .claim(&str,&str). Все операции возвращают Result. Действительный source event берётся из public log, versioned event_type, например session.inbox.enqueued.1. Закрыть server до работы library с этим профилем.

1. Exact replay реального unowned event с A присваивает owner, inbox item остаётся один. Strict replay с B → OwnerConflict.
2. Non-strict новый replay от B возвращает успех без изменения log/projection; matching A применяет корректный следующий event.
3. Claim B не меняет seq; A больше не принимается, B принимается.
4. Strict mismatch отклоняет даже exact duplicate; divergent stale event отклоняется без изменения публичного состояния.
5. Закрыть library и открыть server. Session inbox/log совпадают с принятыми фактами. Штатный resume:false admission работает при replay owner без model request.
6. Независимые receipts до/после подтверждают неизменность существующих execution claims; library operations не вызывают provider requests.

Из worktree rust/, тестовые пути rust/cli/tests/ и rust/e2e/tests/m3-replay-ownership/. Доступ только к public tests и operation protocol, без нового общего сетевого интерфейса.
