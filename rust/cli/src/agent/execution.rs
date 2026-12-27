use super::*;
use opencode_rust::session_execution::{
    Coordinator, DrainRequest, Hooks, InterruptOptions, Outcome, Reason, Scope,
};
use std::collections::{BTreeMap, VecDeque};
use std::future::Future;
use std::sync::{OnceLock, Weak};
use std::task::Poll;
use tokio::sync::watch;

struct Observer {
    id: Value,
    max: u64,
    delivered: u64,
}
// These fields describe native placement and durable eligibility. The Coordinator
// exclusively owns execution periods, their doorbells, cancellation and joiners.
struct Entry {
    gate: watch::Sender<Option<bool>>,
    selected: bool,
    period_id: Option<String>,
    scope: Option<Scope>,
    checkpoint_wake: Option<Scope>,
    force: bool,
    observer: Option<Observer>,
    recovery: Option<Value>,
    start_error: Option<&'static str>,
    stop_reason: Option<&'static str>,
}
struct Placement {
    entries: BTreeMap<String, Entry>,
    queue: VecDeque<String>,
    seq: u64,
    stopping: bool,
}
struct Adapter {
    c: Arc<Config>,
    db: Arc<Mutex<Connection>>,
    bridge: Arc<tokio::sync::Mutex<Bridge>>,
    client: Client,
    placement: Mutex<Placement>,
    coordinator: OnceLock<Weak<Coordinator<&'static str>>>,
    failed: std::sync::atomic::AtomicBool,
    integration_state: AtomicU64,
    vcs_selection: Arc<Mutex<std::collections::HashMap<String, bool>>>,
}
struct Wait {
    id: Value,
    detach: watch::Sender<bool>,
    task: tokio::task::JoinHandle<()>,
    resume: bool,
    cancel: Option<watch::Sender<bool>>,
}
struct Engine {
    shells: shell::Registry,
    adapter: Arc<Adapter>,
    coordinator: Arc<Coordinator<&'static str>>,
    waits: BTreeMap<u64, Wait>,
    seq: u64,
}
// V2 releases cancelled identities; native JSONL keeps its existing tombstone.
// A newer admission consumes the release without removing the cancellation fact.
fn v2_cancelled(db: &Connection, item: &str) -> Result<bool> {
    session_storage::released(db, item)
}
// Legacy profiles retained the native item but not the original admission
// timestamp/delivery. Persist recovery metadata once, without inventing an event.
fn stored_admission(
    db: &Connection,
    session: &str,
    item: &str,
    recover_legacy: bool,
) -> Result<Value> {
    session_storage::stored_admission(db, session, item, recover_legacy)
}
fn widen(a: Option<Scope>, b: Scope) -> Option<Scope> {
    Some(if a == Some(Scope::Input) {
        Scope::Input
    } else {
        b
    })
}
fn entry(force: bool, scope: Option<Scope>) -> Entry {
    Entry {
        gate: watch::channel(None).0,
        selected: false,
        period_id: None,
        scope,
        checkpoint_wake: None,
        force,
        observer: None,
        recovery: None,
        start_error: None,
        stop_reason: None,
    }
}
fn at_location_boundary(state: &Value) -> bool {
    state["locationContinuation"] == true
        || state["moveContinuation"] == true && state["phase"] == "parked"
}

fn location_boundary_scope(scope: Option<Scope>, recovery: Option<&Value>) -> Option<Scope> {
    if recovery.is_some_and(at_location_boundary) {
        return Some(Scope::Steer);
    }
    scope
}

fn checkpoint(state: &mut Value, e: &Entry) {
    state["m3c"] = json!(true);
    state["scope"] = match e.scope {
        Some(Scope::Input) => json!("input"),
        Some(Scope::Steer) => json!("steer"),
        None => Value::Null,
    };
    state["pendingScope"] = match e.checkpoint_wake {
        Some(Scope::Input) => json!("input"),
        Some(Scope::Steer) => json!("steer"),
        None => Value::Null,
    };
    state["force"] = json!(e.force);
    state["stopReason"] = json!(e.stop_reason);
    state["drain"] = e.observer.as_ref().map_or(
        Value::Null,
        |o| json!({"id":o.id,"max":o.max,"delivered":o.delivered}),
    );
}
fn stop_observer(session: &str, e: &mut Entry, reason: &str, code: Option<&str>) {
    if let Some(o) = e.observer.take() {
        emit(
            json!({"event":"drain.stopped","sessionID":session,"drainID":o.id,"delivered":o.delivered,"reason":reason,"code":code}),
        );
    }
}
impl Adapter {
    fn resolve_location(&self, session: &str) -> Result<Arc<Config>> {
        let directory = session_storage::runtime_directory(&self.db.lock().unwrap(), session)?;
        if let Some(profile) = self.c.location(&directory) {
            return Ok(profile.clone());
        }
        if self.c.locations.is_empty() && self.c.owns_directory(&directory) {
            return Ok(self.c.clone());
        }
        Err("DIRECTORY_MISMATCH")
    }
    fn prepare(&self, session: &str, force: bool, scope: Option<Scope>) {
        let mut p = self.placement.lock().unwrap();
        if let Some(e) = p.entries.get(session) {
            if !e.selected && e.gate.borrow().is_none() && !p.queue.iter().any(|s| s == session) {
                p.queue.push_back(session.to_owned());
            }
            return;
        }
        p.entries.insert(session.to_owned(), entry(force, scope));
        p.queue.push_back(session.to_owned());
    }
    fn persist(&self, session: &str) -> Result<()> {
        let c = self.resolve_location(session)?;
        let p = self.placement.lock().unwrap();
        let Some(e) = p.entries.get(session) else {
            return Ok(());
        };
        if !e.selected {
            return Ok(());
        }
        let db = self.db.lock().unwrap();
        let mut state = claim(&db, session)?.unwrap_or_else(|| fresh_claim(&c));
        checkpoint(&mut state, e);
        save_claim(&db, session, &state)
    }
    fn schedule(&self) {
        let mut p = self.placement.lock().unwrap();
        if p.stopping {
            return;
        }
        while p.entries.values().filter(|e| e.selected).count() < self.c.max_active_sessions {
            let Some(s) = p.queue.pop_front() else {
                break;
            };
            let Some(e) = p.entries.get_mut(&s) else {
                continue;
            };
            if e.gate.borrow().is_some() {
                continue;
            }
            e.selected = true;
            e.gate.send_replace(Some(true));
        }
    }
    async fn started(&self, session: String) {
        self.prepare(&session, false, None);
        let mut gate = self.placement.lock().unwrap().entries[&session]
            .gate
            .subscribe();
        let selected = loop {
            if let Some(selected) = *gate.borrow_and_update() {
                break selected;
            }
            if gate.changed().await.is_err() {
                return;
            }
        };
        if !selected {
            return;
        }
        let result = (|| -> Result<()> {
            let c = self.resolve_location(&session)?;
            let mut p = self.placement.lock().unwrap();
            p.seq += 1;
            let id = format!("{}-{}", std::process::id(), p.seq);
            let e = p.entries.get_mut(&session).unwrap();
            e.period_id = Some(id.clone());
            let db = self.db.lock().unwrap();
            let mut state = claim(&db, &session)?.unwrap_or_else(|| fresh_claim(&c));
            checkpoint(&mut state, e);
            save_claim(&db, &session, &state)?;
            emit(json!({"event":"execution.period.started","sessionID":session,"periodID":id}));
            if let Some(recovery) = &mut e.recovery {
                let attempt = recovery["attempts"].as_u64().unwrap_or(0) + 1;
                if attempt > self.c.recovery_max {
                    emit(
                        json!({"event":"recovery.failed","sessionID":session,"code":"RECOVERY_EXHAUSTED","attempt":attempt}),
                    );
                    if !recovery["root"].is_null() || recovery["rootRunning"] == true {
                        save_execution(
                            &db,
                            &session,
                            &json!({"itemID":recovery["root"],"status":"failed","reason":"RECOVERY_EXHAUSTED","steps":recovery["steps"]}),
                        )?;
                        emit(
                            json!({"event":"execution.failed","sessionID":session,"periodID":id,"itemID":recovery["root"],"code":"RECOVERY_EXHAUSTED"}),
                        );
                    }
                    return Err("RECOVERY_EXHAUSTED");
                }
                state["attempts"] = json!(attempt);
                save_claim(&db, &session, &state)?;
                let recovered_echo = super::recover_echo(&db, &session, &mut state)?;
                emit(
                    json!({"event":"recovery.started","sessionID":session,"itemID":recovery["root"],"attempt":attempt}),
                );
                if !recovered_echo {
                    session_storage::append_restart_notice(&db, &session)?;
                }
                if let Some(o) = &e.observer {
                    emit(json!({"event":"drain.started","sessionID":session,"drainID":o.id}));
                }
            }
            Ok(())
        })();
        if let Err(code) = result {
            self.placement
                .lock()
                .unwrap()
                .entries
                .get_mut(&session)
                .unwrap()
                .start_error = Some(code);
        }
    }
    async fn drain(&self, request: DrainRequest) -> Result<()> {
        self.resolve_location(&request.session_id)?;
        let id = {
            let mut p = self.placement.lock().unwrap();
            let e = p.entries.get_mut(&request.session_id).unwrap();
            if let Some(code) = e.start_error {
                return Err(code);
            }
            if request.force {
                e.scope = Some(Scope::Input);
                e.force = true;
            }
            if let Some(scope) = e.checkpoint_wake.take() {
                e.scope = widen(e.scope, scope);
            }
            e.period_id.clone().ok_or("STORAGE_FAILED")?
        };
        PERIOD_ID.scope(id, self.drain_roots(request)).await
    }
    async fn drain_roots(&self, request: DrainRequest) -> Result<()> {
        let s = &request.session_id;
        loop {
            let c = self.resolve_location(s)?;
            if request.cancel.is_cancelled() {
                return Ok(());
            }
            // Dispatch a selected move before touching a possibly lost source context.
            let moving = {
                let placement = self.placement.lock().unwrap();
                let entry = placement.entries.get(s).unwrap();
                let scope = entry
                    .checkpoint_wake
                    .map_or(entry.scope, |wake| widen(entry.scope, wake));
                let scope = if entry.observer.is_some() {
                    Some(Scope::Input)
                } else {
                    scope
                };
                let scope = location_boundary_scope(scope, entry.recovery.as_ref());
                let db = self.db.lock().unwrap();
                entry.recovery.as_ref().is_none_or(|state| {
                    at_location_boundary(state)
                        || state["root"].is_null() && state["rootRunning"] != true
                }) && initial_batch(
                    &inbox(&db, s)?
                        .into_iter()
                        .filter(|item| {
                            scope == Some(Scope::Input)
                                || scope == Some(Scope::Steer) && item["delivery"] == "steer"
                        })
                        .collect::<Vec<_>>(),
                )
                .first()
                .is_some_and(|item| item["type"] == "move")
            };
            let skills = if !moving && !c.provider_disabled && c.instructions.is_some() {
                let selected = selection(&self.db.lock().unwrap(), s)?;
                let mut bridge = self.bridge.lock().await;
                let instance = bridge.instance(&c, &selected).await?;
                let mut request = json!({"op":"skills.list"});
                if let Some(instance) = instance {
                    request["instance"] = json!(instance);
                }
                bridge.call(request).await.map_err(|_| "BRIDGE_FAILED")?
            } else {
                Value::Null
            };
            if c.model_route.is_some() {
                let selected = {
                    let placement = self.placement.lock().unwrap();
                    let entry = placement.entries.get(s).unwrap();
                    let scope = entry
                        .checkpoint_wake
                        .map_or(entry.scope, |wake| widen(entry.scope, wake));
                    let scope = if entry.observer.is_some() {
                        Some(Scope::Input)
                    } else {
                        scope
                    };
                    let scope = location_boundary_scope(scope, entry.recovery.as_ref());
                    let db = self.db.lock().unwrap();
                    if entry.recovery.as_ref().is_none_or(|state| {
                        at_location_boundary(state)
                            || state["root"].is_null() && state["rootRunning"] != true
                    }) {
                        initial_batch(
                            &inbox(&db, s)?
                                .into_iter()
                                .filter(|item| {
                                    scope == Some(Scope::Input)
                                        || scope == Some(Scope::Steer)
                                            && item["delivery"] == "steer"
                                })
                                .collect::<Vec<_>>(),
                        )
                        .first()
                        .filter(|item| item["type"] == "compaction")
                        .cloned()
                    } else {
                        None
                    }
                };
                if let Some(item) = selected {
                    let (input, original, boundary, available) = {
                        let db = self.db.lock().unwrap();
                        if let Some(profile) = &c.instructions {
                            instructions::observe(
                                &db,
                                s,
                                profile,
                                &skills,
                                c.references.as_ref().map_err(|error| *error)?,
                            )?;
                        }
                        let original = super::raw_messages(&db, s)?;
                        let boundary = session_storage::history_boundary(&original);
                        let mut messages = super::provider_messages_for_model(&c, &db, s)?;
                        if c.instructions.is_some() {
                            if let Some(baseline) = instructions::baseline(&db, s)? {
                                messages.insert(0, baseline);
                            }
                        }
                        let tools = match c.tool_policy.as_str() {
                            "coding" => super::coding_tools(super::permission::available(
                                &c, &db, s, "shell",
                            )?),
                            "read" => vec![super::read::tool()],
                            "write" => super::write::tools(),
                            "patch" => vec![super::patch::tool()],
                            "search" => super::search::tools(),
                            "shell" => vec![super::shell::tool()],
                            "question" => vec![super::form::tool()],
                            "none" => Vec::new(),
                            _ => vec![tool()],
                        };
                        let input = super::prepared_compaction::input(
                            &c,
                            s,
                            messages,
                            &json!(tools),
                            "compaction",
                        )?;
                        let available = session_storage::compaction_available(
                            &db,
                            s,
                            &json!({"id":c.model,"providerID":if c.model_route.as_deref()==Some("xai-responses") {"xai"} else {"openai"}}),
                            &original,
                        )?;
                        (input, original, boundary, available)
                    };
                    let item_id = item["itemID"].as_str().ok_or("STORAGE_FAILED")?;
                    {
                        let mut db = self.db.lock().unwrap();
                        let transaction = db.transaction().map_err(|_| "STORAGE_FAILED")?;
                        let events =
                            session_storage::control::begin_compaction(&transaction, s, item_id)?;
                        transaction.commit().map_err(|_| "STORAGE_FAILED")?;
                        for mut event in events {
                            event["event"] = event["type"].clone();
                            event["sessionID"] = json!(s);
                            emit(event);
                        }
                    }
                    let outcome = if !available {
                        Err(
                            json!({"type":"compaction.unavailable","message":"Nothing to compact yet"}),
                        )
                    } else {
                        super::prepared_compaction::compact(
                            &c,
                            &self.db,
                            &self.bridge,
                            s,
                            input,
                            request.cancel.clone(),
                        )
                        .await
                        .map_err(|error| {
                            let mut value = json!({"type":error.r#type,"message":error.message});
                            if let Some(status) = error.status {
                                value["status"] = json!(status);
                            }
                            value
                        })
                    };
                    if let Ok(result) = &outcome {
                        let db = self.db.lock().unwrap();
                        session_storage::control::record_compaction_usage(&db, s, item_id, result)?;
                    }
                    let outcome = if request.cancel.is_cancelled() {
                        Err(json!({"type":"aborted","message":"Compaction interrupted"}))
                    } else {
                        outcome.and_then(|mut result| {
                        if result["mechanism"] != "hook" {
                        result["nativeMessages"] = super::prepared_compaction::native_window(&original,&result).map_err(|message| json!({"type":"provider.invalid-output","message":message}))?;
                        }
                        Ok(result)
                    })
                    };
                    let event = {
                        let mut placement = self.placement.lock().unwrap();
                        let entry = placement.entries.get_mut(s).unwrap();
                        let mut db = self.db.lock().unwrap();
                        let transaction = db.transaction().map_err(|_| "STORAGE_FAILED")?;
                        let event = session_storage::control::finish_compaction(
                            &transaction,
                            s,
                            item_id,
                            json!({"id":c.model,"providerID":if c.model_route.as_deref()==Some("xai-responses") {"xai"} else {"openai"}}),
                            boundary,
                            outcome,
                        )?;
                        if event["type"] == "session.compaction.ended" {
                            let through = usize::try_from(
                                event["data"]["boundary"]["length"]
                                    .as_u64()
                                    .ok_or("STORAGE_FAILED")?,
                            )
                            .map_err(|_| "STORAGE_FAILED")?;
                            instructions::advance_epoch(&transaction, s, through)?;
                        }
                        // A settled control satisfies an explicit resume; only
                        // eligible durable work should start another model root.
                        entry.force = false;
                        if let Some(mut state) = claim(&transaction, s)? {
                            checkpoint(&mut state, entry);
                            save_claim(&transaction, s, &state)?;
                        }
                        transaction.commit().map_err(|_| "STORAGE_FAILED")?;
                        event
                    };
                    let mut event = event;
                    event["event"] = event["type"].clone();
                    event["sessionID"] = json!(s);
                    emit(event);
                    continue;
                }
            }
            let root = {
                let mut p = self.placement.lock().unwrap();
                let e = p.entries.get_mut(s).unwrap();
                if let Some(scope) = e.checkpoint_wake.take() {
                    e.scope = widen(e.scope, scope);
                }
                let recovered = e
                    .recovery
                    .take()
                    .filter(|state| !state["root"].is_null() || state["rootRunning"] == true);
                if recovered.is_none() && e.observer.as_ref().is_some_and(|o| o.delivered >= o.max)
                {
                    stop_observer(s, e, "limit", None);
                }
                let scope = if e.observer.is_some() {
                    Some(Scope::Input)
                } else {
                    e.scope
                };
                let scope = location_boundary_scope(scope, recovered.as_ref());
                let db = self.db.lock().unwrap();
                let batch = initial_batch(
                    &inbox(&db, s)?
                        .into_iter()
                        .filter(|v| {
                            scope == Some(Scope::Input)
                                || scope == Some(Scope::Steer) && v["delivery"] == "steer"
                        })
                        .collect::<Vec<_>>(),
                );
                if (recovered.is_none() || recovered.as_ref().is_some_and(at_location_boundary))
                    && batch.first().is_some_and(|item| item["type"] == "move")
                {
                    let item = &batch[0];
                    let destination = item["payload"]["location"]["directory"]
                        .as_str()
                        .ok_or("STORAGE_FAILED")?;
                    let target = self
                        .c
                        .location(destination)
                        .cloned()
                        .or_else(|| {
                            if self.c.locations.is_empty() {
                                Some(self.c.clone())
                            } else {
                                None
                            }
                        })
                        .ok_or("DIRECTORY_MISMATCH")?;
                    db.execute_batch("SAVEPOINT execute_move;")
                        .map_err(|_| "STORAGE_FAILED")?;
                    let moved = (|| -> Result<Vec<Value>> {
                        let events = session_storage::control::apply_move(
                            &db,
                            s,
                            &item["payload"],
                            item["itemID"].as_str(),
                        )?;
                        e.scope = Some(Scope::Input);
                        let previous = claim(&db, s)?.ok_or("STORAGE_FAILED")?;
                        let continuing = previous["moveContinuation"] == true
                            || previous["locationContinuation"] == true
                                && previous["rootRunning"] == true;
                        let mut state = if continuing {
                            previous
                        } else {
                            fresh_claim(&target)
                        };
                        state["policy"] = policy(&target);
                        state["phase"] = json!("request");
                        state["moveContinuation"] = json!(false);
                        state["locationContinuation"] = json!(continuing);
                        checkpoint(&mut state, e);
                        save_claim(&db, s, &state)?;
                        if continuing {
                            e.recovery = Some(state);
                        }
                        Ok(events)
                    })();
                    let events = match moved {
                        Ok(events) => {
                            db.execute_batch("RELEASE execute_move;")
                                .map_err(|_| "STORAGE_FAILED")?;
                            events
                        }
                        Err(code) => {
                            let _ =
                                db.execute_batch("ROLLBACK TO execute_move; RELEASE execute_move;");
                            return Err(code);
                        }
                    };
                    for mut event in events {
                        event["event"] = event["type"].clone();
                        event["sessionID"] = json!(s);
                        emit(event);
                    }
                    continue;
                }
                if batch
                    .first()
                    .is_some_and(|item| item["type"] == "compaction")
                    && (recovered.is_none() || recovered.as_ref().is_some_and(at_location_boundary))
                {
                    if let Some(state) = &recovered {
                        save_execution(
                            &db,
                            s,
                            &json!({"itemID":state["root"],"status":"completed","reason":null,"steps":state["steps"]}),
                        )?;
                        emit(
                            json!({"event":"execution.completed","sessionID":s,"itemID":state["root"],"steps":state["steps"]}),
                        );
                    }
                    stop_observer(s, e, "empty", None);
                    return Ok(());
                }
                if moving {
                    // A concurrent cancellation can change the selection after
                    // the probe; reload the source context before ordinary work.
                    e.recovery = recovered;
                    continue;
                }
                if recovered.is_none() && batch.is_empty() && !e.force {
                    stop_observer(s, e, "empty", None);
                    return Ok(());
                }
                if recovered.is_none() && !batch.is_empty() {
                    if let Err(code) = preflight_batch(&db, s, &batch) {
                        stop_observer(s, e, "history_limit", Some(code));
                        return Err(code);
                    }
                }
                let item = recovered.as_ref().map_or_else(
                    || batch.first().map_or(Value::Null, |v| v["itemID"].clone()),
                    |state| state["root"].clone(),
                );
                if recovered.is_none() {
                    if let Some(profile) = &c.instructions {
                        instructions::observe(
                            &db,
                            s,
                            profile,
                            &skills,
                            c.references.as_ref().map_err(|error| *error)?,
                        )?;
                    }
                    if !batch.is_empty() {
                        if let Some(o) = &mut e.observer {
                            o.delivered += 1;
                        }
                    }
                    e.force = false;
                    db.execute_batch("BEGIN;").map_err(|_| "STORAGE_FAILED")?;
                    let saved = (|| -> Result<()> {
                        if !batch.is_empty() {
                            promote(&db, s, &batch, None)?;
                        }
                        let mut state = claim(&db, s)?.ok_or("STORAGE_FAILED")?;
                        checkpoint(&mut state, e);
                        state["root"] = item.clone();
                        state["rootRunning"] = json!(true);
                        for key in ["steps", "epoch", "withinStep", "bytes"] {
                            state[key] = json!(0);
                        }
                        if c.logical {
                            state["physicalAttempts"] = json!(0);
                        }
                        state["logicalStep"] = Value::Null;
                        state["retryAt"] = Value::Null;
                        state["promotions"] = json!(batch.len());
                        state["phase"] = json!("request");
                        save_claim(&db, s, &state)?;
                        save_execution(
                            &db,
                            s,
                            &json!({"itemID":item,"status":"running","reason":null,"steps":0}),
                        )?;
                        db.execute_batch("COMMIT;").map_err(|_| "STORAGE_FAILED")
                    })();
                    if saved.is_err() {
                        let _ = db.execute_batch("ROLLBACK;");
                    }
                    saved?;
                }
                if recovered.as_ref().is_some_and(at_location_boundary) {
                    // The prior span is already committed. Reselect steers at
                    // this boundary while queued input waits for the root to finish.
                    let steers = if batch
                        .first()
                        .is_some_and(|item| item["delivery"] == "steer")
                    {
                        batch.as_slice()
                    } else {
                        &[]
                    };
                    preflight_batch(&db, s, steers)?;
                    db.execute_batch("SAVEPOINT resume_location;")
                        .map_err(|_| "STORAGE_FAILED")?;
                    let resumed = (|| -> Result<Value> {
                        let mut state = claim(&db, s)?.ok_or("STORAGE_FAILED")?;
                        let promotions =
                            state["promotions"].as_u64().unwrap_or(0) + steers.len() as u64;
                        if promotions > 32 {
                            return Err("LIMIT_EXCEEDED");
                        }
                        if !steers.is_empty() {
                            promote(&db, s, steers, None)?;
                            state["epoch"] = json!(0);
                        }
                        state["promotions"] = json!(promotions);
                        state["moveContinuation"] = json!(false);
                        state["locationContinuation"] = json!(false);
                        state["phase"] = json!("request");
                        save_claim(&db, s, &state)?;
                        Ok(state)
                    })();
                    let state = match resumed {
                        Ok(state) => {
                            db.execute_batch("RELEASE resume_location;")
                                .map_err(|_| "STORAGE_FAILED")?;
                            state
                        }
                        Err(code) => {
                            let _ = db.execute_batch(
                                "ROLLBACK TO resume_location; RELEASE resume_location;",
                            );
                            return Err(code);
                        }
                    };
                    if !steers.is_empty() {
                        promoted_event(
                            &db,
                            c.transport,
                            s,
                            &item,
                            steers,
                            state["steps"].as_u64().unwrap_or(0),
                        )?;
                    }
                }
                let mut started = json!({"event":"execution.started","sessionID":s,"itemID":item});
                if c.transport {
                    started["_users"] = projection::users(&db, s, std::slice::from_ref(&item))?;
                }
                if recovered
                    .as_ref()
                    .is_none_or(|state| !at_location_boundary(state))
                {
                    emit(started);
                }
                if recovered.is_none() && batch.first().is_some_and(|v| v["delivery"] == "steer") {
                    promoted_event(&db, c.transport, s, &item, &batch, 0)?;
                }
                item
            };
            let count = Arc::new(AtomicU64::new(
                claim(&self.db.lock().unwrap(), s)?.ok_or("STORAGE_FAILED")?["steps"]
                    .as_u64()
                    .unwrap_or(0),
            ));
            // execute owns cancellation: provider waits stop promptly, while an
            // active echo keeps its handshake alive until host cleanup settles.
            let result = execute(
                c.clone(),
                self.db.clone(),
                self.bridge.clone(),
                self.client.clone(),
                s,
                &root,
                (count.clone(), request.cancel.clone()),
            )
            .await;
            let result = if request.cancel.is_cancelled() {
                Err("INTERRUPTED")
            } else {
                result
            };
            let continuation = if result.is_ok() {
                claim(&self.db.lock().unwrap(), s)?
                    .filter(|state| state["moveContinuation"] == true && state["phase"] == "parked")
            } else {
                None
            };
            if let Some(state) = continuation {
                self.placement
                    .lock()
                    .unwrap()
                    .entries
                    .get_mut(s)
                    .unwrap()
                    .recovery = Some(state);
                continue;
            }
            let goal_review = {
                let db = self.db.lock().unwrap();
                let state = claim(&db, s)?.ok_or("STORAGE_FAILED")?;
                // Parking leaves the control pending, but this root still owns
                // a committed assistant span and must publish its real completion.
                let steps = count.load(Ordering::SeqCst);
                let interrupted = result == Err("INTERRUPTED");
                let reason = if interrupted {
                    state["stopReason"].as_str().unwrap_or("user").to_owned()
                } else {
                    result.err().unwrap_or("").to_owned()
                };
                let mut execution = json!({"itemID":root,"status":if interrupted{"interrupted"}else if result.is_err(){"failed"}else{"completed"},"reason":if result.is_err(){Some(reason.as_str())}else{None},"steps":steps});
                let unavailable = if result == Err("PROVIDER_DISABLED") {
                    crate::model_selection::resolve(&db, &c.catalog, s)?
                        .filter(|selected| selected.info.is_null())
                } else {
                    None
                };
                if result == Err("PROVIDER_DISABLED") {
                    execution["error"] = json!({"type":"provider.no-route","message":unavailable.as_ref().map_or_else(|| format!("Model unavailable: native/{}",c.model), |selected| format!("Model unavailable: {}/{}", selected.public["providerID"].as_str().unwrap_or(""), selected.public["id"].as_str().unwrap_or("")))});
                }
                if result == Err("PROVIDER_AUTH")
                    && state["providerError"]["type"] == "provider.auth"
                    && state["providerError"]["message"].is_string()
                {
                    execution["error"] = state["providerError"].clone();
                }
                let goal_failure = c.tui_compat
                    && c.logical
                    && c.instructions.is_some()
                    && result.is_err()
                    && !interrupted
                    && plugin_storage::goal(&db, s)?["status"] == "active";
                if goal_failure {
                    let mut error = execution
                        .get("error")
                        .cloned()
                        .unwrap_or_else(|| json!({"type":"provider","message":reason}));
                    if result == Err("PROVIDER_FAILED") {
                        if let Some(message) =
                            raw_messages(&db, s)?.into_iter().rev().find(|message| {
                                message.get("role").is_some_and(|role| role.is("assistant"))
                                    && message.get("error").is_some()
                            })
                        {
                            let message = message.well_formed().value()?;
                            error = message["error"].clone();
                        }
                    }
                    goal::failed(&db, s, error["message"].as_str().unwrap_or(&reason))?;
                    execution["error"] = error;
                }
                save_execution(&db, s, &execution)?;
                let mut event = if interrupted {
                    json!({"event":"execution.interrupted","sessionID":s,"itemID":root,"reason":reason})
                } else if let Err(code) = result {
                    json!({"event":"execution.failed","sessionID":s,"itemID":root,"code":code})
                } else {
                    json!({"event":"execution.completed","sessionID":s,"itemID":root,"steps":steps})
                };
                if let Some(error) = execution.get("error").filter(|_| {
                    result == Err("PROVIDER_AUTH") || goal_failure || unavailable.is_some()
                }) {
                    event["error"] = error.clone();
                }
                if goal_failure {
                    event["_goalFailure"] = json!(true);
                }
                if unavailable.is_some() {
                    event["_modelUnavailable"] = json!(true);
                }
                if state["physicalAttempts"].is_number() {
                    event["physicalAttempts"] = state["physicalAttempts"].clone();
                }
                let goal_review = c.tui_compat
                    && c.logical
                    && c.instructions.is_some()
                    && result.is_ok()
                    && inbox(&db, s)?.is_empty()
                    && plugin_storage::goal(&db, s)?["status"] == "active";
                if goal_review {
                    event["_goalReview"] = json!(true);
                }
                emit(event);
                goal_review
            };
            result?;
            let idle = inbox(&self.db.lock().unwrap(), s)?.is_empty();
            if idle && goal::review(&c, &self.db, &self.bridge, s, request.cancel.clone()).await? {
                self.placement
                    .lock()
                    .unwrap()
                    .entries
                    .get_mut(s)
                    .unwrap()
                    .force = true;
            } else if goal_review {
                emit(json!({"event":"goal.review.settled","sessionID":s}));
            }
            {
                let mut p = self.placement.lock().unwrap();
                let e = p.entries.get_mut(s).unwrap();
                if e.observer.as_ref().is_some_and(|o| o.delivered >= o.max) {
                    stop_observer(s, e, "limit", None);
                }
            }
            tokio::task::yield_now().await;
        }
    }
    fn settled(&self, session: &str, outcome: Outcome<&'static str>) -> Result<()> {
        let mut p = self.placement.lock().unwrap();
        let Some(mut e) = p.entries.remove(session) else {
            return Ok(());
        };
        p.queue.retain(|s| s != session);
        let (reason, code) = match outcome {
            Outcome::Succeeded => (None, None),
            Outcome::Failed(code) => (None, Some(code)),
            Outcome::Interrupted(reason) => (
                Some(match reason {
                    Reason::User => "user",
                    Reason::Inactivity => "inactivity",
                    Reason::Shutdown => "shutdown",
                }),
                None,
            ),
        };
        if reason.is_some() || code.is_some() {
            if let Some(state) = &e.recovery {
                if !state["root"].is_null() || state["rootRunning"] == true {
                    let db = self.db.lock().unwrap();
                    let last = history(&db, session)?["lastExecution"].clone();
                    // Exhaustion may already have terminalized this root during
                    // startup. A shutdown terminal still represents resumable work.
                    if last["status"] == "running"
                        || last["status"] == "interrupted" && last["reason"] == "shutdown"
                    {
                        save_execution(
                            &db,
                            session,
                            &json!({"itemID":state["root"],"status":if reason.is_some(){"interrupted"}else{"failed"},"reason":reason.or(code),"steps":state["steps"]}),
                        )?;
                        emit(if let Some(reason) = reason {
                            json!({"event":"execution.interrupted","sessionID":session,"periodID":e.period_id,"itemID":state["root"],"reason":reason})
                        } else {
                            json!({"event":"execution.failed","sessionID":session,"periodID":e.period_id,"itemID":state["root"],"code":code})
                        });
                    }
                }
            }
        }
        if e.observer.is_some() {
            stop_observer(
                session,
                &mut e,
                if reason == Some("shutdown") {
                    "shutdown"
                } else if reason.is_some() {
                    "interrupted"
                } else if code.is_some() {
                    "failed"
                } else {
                    "empty"
                },
                code,
            );
        }
        if reason != Some("shutdown") {
            release(&self.db.lock().unwrap(), session)?;
        }
        if let Some(id) = e.period_id {
            emit(
                json!({"event":"execution.period.settled","sessionID":session,"periodID":id,"outcome":if reason.is_some(){"interrupted"}else if code.is_some(){"failed"}else{"succeeded"},"code":code,"reason":reason}),
            );
        }
        // Only newly admitted eligibility survives this checkpoint. Whether it
        // actually starts a successor is exclusively the Coordinator's decision.
        if !p.stopping {
            let mut next = entry(false, e.checkpoint_wake);
            next.checkpoint_wake = e.checkpoint_wake;
            p.entries.insert(session.to_owned(), next);
        }
        Ok(())
    }
}

impl Engine {
    fn new(c: Arc<Config>, db: Arc<Mutex<Connection>>, bridge: Bridge, client: Client) -> Self {
        let adapter = Arc::new(Adapter {
            c,
            db,
            vcs_selection: bridge.vcs_selection.clone(),
            bridge: Arc::new(tokio::sync::Mutex::new(bridge)),
            client,
            placement: Mutex::new(Placement {
                entries: BTreeMap::new(),
                queue: VecDeque::new(),
                seq: 0,
                stopping: false,
            }),
            coordinator: OnceLock::new(),
            failed: std::sync::atomic::AtomicBool::new(false),
            integration_state: AtomicU64::new(0),
        });
        let started = adapter.clone();
        let drain = adapter.clone();
        let settled = adapter.clone();
        let coordinator = Coordinator::new(Hooks {
            started: Arc::new(move |s| {
                let a = started.clone();
                Box::pin(async move {
                    a.started(s).await;
                })
            }),
            drain: Arc::new(move |r| {
                let a = drain.clone();
                Box::pin(async move {
                    let result = a.drain(r).await;
                    if result == Err("STORAGE_FAILED") {
                        a.failed.store(true, Ordering::SeqCst);
                    }
                    result
                })
            }),
            settled: Arc::new(move |s, o| {
                let a = settled.clone();
                Box::pin(async move {
                    if a.settled(&s, o).is_err() {
                        a.failed.store(true, Ordering::SeqCst);
                    }
                    let stopping = a.placement.lock().unwrap().stopping;
                    if stopping {
                        if let Some(coordinator) = a.coordinator.get().and_then(Weak::upgrade) {
                            coordinator
                                .interrupt(
                                    &s,
                                    Reason::Shutdown,
                                    InterruptOptions {
                                        await_settlement: false,
                                    },
                                )
                                .await;
                        }
                    }
                })
            }),
        });
        let coordinator = Arc::new(coordinator);
        adapter.coordinator.set(Arc::downgrade(&coordinator)).ok();
        Self {
            shells: shell::Registry::default(),
            adapter,
            coordinator,
            waits: BTreeMap::new(),
            seq: 0,
        }
    }
    async fn wait(
        &mut self,
        id: Value,
        resume: bool,
        future: impl Future<Output = Result<Value>> + Send + 'static,
    ) {
        let mut future = Box::pin(future);
        if let Poll::Ready(result) = futures_util::poll!(&mut future) {
            reply(id, result);
            return;
        }
        self.seq += 1;
        let (detach, mut receive) = watch::channel(false);
        let public = id.clone();
        let task = tokio::spawn(async move {
            tokio::select! {biased; _=receive.changed()=>{}, result=future=>reply(public,result)}
        });
        self.waits.insert(
            self.seq,
            Wait {
                id,
                detach,
                task,
                resume,
                cancel: None,
            },
        );
    }
    fn detach(&mut self, id: &Value) {
        for wait in self.waits.values().filter(|w| &w.id == id) {
            if let Some(cancel) = &wait.cancel {
                cancel.send_replace(true);
            } else {
                wait.detach.send_replace(true);
            }
        }
    }
    async fn tick(&mut self) -> Result<()> {
        if self.adapter.failed.load(Ordering::SeqCst) {
            return Err("STORAGE_FAILED");
        }
        let finished = self
            .waits
            .iter()
            .filter(|(_, w)| w.task.is_finished() || *w.detach.borrow())
            .map(|(k, _)| *k)
            .collect::<Vec<_>>();
        for key in finished {
            self.waits
                .remove(&key)
                .unwrap()
                .task
                .await
                .map_err(|_| "STORAGE_FAILED")?;
        }
        let active = self.coordinator.active().await;
        {
            let mut p = self.adapter.placement.lock().unwrap();
            p.entries.retain(|s, _| active.contains(s));
            p.queue.retain(|s| active.contains(s));
        }
        self.adapter.schedule();
        Ok(())
    }
    async fn wake(&self, s: &str, scope: Scope) -> Result<()> {
        self.adapter.prepare(s, false, Some(scope));
        {
            let mut p = self.adapter.placement.lock().unwrap();
            let e = p.entries.get_mut(s).unwrap();
            e.checkpoint_wake = widen(e.checkpoint_wake, scope);
        }
        self.coordinator.wake(s, scope).await;
        self.adapter.persist(s)
    }
    fn instruction_command(&self, request: &Json, op: &str, adapter: bool) -> Result<Json> {
        let session = request
            .get("sessionID")
            .and_then(Json::text)
            .ok_or("INVALID_REQUEST")?;
        if !identifier(&json!(session)) {
            return Err("INVALID_REQUEST");
        }
        let db = self.adapter.db.lock().unwrap();
        if op == "session.history" {
            let mut value = public_history(&db, &session)?;
            let revert = if adapter
                && self.adapter.c.tui_compat
                && request.get("_revert") == Some(&Json::Bool(true))
            {
                session_transitions::staged(&db, &session)?
            } else {
                None
            };
            if let Some(revert) = revert {
                value.set("revert", Json::from_value(&revert));
            }
            return Ok(value);
        }
        history(&db, &session)?;
        if self.adapter.c.instructions.is_none() {
            return Err("INVALID_REQUEST");
        }
        instructions::command(&db, &session, op, request)
    }
    async fn command(
        &mut self,
        r: &Value,
        id: Value,
        public_id: Value,
        adapter: bool,
    ) -> Result<Option<Value>> {
        let op = r["op"].as_str().ok_or("INVALID_REQUEST")?;
        if op == "shell.create" {
            let profile = &self.adapter.c;
            if adapter
                || !profile.logical
                || profile.tool_policy != "shell"
                || profile.permission.is_some()
                || profile.filesystem_policy.is_some()
                || profile.shell_network_policy.is_some()
            {
                return Err("INVALID_REQUEST");
            }
            return self.shells.create(r, &profile.directory).map(Some);
        }
        if op == "shell.stop" {
            if adapter {
                return Err("INVALID_REQUEST");
            }
            return self.shells.stop(r).map(Some);
        }
        if op == "shell.output" {
            if adapter {
                return Err("INVALID_REQUEST");
            }
            return self.shells.output(r).map(Some);
        }
        if op == "shell.get" {
            if adapter {
                return Err("INVALID_REQUEST");
            }
            return self.shells.get(r).map(Some);
        }
        // The adapter capability comes from the private transport envelope,
        // never from public JSONL or HTTP request fields.
        if op == "session.stats.snapshot" {
            if !adapter || !self.adapter.c.tui_compat || !identifier(&r["sessionID"]) {
                return Err("INVALID_REQUEST");
            }
            let db = self.adapter.db.lock().unwrap();
            let session = r["sessionID"].as_str().unwrap();
            let mut statement = db.prepare("SELECT event FROM inbox_events WHERE session=? AND kind IN ('session.usage.recorded','session.fork') ORDER BY seq")
                .map_err(|_| "STORAGE_FAILED")?;
            let events = statement
                .query_map([session], |row| row.get::<_, String>(0))
                .map_err(|_| "STORAGE_FAILED")?
                .map(|row| {
                    serde_json::from_str::<Value>(&row.map_err(|_| "STORAGE_FAILED")?)
                        .map_err(|_| "STORAGE_FAILED")
                })
                .collect::<Result<Vec<_>>>()?;
            let messages: Value =
                serde_json::from_str(&Json::Array(raw_messages(&db, session)?).compact())
                    .map_err(|_| "STORAGE_FAILED")?;
            return Ok(Some(json!({"messages":messages,"events":events})));
        }
        let admission = adapter && r["admission"] == true;
        let c = if op == "session.create" {
            let directory = match r.get("location") {
                None => self.adapter.c.directory.clone(),
                Some(location) => {
                    if location.as_object().is_none_or(|object| object.len() != 1) {
                        return Err("INVALID_REQUEST");
                    }
                    let path = location["directory"].as_str().ok_or("INVALID_REQUEST")?;
                    if !Path::new(path).is_absolute() {
                        return Err("INVALID_REQUEST");
                    }
                    path.to_owned()
                }
            };
            if let Some(profile) = self.adapter.c.location(&directory) {
                profile.clone()
            } else if self.adapter.c.locations.is_empty() && directory == self.adapter.c.directory {
                self.adapter.c.clone()
            } else {
                return Err("INVALID_REQUEST");
            }
        } else if identifier(&r["sessionID"]) {
            // Missing Sessions and malformed requests remain owned by each
            // operation's validation below, rather than Location dispatch.
            match self
                .adapter
                .resolve_location(r["sessionID"].as_str().unwrap())
            {
                Ok(profile) => profile,
                Err("NOT_FOUND") => self.adapter.c.clone(),
                Err("DIRECTORY_MISMATCH") if op == "session.diff" => return Err("INVALID_REQUEST"),
                Err(code) => return Err(code),
            }
        } else {
            self.adapter.c.clone()
        };
        let c = if op == "session.create" && identifier(&r["sessionID"]) {
            let session = r["sessionID"].as_str().unwrap();
            let exists: bool = self
                .adapter
                .db
                .lock()
                .unwrap()
                .query_row(
                    "SELECT EXISTS(SELECT 1 FROM sessions WHERE id=?)",
                    [session],
                    |row| row.get(0),
                )
                .map_err(|_| "STORAGE_FAILED")?;
            if exists {
                self.adapter.resolve_location(session)?
            } else {
                c
            }
        } else {
            c
        };
        if op == "application.call" {
            if !adapter || !c.tui_compat || !r["input"].is_object() {
                return Err("INVALID_REQUEST");
            }
            let commands = r["input"]["operation"] == "commands";
            if !commands
                && (r["input"]["operation"] != "rpc"
                    || !r["input"]["rpcID"].is_string()
                    || !r["input"]["method"].is_string())
            {
                return Err("INVALID_REQUEST");
            }
            let absent = || {
                if commands {
                    json!([])
                } else {
                    json!({"ok":false,"type":"rpc.unavailable","message":format!("RPC is unavailable: {}", r["input"]["rpcID"].as_str().unwrap_or(""))})
                }
            };
            if c.plugins.is_null() || self.adapter.integration_state.load(Ordering::SeqCst) != 1 {
                return Ok(Some(absent()));
            }
            let Ok(mut bridge) = self.adapter.bridge.try_lock() else {
                return Ok(Some(absent()));
            };
            let instance = bridge
                .instances
                .iter()
                .find(|(saved, _)| *saved == json!({"directory":c.directory,"plugins":c.plugins}))
                .map(|(_, handle)| handle.clone());
            let Some(instance) = instance else {
                return Ok(Some(absent()));
            };
            return bridge
                .call(json!({"op":"application.call","instance":instance,"input":r["input"]}))
                .await
                .map(Some);
        }
        if op == "plugin.list" {
            if !adapter || !c.tui_compat {
                return Err("INVALID_REQUEST");
            }
            if self.adapter.integration_state.load(Ordering::SeqCst) == 0 {
                return Ok(Some(json!([])));
            }
            let Ok(mut bridge) = self.adapter.bridge.try_lock() else {
                return Ok(Some(json!([])));
            };
            let selection = if c.plugins.is_null() {
                json!({"mode":"effect","paths":[]})
            } else {
                c.plugins.clone()
            };
            let instance = bridge
                .instances
                .iter()
                .find(|(saved, _)| *saved == json!({"directory":c.directory,"plugins":selection}))
                .map(|(_, handle)| handle.clone());
            let Some(instance) = instance else {
                return Ok(Some(json!([])));
            };
            return bridge
                .call(json!({"op":"plugins.list","instance":instance}))
                .await
                .map(Some);
        }
        if op == "generate.text" {
            if !adapter || !c.tui_compat || self.waits.len() >= 8 {
                return Err("INVALID_REQUEST");
            }
            let (cancel, signal) = opencode_rust::session_execution::CancelSignal::channel();
            let request = r.clone();
            let bridge = self.adapter.bridge.clone();
            let public = id.clone();
            self.seq += 1;
            let identity = format!("generation-{}-{}", std::process::id(), self.seq);
            let task = tokio::spawn(async move {
                reply(
                    public,
                    stateless::text(c, bridge, request, identity, signal).await,
                );
            });
            let (detach, _) = watch::channel(false);
            self.waits.insert(
                self.seq,
                Wait {
                    id,
                    detach,
                    task,
                    resume: false,
                    cancel: Some(cancel),
                },
            );
            return Ok(None);
        }
        if op == "vcs.call" {
            if !adapter || !c.tui_compat {
                return Err("INVALID_REQUEST");
            }
            if c.plugins["mode"] != "effect"
                || self.adapter.integration_state.load(Ordering::SeqCst) == 0
            {
                return Ok(Some(json!({"handled":false})));
            }
            let binding = json!({"directory":c.directory,"plugins":c.plugins}).to_string();
            if !self
                .adapter
                .vcs_selection
                .lock()
                .unwrap()
                .get(&binding)
                .copied()
                .unwrap_or(false)
            {
                return Ok(Some(json!({"handled":false})));
            }
            let mut bridge = self.adapter.bridge.try_lock().map_err(|_| "BUSY")?;
            let instance = bridge
                .instances
                .iter()
                .find(|(saved, _)| *saved == json!({"directory":c.directory,"plugins":c.plugins}))
                .map(|(_, handle)| handle.clone());
            let Some(instance) = instance else {
                return Ok(Some(json!({"handled":false})));
            };
            return bridge.call(json!({"op":"vcs.call","instance":instance,"operation":r["operation"],"input":r["input"]})).await.map(Some);
        }
        if op == "mcp.control" {
            if !adapter || !c.tui_compat {
                return Err("INVALID_REQUEST");
            }
            return c
                .mcp_auth
                .control(
                    r["name"].as_str().ok_or("INVALID_REQUEST")?,
                    r["action"].as_str().ok_or("INVALID_REQUEST")?,
                )
                .await
                .map(Some);
        }
        if op == "mcp.list" {
            if !adapter || !c.tui_compat {
                return Err("INVALID_REQUEST");
            }
            return Ok(Some(json!(c.mcp_auth.servers())));
        }
        if op == "claude.call" {
            if !adapter || !c.tui_compat || !r["input"].is_object() {
                return Err("INVALID_REQUEST");
            }
            if r["input"]["operation"] == "models" {
                let saved: Option<String> = self.adapter.db.lock().unwrap().query_row(
                    "SELECT value FROM plugin_storage WHERE plugin_id='opencode.provider.claude-agent' AND key='public-models'", [], |row| row.get(0)
                ).optional().map_err(|_| "STORAGE_FAILED")?;
                return saved
                    .map(|value| serde_json::from_str(&value).map_err(|_| "STORAGE_FAILED"))
                    .transpose()
                    .map(|value| Some(value.unwrap_or_else(|| json!([]))));
            }
            if self.adapter.integration_state.load(Ordering::SeqCst) != 1 {
                return Err("NOT_FOUND");
            }
            if r["input"]["operation"] == "text" {
                if c.provider_disabled {
                    return Err("PROVIDER_DISABLED");
                }
                if self.waits.len() >= 8 {
                    return Err("BUSY");
                }
                let bridge = self.adapter.bridge.clone();
                let request = r.clone();
                let public = id.clone();
                let task = tokio::spawn(async move {
                    let mut bridge = bridge.lock().await;
                    let selection = if c.plugins.is_null() {
                        json!({"mode":"effect","paths":[]})
                    } else {
                        c.plugins.clone()
                    };
                    let instance = bridge
                        .instances
                        .iter()
                        .find(|(saved, _)| {
                            *saved == json!({"directory":c.directory,"plugins":selection})
                        })
                        .map(|(_, handle)| handle.clone());
                    let result = if let Some(instance) = instance {
                        bridge.call(json!({"op":"claude.call","instance":instance,"input":request["input"],"timeoutMs":70000})).await
                    } else {
                        Err("NOT_FOUND")
                    };
                    reply(public, result);
                });
                self.seq += 1;
                let (detach, _) = watch::channel(false);
                self.waits.insert(
                    self.seq,
                    Wait {
                        id,
                        detach,
                        task,
                        resume: false,
                        cancel: None,
                    },
                );
                return Ok(None);
            }
            let selection = if c.plugins.is_null() {
                json!({"mode":"effect","paths":[]})
            } else {
                c.plugins.clone()
            };
            let mut bridge = self.adapter.bridge.try_lock().map_err(|_| "BUSY")?;
            let instance = bridge
                .instances
                .iter()
                .find(|(saved, _)| *saved == json!({"directory":c.directory,"plugins":selection}))
                .map(|(_, handle)| handle.clone())
                .ok_or("NOT_FOUND")?;
            return bridge.call(json!({"op":"claude.call","instance":instance,"input":r["input"],"timeoutMs":70000})).await.map(Some);
        }
        if op == "integration.call" {
            if !adapter || !c.tui_compat || !r["input"].is_object() {
                return Err("INVALID_REQUEST");
            }
            let operation = r["input"]["operation"].as_str().ok_or("INVALID_REQUEST")?;
            let native = c.mcp_auth.integrations();
            if operation == "remove"
                && c.mcp_auth
                    .remove_credential(
                        r["input"]["credentialID"]
                            .as_str()
                            .ok_or("INVALID_REQUEST")?,
                    )
                    .await?
            {
                return Ok(Some(Value::Null));
            }
            if operation != "list"
                && r["input"]["integrationID"]
                    .as_str()
                    .is_some_and(|id| c.mcp_auth.owns(id))
            {
                return c.mcp_auth.call(&r["input"]).await.map(Some);
            }
            if c.plugins["mode"] != "effect" {
                return if operation == "list" {
                    Ok(Some(json!(native)))
                } else if operation == "remove" {
                    Ok(Some(Value::Null))
                } else {
                    Err("NOT_FOUND")
                };
            }
            if !["list", "get", "connect", "status", "complete", "remove"].contains(&operation) {
                return Err("INVALID_REQUEST");
            }
            let state = self.adapter.integration_state.load(Ordering::SeqCst);
            if state == 2 {
                return Err("BRIDGE_FAILED");
            }
            if state == 0 {
                return if operation == "list" {
                    Ok(Some(json!(native)))
                } else {
                    Err("NOT_FOUND")
                };
            }
            // Initialization runs independently. Reads never wait for plugin
            // activation or create an SDK instance from an HTTP handler.
            let mut bridge = self.adapter.bridge.try_lock().map_err(|_| "BUSY")?;
            let instance = bridge
                .instances
                .iter()
                .find(|(saved, _)| *saved == json!({"directory":c.directory,"plugins":c.plugins}))
                .map(|(_, handle)| handle.clone());
            let instance = instance.ok_or("BRIDGE_FAILED")?;
            let value = bridge
                .call(json!({"op":"integration.call","instance":instance,"input":r["input"]}))
                .await?;
            if operation == "list" {
                let mut integrations = value.as_array().cloned().ok_or("BRIDGE_FAILED")?;
                integrations.extend(native);
                return Ok(Some(json!(integrations)));
            }
            return Ok(Some(value));
        }
        if op == "goal.get" {
            if !adapter || !c.tui_compat {
                return Err("INVALID_REQUEST");
            }
            let session = r["sessionID"].as_str().ok_or("INVALID_REQUEST")?;
            return plugin_storage::goal(&self.adapter.db.lock().unwrap(), session).map(Some);
        }
        if op == "reference.list" {
            return c.references.clone().map(Some);
        }
        if op == "form.list" || op.starts_with("session.form.") {
            match form::control(&c.forms, &self.adapter.db, &self.adapter.bridge, r).await {
                Ok(value) => return Ok(Some(value)),
                Err(error) => {
                    emit(json!({"id":id,"ok":false,"error":error.value()}));
                    return Ok(None);
                }
            }
        }
        if op.starts_with("permission.") || op.starts_with("session.permission.") {
            return permission::control(&c, &self.adapter.db.lock().unwrap(), r).map(Some);
        }
        if op == "session.execution.active" {
            return Ok(Some(json!(self.coordinator.active().await)));
        }
        if !identifier(&r["sessionID"]) {
            return Err("INVALID_REQUEST");
        }
        let s = r["sessionID"].as_str().unwrap();
        if adapter && op == "session.restartNotice.list" {
            return session_storage::restart_notices(&self.adapter.db.lock().unwrap(), s).map(Some);
        }
        if matches!(
            op,
            "session.fork"
                | "session.revert.stage"
                | "session.revert.clear"
                | "session.revert.commit"
        ) {
            let active = self.coordinator.is_active(s).await;
            if op != "session.fork" {
                return session_transitions::file_command(
                    &self.adapter.db,
                    &self.adapter.bridge,
                    &c,
                    s,
                    op,
                    r,
                    active,
                )
                .await
                .map(Some);
            }
            return session_transitions::command(
                &mut self.adapter.db.lock().unwrap(),
                s,
                op,
                r,
                active,
            )
            .map(Some);
        }
        if op == "session.create" {
            if let Some(rules) = r.get("permissions") {
                if c.permission.is_none() {
                    return Err("PERMISSION_DISABLED");
                }
                if !permission::valid_rules(rules) {
                    return Err("INVALID_REQUEST");
                }
            }
            let selected = match r.get("plugins") {
                Some(value) => validate_selection(value)?,
                None => c.plugins.clone(),
            };
            let exists = self
                .adapter
                .db
                .lock()
                .unwrap()
                .query_row("SELECT id FROM sessions WHERE id=?", [s], |row| {
                    row.get::<_, String>(0)
                })
                .optional()
                .map_err(|_| "STORAGE_FAILED")?
                .is_some();
            if !exists {
                self.adapter
                    .bridge
                    .lock()
                    .await
                    .instance(&c, &selected)
                    .await?;
                let db = self.adapter.db.lock().unwrap();
                db.execute_batch("SAVEPOINT create_session;")
                    .map_err(|_| "STORAGE_FAILED")?;
                let saved = (|| {
                    db.execute("INSERT INTO sessions(id) VALUES (?)", [s])
                        .map_err(|_| "STORAGE_FAILED")?;
                    db.execute(
                        "INSERT INTO session_locations VALUES (?,?)",
                        params![s, c.directory],
                    )
                    .map_err(|_| "STORAGE_FAILED")?;
                    db.execute(
                        "INSERT INTO plugin_selections VALUES (?,?)",
                        params![s, selected.to_string()],
                    )
                    .map_err(|_| "STORAGE_FAILED")?;
                    if adapter && c.tui_compat {
                        crate::model_selection::create(
                            &db,
                            &c.catalog,
                            s,
                            r["agent"].as_str(),
                            r.get("model"),
                        )?;
                    }
                    if c.permission.is_some() {
                        db.execute(
                            "INSERT INTO session_permission VALUES (?,?)",
                            params![
                                s,
                                r.get("permissions")
                                    .cloned()
                                    .unwrap_or(json!([]))
                                    .to_string()
                            ],
                        )
                        .map_err(|_| "STORAGE_FAILED")?;
                    }
                    db.execute_batch("RELEASE create_session;")
                        .map_err(|_| "STORAGE_FAILED")
                })();
                if saved.is_err() {
                    let _ = db.execute_batch("ROLLBACK TO create_session; RELEASE create_session;");
                }
                saved?;
            }
            return Ok(Some(json!({"sessionID":s})));
        }
        if op == "session.log.page" {
            if !adapter
                || ["after", "through", "fragmentSeq", "offset"]
                    .iter()
                    .any(|key| {
                        r.get(*key).is_some_and(|value| {
                            value
                                .as_u64()
                                .is_none_or(|value| value > 9_007_199_254_740_991)
                        })
                    })
            {
                return Err("INVALID_REQUEST");
            }
            let fragment = match (r.get("fragmentSeq"), r.get("offset")) {
                (Some(seq), Some(offset)) => Some((
                    seq.as_u64().ok_or("INVALID_REQUEST")?,
                    offset.as_u64().ok_or("INVALID_REQUEST")?,
                )),
                (None, None) => None,
                _ => return Err("INVALID_REQUEST"),
            };
            return event_log::page(
                &self.adapter.db.lock().unwrap(),
                s,
                r.get("after").and_then(Value::as_u64),
                r.get("through").and_then(Value::as_u64),
                fragment,
            )
            .map(Some);
        }
        // A private page is bounded by the serialized reply, including its envelope.
        if op == "session.admission.page" {
            if !adapter {
                return Err("INVALID_REQUEST");
            }
            let db = self.adapter.db.lock().unwrap();
            let exists: bool = db
                .query_row(
                    "SELECT EXISTS(SELECT 1 FROM sessions WHERE id=?)",
                    [s],
                    |row| row.get(0),
                )
                .map_err(|_| "STORAGE_FAILED")?;
            if !exists {
                return Err("NOT_FOUND");
            }
            let ids = r["itemIDs"].as_array().ok_or("INVALID_REQUEST")?;
            if ids.is_empty() || ids.len() > 128 || ids.iter().any(|id| !identifier(id)) {
                return Err("INVALID_REQUEST");
            }
            let mut items = Vec::new();
            let mut bytes = serde_json::to_vec(&json!({"id":id,"ok":true,
                "result":{"items":[],"next":0}}))
            .map_err(|_| "STORAGE_FAILED")?
            .len();
            for item in ids {
                let value = stored_admission(&db, s, item.as_str().unwrap(), false)?;
                let size = serde_json::to_vec(&value)
                    .map_err(|_| "STORAGE_FAILED")?
                    .len();
                let count = items.len() + 1;
                let digits = count.to_string().len();
                let previous_digits = items.len().to_string().len();
                let added = size + usize::from(!items.is_empty()) + digits - previous_digits;
                if bytes + added > 2_097_152 {
                    break;
                }
                bytes += added;
                items.push(value);
            }
            // An empty page directs the adapter to the pre-existing scalar envelope.
            return Ok(Some(json!({"next":items.len(),"items":items})));
        }
        // Adapter-only bounded recovery read; not forwarded by the HTTP router.
        if op == "session.admission.get" {
            if !adapter {
                return Err("INVALID_REQUEST");
            }
            let exists: bool = self
                .adapter
                .db
                .lock()
                .unwrap()
                .query_row(
                    "SELECT EXISTS(SELECT 1 FROM sessions WHERE id=?)",
                    [s],
                    |row| row.get(0),
                )
                .map_err(|_| "STORAGE_FAILED")?;
            if !exists {
                return Err("NOT_FOUND");
            }
            if !identifier(&r["itemID"]) {
                return Err("INVALID_REQUEST");
            }
            return stored_admission(
                &self.adapter.db.lock().unwrap(),
                s,
                r["itemID"].as_str().unwrap(),
                r["history"] != true,
            )
            .map(Some);
        }
        let h = history(&self.adapter.db.lock().unwrap(), s)?;
        if op == "session.command.render" {
            if !adapter || !c.tui_compat || c.instructions.is_none() || self.waits.len() >= 8 {
                return Err("INVALID_REQUEST");
            }
            let (cancel, signal) = opencode_rust::session_execution::CancelSignal::channel();
            let request = r.clone();
            let db = self.adapter.db.clone();
            let session = s.to_owned();
            let public = id.clone();
            let task = tokio::spawn(async move {
                reply(
                    public,
                    command_invocation::render(c, db, &session, &request, signal).await,
                );
            });
            let (detach, _) = watch::channel(false);
            self.seq += 1;
            self.waits.insert(
                self.seq,
                Wait {
                    id,
                    detach,
                    task,
                    resume: false,
                    cancel: Some(cancel),
                },
            );
            return Ok(None);
        }
        if op == "session.model.set" {
            if !adapter || !c.tui_compat {
                return Err("INVALID_REQUEST");
            }
            if self.coordinator.is_active(s).await {
                return Err("BUSY");
            }
            let db = self.adapter.db.lock().unwrap();
            db.execute_batch("SAVEPOINT select_model;")
                .map_err(|_| "STORAGE_FAILED")?;
            let changed = (|| {
                let (previous, model) =
                    crate::model_selection::switch(&db, &c.catalog, s, &r["model"])?;
                let id: String = db
                    .query_row("SELECT 'msg_' || lower(hex(randomblob(16)))", [], |row| {
                        row.get(0)
                    })
                    .map_err(|_| "STORAGE_FAILED")?;
                append(
                    &db,
                    s,
                    vec![
                        json!({"id":id,"type":"model-switched","model":r["model"],"previous":previous,"time":{"created":retry::now()}}),
                    ],
                )?;
                Ok(model)
            })();
            match changed {
                Ok(model) => {
                    db.execute_batch("RELEASE select_model;")
                        .map_err(|_| "STORAGE_FAILED")?;
                    return Ok(Some(model));
                }
                Err(code) => {
                    let _ = db.execute_batch("ROLLBACK TO select_model; RELEASE select_model;");
                    return Err(code);
                }
            }
        }
        if op == "session.goal.start" {
            if !adapter || !c.tui_compat || !r["text"].is_string() {
                return Err("INVALID_REQUEST");
            }
            if self.coordinator.is_active(s).await {
                return Err("BUSY");
            }
            goal::start(
                &self.adapter.db.lock().unwrap(),
                s,
                r["text"].as_str().unwrap(),
            )?;
            self.adapter.prepare(s, true, Some(Scope::Input));
            self.coordinator.wake(s, Scope::Input).await;
            self.adapter.persist(s)?;
            return Ok(Some(Value::Null));
        }
        if op == "session.skill.admit" {
            if !adapter
                || !c.tui_compat
                || !r["skill"].is_string()
                || !r["name"].is_string()
                || !r["text"].is_string()
                || !identifier(&r["messageID"])
                || !r["resume"].is_boolean()
            {
                return Err("INVALID_REQUEST");
            }
            if self.coordinator.is_active(s).await {
                return Err("BUSY");
            }
            append(
                &self.adapter.db.lock().unwrap(),
                s,
                vec![
                    json!({"id":r["messageID"],"type":"skill","skill":r["skill"],"name":r["name"],"text":r["text"],"time":{"created":retry::now()}}),
                ],
            )?;
            if r["resume"] == true {
                self.adapter.prepare(s, true, Some(Scope::Input));
                self.coordinator.wake(s, Scope::Input).await;
                self.adapter.persist(s)?;
            }
            return Ok(Some(Value::Null));
        }
        if op == "session.history" {
            return Ok(Some(h));
        }
        if op == "session.diff" {
            if self.coordinator.is_active(s).await || h["lastExecution"]["status"] == "running" {
                return Err("INVALID_REQUEST");
            }
            let selected = snapshot::select(&self.adapter.db.lock().unwrap(), s, r)?;
            let Some(selected) = selected else {
                return Ok(Some(json!({"data":[]})));
            };
            let result = self
                .adapter
                .bridge
                .lock()
                .await
                .call(json!({
                    "op":"snapshot.diff",
                    "directory":selected["directory"],
                    "database":c.db,
                    "from":selected["from"],
                    "to":selected["to"],
                }))
                .await
                .map_err(|_| "INVALID_REQUEST")?;
            return Ok(Some(result));
        }
        if op == "session.control.admit" && adapter
            || matches!(op, "session.move" | "session.compact")
        {
            let item =
                if op == "session.move" || op == "session.compact" && r.get("itemID").is_none() {
                    self.adapter
                        .db
                        .lock()
                        .unwrap()
                        .query_row("SELECT 'inbox_' || lower(hex(randomblob(16)))", [], |row| {
                            row.get::<_, String>(0)
                        })
                        .map_err(|_| "STORAGE_FAILED")?
                } else {
                    r["itemID"]
                        .as_str()
                        .filter(|_| identifier(&r["itemID"]))
                        .ok_or("INVALID_REQUEST")?
                        .to_owned()
                };
            let kind = match op {
                "session.move" => "move",
                "session.compact" => "compaction",
                _ => r["type"]
                    .as_str()
                    .filter(|kind| matches!(*kind, "move" | "compaction"))
                    .ok_or("INVALID_REQUEST")?,
            };
            let delivery = match r.get("delivery") {
                None => "steer",
                Some(value) => value
                    .as_str()
                    .filter(|mode| matches!(*mode, "queue" | "steer"))
                    .ok_or("INVALID_REQUEST")?,
            };
            // Resolve filesystem and VCS state before acquiring the admission write lock.
            let payload = if kind == "move" {
                let mut allowed = self.adapter.c.locations.keys().cloned().collect::<Vec<_>>();
                allowed.push(self.adapter.c.directory.clone());
                let directory = session_storage::directory(&self.adapter.db.lock().unwrap(), s)?;
                session_storage::control::destination(
                    &directory,
                    r["directory"].as_str().ok_or("INVALID_REQUEST")?,
                    &allowed,
                )?
            } else {
                json!({})
            };
            let source = session_storage::directory(&self.adapter.db.lock().unwrap(), s)?;
            let source_unavailable = kind == "move" && !Path::new(&source).is_dir();
            let active = self.coordinator.is_active(s).await;
            let result = {
                let placement = self.adapter.placement.lock().unwrap();
                let mut db = self.adapter.db.lock().unwrap();
                let transaction = db.transaction().map_err(|_| "STORAGE_FAILED")?;
                if source_unavailable
                    && !active
                    && !placement.entries.get(s).is_some_and(|entry| entry.selected)
                    && session_storage::directory(&transaction, s)? == source
                    && !Path::new(&source).is_dir()
                {
                    let mut events = session_storage::control::cancel_moves(&transaction, s)?;
                    events.extend(session_storage::control::apply_move(
                        &transaction,
                        s,
                        &payload,
                        None,
                    )?);
                    if let Some(mut state) = claim(&transaction, s)? {
                        let destination = payload["location"]["directory"]
                            .as_str()
                            .ok_or("STORAGE_FAILED")?;
                        let target = self
                            .adapter
                            .c
                            .location(destination)
                            .map(Arc::as_ref)
                            .unwrap_or(&self.adapter.c);
                        state["policy"] = policy(target);
                        save_claim(&transaction, s, &state)?;
                    }
                    transaction.commit().map_err(|_| "STORAGE_FAILED")?;
                    for mut event in events {
                        event["event"] = event["type"].clone();
                        event["sessionID"] = json!(s);
                        emit(event);
                    }
                    Value::Null
                } else {
                    let sequence = projection::sequence(&transaction, s, 0)?;
                    let event = session_storage::control::admit(
                        &transaction,
                        s,
                        &item,
                        kind,
                        payload,
                        delivery,
                    )?;
                    let admitted = event["durable"]["seq"].as_u64() == Some(sequence);
                    let mode: i64 = transaction
                        .query_row(
                            "SELECT pending FROM items WHERE id=?",
                            [event["data"]["inboxID"].as_str().ok_or("STORAGE_FAILED")?],
                            |row| row.get(0),
                        )
                        .map_err(|_| "STORAGE_FAILED")?;
                    transaction.commit().map_err(|_| "STORAGE_FAILED")?;
                    json!({"event":event,"admitted":admitted,"delivery":if mode==2 {"steer"} else {"queue"}})
                }
            };
            if result.is_null() {
                self.wake(s, Scope::Input).await?;
                return Ok(Some(Value::Null));
            }
            let explicit_compaction = kind == "compaction" && {
                let directory =
                    session_storage::runtime_directory(&self.adapter.db.lock().unwrap(), s)?;
                self.adapter
                    .c
                    .location(&directory)
                    .map(Arc::as_ref)
                    .unwrap_or(&self.adapter.c)
                    .model_route
                    .is_some()
            };
            if result["admitted"] == true
                && (kind == "move" || explicit_compaction || delivery == "steer")
            {
                if let Err(code) = self
                    .wake(
                        s,
                        if kind == "move" || explicit_compaction {
                            Scope::Input
                        } else {
                            Scope::Steer
                        },
                    )
                    .await
                {
                    eprintln!("warning: committed control advisory wake failed: {code}");
                }
            }
            if op != "session.control.admit" {
                let event = &result["event"];
                return Ok(Some(
                    json!({"id":event["data"]["inboxID"],"sessionID":s,"type":kind,"payload":event["data"]["item"]["payload"],"delivery":result["delivery"],"time":{"created":event["created"]}}),
                ));
            }
            return Ok(Some(result));
        }
        if op == "session.inbox.list" {
            let items = inbox(&self.adapter.db.lock().unwrap(), s)?
                .into_iter()
                .map(|item| {
                    if matches!(item["type"].as_str(),Some("move"|"compaction")) {
                        return json!({"itemID":item["itemID"],"delivery":item["delivery"],"type":item["type"],"payload":item["payload"],"time":item["time"]});
                    }
                    json!({"itemID":item["itemID"],"text":item["text"],"delivery":item["delivery"]})
                })
                .collect::<Vec<_>>();
            return Ok(Some(json!(items)));
        }
        if op == "session.execution.isActive" {
            return Ok(Some(json!(self.coordinator.is_active(s).await)));
        }
        if op == "session.wake" {
            let scope = match r.get("scope") {
                None => Scope::Input,
                Some(v) if v == "input" => Scope::Input,
                Some(v) if v == "steer" => Scope::Steer,
                _ => return Err("INVALID_REQUEST"),
            };
            self.wake(s, scope).await?;
            return Ok(Some(Value::Null));
        }
        if ["session.resume", "session.awaitIdle", "session.interrupt"].contains(&op) {
            if op == "session.interrupt"
                && ["resume", "awaitSettlement"]
                    .iter()
                    .any(|key| r.get(key).is_some_and(|v| !v.is_boolean()))
            {
                return Err("INVALID_REQUEST");
            }
            let wait = op != "session.interrupt" || r["awaitSettlement"] == true;
            if wait && self.waits.len() >= 8 {
                return Err("BUSY");
            }
            let coordinator = self.coordinator.clone();
            let session = s.to_owned();
            if op == "session.resume" {
                if !self.coordinator.is_active(s).await {
                    self.adapter.prepare(s, true, Some(Scope::Input));
                }
                let adapter = self.adapter.clone();
                self.wait(id, op == "session.resume", async move {
                    let outcome = coordinator.run(&session).await;
                    if adapter.failed.load(Ordering::SeqCst) {
                        return Err("STORAGE_FAILED");
                    }
                    match outcome {
                        Outcome::Succeeded => Ok(Value::Null),
                        Outcome::Failed(code) => Err(code),
                        Outcome::Interrupted(_) => Err("INTERRUPTED"),
                    }
                })
                .await;
                return Ok(None);
            }
            if op == "session.awaitIdle" {
                let adapter = self.adapter.clone();
                self.wait(id, false, async move {
                    coordinator.await_idle(&session).await;
                    if adapter.failed.load(Ordering::SeqCst) {
                        return Err("STORAGE_FAILED");
                    }
                    Ok(Value::Null)
                })
                .await;
                return Ok(None);
            }
            let queued = {
                let mut p = self.adapter.placement.lock().unwrap();
                if let Some(e) = p.entries.get_mut(s) {
                    if !e.selected {
                        e.gate.send_replace(Some(false));
                        true
                    } else {
                        false
                    }
                } else {
                    false
                }
            };
            let interrupted = self
                .coordinator
                .interrupt(
                    s,
                    Reason::User,
                    InterruptOptions {
                        await_settlement: false,
                    },
                )
                .await;
            if interrupted {
                if let Some(e) = self.adapter.placement.lock().unwrap().entries.get_mut(s) {
                    e.stop_reason = Some("user");
                    e.checkpoint_wake = None;
                }
                self.adapter.persist(s)?;
            }
            if queued {
                self.adapter
                    .placement
                    .lock()
                    .unwrap()
                    .queue
                    .retain(|key| key != s);
            }
            if wait {
                self.wait(id, op == "session.resume", async move {
                    coordinator
                        .interrupt(
                            &session,
                            Reason::User,
                            InterruptOptions {
                                await_settlement: true,
                            },
                        )
                        .await;
                    Ok(json!({"interrupted":interrupted}))
                })
                .await;
            }
            if r["resume"] == true
                && inbox(&self.adapter.db.lock().unwrap(), s)?
                    .iter()
                    .any(|v| v["delivery"] == "steer")
            {
                self.wake(s, Scope::Steer).await?;
            }
            return Ok(if wait {
                None
            } else {
                Some(json!({"interrupted":interrupted}))
            });
        }
        if op == "session.drain" {
            let max = match r.get("maxItems") {
                None => 32,
                Some(v) => v
                    .as_u64()
                    .filter(|v| (1..=32).contains(v))
                    .ok_or("INVALID_REQUEST")?,
            };
            if self
                .adapter
                .placement
                .lock()
                .unwrap()
                .entries
                .get(s)
                .is_some_and(|e| e.observer.is_some())
            {
                return Err("CONFLICT");
            }
            let items = inbox(&self.adapter.db.lock().unwrap(), s)?;
            if !self.coordinator.is_active(s).await {
                preflight_batch(&self.adapter.db.lock().unwrap(), s, &initial_batch(&items))?;
            }
            if !items.is_empty() {
                self.adapter.prepare(s, false, None);
                self.adapter
                    .placement
                    .lock()
                    .unwrap()
                    .entries
                    .get_mut(s)
                    .unwrap()
                    .observer = Some(Observer {
                    id: public_id.clone(),
                    max,
                    delivered: 0,
                });
                // Observer eligibility is separate from independently admitted intent.
                self.coordinator.wake(s, Scope::Input).await;
                self.adapter.persist(s)?;
            }
            // Register admission before acknowledging it; publish observer events
            // afterward, using the public correlation rather than the transport ID.
            reply(id, Ok(Value::Null));
            emit(json!({"event":"drain.started","sessionID":s,"drainID":public_id}));
            if items.is_empty() {
                emit(
                    json!({"event":"drain.stopped","sessionID":s,"drainID":public_id,"delivered":0,"reason":"empty","code":null}),
                );
            }
            return Ok(None);
        }

        if ![
            "session.prompt",
            "session.enqueue",
            "session.steer",
            "session.inbox.cancel",
            "session.inbox.update",
        ]
        .contains(&op)
            || !identifier(&r["itemID"])
        {
            return Err("INVALID_REQUEST");
        }
        let item = r["itemID"].as_str().unwrap();
        let released = admission && v2_cancelled(&self.adapter.db.lock().unwrap(), item)?;
        let notice: bool = self
            .adapter
            .db
            .lock()
            .unwrap()
            .query_row(
                "SELECT EXISTS(SELECT 1 FROM job_notifications WHERE notification_id=?1) OR (?2 AND EXISTS(SELECT 1 FROM admission_events WHERE item=?1 AND json_extract(event,'$.data.item.type')='synthetic'))",
                params![item, !released && ["session.prompt", "session.enqueue", "session.steer"].contains(&op)],
                |row| row.get(0),
            )
            .map_err(|_| "STORAGE_FAILED")?;
        if notice {
            return Err("CONFLICT");
        }
        let old = self
            .adapter
            .db
            .lock()
            .unwrap()
            .query_row(
                "SELECT session,pending FROM items WHERE id=?",
                [item],
                |row| Ok((row.get::<_, String>(0)?, row.get::<_, i64>(1)?)),
            )
            .optional()
            .map_err(|_| "STORAGE_FAILED")?;
        if ["session.prompt", "session.enqueue", "session.steer"].contains(&op) {
            if let Some((old, _)) = old.filter(|_| !released) {
                if old != s
                    || matches!(
                        inbox_control_type(&self.adapter.db.lock().unwrap(), item)?.as_deref(),
                        Some("move" | "compaction")
                    )
                {
                    return Err("CONFLICT");
                }
                if admission {
                    return stored_admission(&self.adapter.db.lock().unwrap(), s, item, true)
                        .map(Some);
                }
                return Ok(Some(json!({"sessionID":s,"itemID":item})));
            }
            let text = r["text"]
                .as_str()
                .filter(|v| !v.is_empty())
                .ok_or("INVALID_REQUEST")?;
            if r.get("resume")
                .is_some_and(|v| op != "session.prompt" || !v.is_boolean())
            {
                return Err("INVALID_REQUEST");
            }
            if text.len() > 65536 {
                return Err("LIMIT_EXCEEDED");
            }
            let delivery = if admission {
                if op != "session.enqueue"
                    || r.get("delivery")
                        .is_some_and(|v| v != "steer" && v != "queue")
                {
                    return Err("INVALID_REQUEST");
                }
                let active = self.coordinator.active().await;
                if active.len() >= self.adapter.c.max_active_sessions && !active.contains(s) {
                    return Err("BUSY");
                }
                r["delivery"].as_str().unwrap_or("steer")
            } else if op == "session.enqueue" {
                "queue"
            } else {
                "steer"
            };
            let pending = h["inbox"].as_array().ok_or("STORAGE_FAILED")?;
            if pending.len() >= 32
                || pending
                    .iter()
                    .map(|v| v["text"].as_str().unwrap().len())
                    .sum::<usize>()
                    + text.len()
                    > 262144
            {
                return Err("LIMIT_EXCEEDED");
            }
            if op != "session.enqueue" && !self.coordinator.is_active(s).await {
                let mut items = inbox(&self.adapter.db.lock().unwrap(), s)?;
                items.push(json!({"itemID":item,"text":text,"delivery":"steer"}));
                preflight_batch(&self.adapter.db.lock().unwrap(), s, &initial_batch(&items))?;
            }
            if admission && r.get("metadata").is_some_and(|value| !value.is_object()) {
                return Err("INVALID_REQUEST");
            }
            let (event, reverted) = {
                let mut db = self.adapter.db.lock().unwrap();
                let transaction = db.transaction().map_err(|_| "STORAGE_FAILED")?;
                let reverted = if admission && c.tui_compat && op == "session.enqueue" {
                    session_transitions::commit_admission(&transaction, s)?
                } else {
                    None
                };
                if released {
                    session_storage::retire_cancelled(&transaction, item)?;
                }
                transaction
                    .execute(
                        "INSERT INTO items VALUES (?,?,?,?)",
                        params![item, s, text, if delivery == "queue" { 1 } else { 2 }],
                    )
                    .map_err(|_| "STORAGE_FAILED")?;
                let seq = projection::sequence(
                    &transaction,
                    s,
                    if admission {
                        r["admissionSeq"].as_u64().unwrap_or(0)
                    } else {
                        0
                    },
                )?;
                let event_id: String = transaction
                    .query_row("SELECT 'evt_' || lower(hex(randomblob(16)))", [], |row| {
                        row.get(0)
                    })
                    .map_err(|_| "STORAGE_FAILED")?;
                let created = std::time::SystemTime::now()
                    .duration_since(std::time::UNIX_EPOCH)
                    .unwrap_or_default()
                    .as_millis() as u64;
                let mut payload = json!({"text":text});
                if admission {
                    if let Some(metadata) = r.get("metadata") {
                        payload["metadata"] = metadata.clone();
                    }
                }
                let event = json!({"id":event_id,"created":created,"type":"session.inbox.enqueued",
                    "data":{"sessionID":s,"inboxID":item,"item":{"type":"user","payload":payload,"delivery":delivery}},
                    "location":{"directory":c.directory},
                    "durable":{"aggregateID":s,"seq":seq,"version":1}});
                transaction
                    .execute(
                        "INSERT INTO admission_events VALUES (?,?,?,?)",
                        params![item, s, seq, event.to_string()],
                    )
                    .map_err(|_| "STORAGE_FAILED")?;
                projection::admitted(
                    &transaction,
                    s,
                    item,
                    event["id"].as_str().ok_or("STORAGE_FAILED")?,
                )?;
                transaction.commit().map_err(|_| "STORAGE_FAILED")?;
                (event, reverted)
            };
            if c.tui_compat {
                session_transitions::publish_admission(reverted);
            }
            if op == "session.steer" || op == "session.prompt" && r["resume"] != false {
                if let Err(code) = self
                    .wake(
                        s,
                        if op == "session.prompt" {
                            Scope::Input
                        } else {
                            Scope::Steer
                        },
                    )
                    .await
                {
                    eprintln!("warning: committed prompt advisory wake failed: {code}");
                }
            }
            if admission {
                return Ok(Some(event));
            }
            return Ok(Some(json!({"sessionID":s,"itemID":item})));
        }
        if op == "session.inbox.cancel" && old.is_none() {
            return Ok(Some(Value::Null));
        }
        let old = old.ok_or(if adapter { "CONFLICT" } else { "NOT_FOUND" })?;
        if old.0 != s {
            return Err("CONFLICT");
        }
        if op == "session.inbox.cancel" && old.1 == -1 {
            return Ok(Some(Value::Null));
        }
        if old.1 <= 0 {
            return Err("CONFLICT");
        }
        let control = matches!(
            inbox_control_type(&self.adapter.db.lock().unwrap(), item)?.as_deref(),
            Some("move" | "compaction")
        );
        if op == "session.inbox.cancel" && (adapter || control) {
            let event = {
                let mut db = self.adapter.db.lock().unwrap();
                let transaction = db.transaction().map_err(|_| "STORAGE_FAILED")?;
                // Retain a legacy item's recoverable payload before its ID can be
                // reused, even when this profile predates admission_events.
                stored_admission(&transaction, s, item, true)?;
                let seq =
                    projection::sequence(&transaction, s, r["cancelSeq"].as_u64().unwrap_or(0))?;
                let event_id: String = transaction
                    .query_row("SELECT 'evt_' || lower(hex(randomblob(16)))", [], |row| {
                        row.get(0)
                    })
                    .map_err(|_| "STORAGE_FAILED")?;
                let created = std::time::SystemTime::now()
                    .duration_since(std::time::UNIX_EPOCH)
                    .unwrap_or_default()
                    .as_millis() as u64;
                let event = json!({"id":event_id,"created":created,"type":"session.inbox.cancelled",
                "data":{"sessionID":s,"inboxID":item},"location":{"directory":c.directory},
                "durable":{"aggregateID":s,"seq":seq,"version":1}});
                transaction
                    .execute("UPDATE items SET pending=-1 WHERE id=?", [item])
                    .map_err(|_| "STORAGE_FAILED")?;
                transaction
                    .execute(
                        "INSERT INTO inbox_events VALUES (?,?,?,?,?)",
                        params![item, s, seq, "session.inbox.cancelled", event.to_string()],
                    )
                    .map_err(|_| "STORAGE_FAILED")?;
                projection::terminal(&transaction, s, item, &event)?;
                transaction.commit().map_err(|_| "STORAGE_FAILED")?;
                event
            };
            if matches!(
                inbox_control_type(&self.adapter.db.lock().unwrap(), item)?.as_deref(),
                Some("move" | "compaction")
            ) {
                self.wake(s, Scope::Input).await?;
            }
            return Ok(Some(if adapter { event } else { Value::Null }));
        }
        let mode = if op == "session.inbox.cancel" {
            -1
        } else {
            match r["delivery"].as_str() {
                Some("steer") => 2,
                Some("queue") => 1,
                _ => return Err("INVALID_REQUEST"),
            }
        };
        if (adapter || control) && op == "session.inbox.update" {
            if old.1 == mode {
                return Err("CONFLICT");
            }
            let event = {
                let mut db = self.adapter.db.lock().unwrap();
                let transaction = db.transaction().map_err(|_| "STORAGE_FAILED")?;
                stored_admission(&transaction, s, item, true)?;
                let seq = projection::sequence(&transaction, s, 0)?;
                let event_id: String = transaction
                    .query_row("SELECT 'evt_' || lower(hex(randomblob(16)))", [], |row| {
                        row.get(0)
                    })
                    .map_err(|_| "STORAGE_FAILED")?;
                let created = std::time::SystemTime::now()
                    .duration_since(std::time::UNIX_EPOCH)
                    .map_err(|_| "STORAGE_FAILED")?
                    .as_millis() as u64;
                let event = json!({"id":event_id,"created":created,"type":"session.inbox.delivery.changed",
                    "data":{"sessionID":s,"inboxID":item,"delivery":r["delivery"]},
                    "location":{"directory":c.directory},
                    "durable":{"aggregateID":s,"seq":seq,"version":1}});
                transaction
                    .execute("UPDATE items SET pending=? WHERE id=?", params![mode, item])
                    .map_err(|_| "STORAGE_FAILED")?;
                transaction
                    .execute(
                        "INSERT INTO inbox_events VALUES (?,?,?,?,?)",
                        params![
                            item,
                            s,
                            seq,
                            "session.inbox.delivery.changed",
                            event.to_string()
                        ],
                    )
                    .map_err(|_| "STORAGE_FAILED")?;
                projection::delivery_changed(&transaction, s, item, &event)?;
                transaction.commit().map_err(|_| "STORAGE_FAILED")?;
                event
            };
            let control = matches!(
                inbox_control_type(&self.adapter.db.lock().unwrap(), item)?.as_deref(),
                Some("move" | "compaction")
            );
            if mode == 2 || control {
                if let Err(code) = self
                    .wake(s, if control { Scope::Input } else { Scope::Steer })
                    .await
                {
                    eprintln!("warning: committed inbox advisory wake failed: {code}");
                }
            }
            return Ok(Some(if adapter { event } else { Value::Null }));
        }
        if mode == 2 && !self.coordinator.is_active(s).await {
            let items = inbox(&self.adapter.db.lock().unwrap(), s)?
                .into_iter()
                .map(|mut pending| {
                    if pending["itemID"] == item {
                        pending["delivery"] = json!("steer");
                    }
                    pending
                })
                .collect::<Vec<_>>();
            preflight_batch(&self.adapter.db.lock().unwrap(), s, &initial_batch(&items))?;
        }
        {
            let mut db = self.adapter.db.lock().unwrap();
            let transaction = db.transaction().map_err(|_| "STORAGE_FAILED")?;
            projection::baseline(&transaction, s, item)?;
            transaction
                .execute("UPDATE items SET pending=? WHERE id=?", params![mode, item])
                .map_err(|_| "STORAGE_FAILED")?;
            transaction.commit().map_err(|_| "STORAGE_FAILED")?;
        }
        if mode == 2 {
            self.wake(s, Scope::Steer).await?;
        }
        Ok(Some(Value::Null))
    }
    async fn shutdown(&mut self) -> Result<()> {
        let deadline = tokio::time::Instant::now() + Duration::from_secs(10);
        self.shells.close();
        for wait in self.waits.values() {
            if let Some(cancel) = &wait.cancel {
                cancel.send_replace(true);
            }
        }
        for profile in self.adapter.c.locations.values() {
            profile.forms.close();
            if let Some(permission) = &profile.permission {
                permission.close();
            }
        }
        self.adapter.c.forms.close();
        if let Some(profile) = &self.adapter.c.permission {
            profile.close();
        }
        // A run refused by a stopping owner has not yet registered a new period.
        // Relinquish those waiters before shutdown so they cannot start fresh work.
        for wait in self
            .waits
            .values()
            .filter(|wait| wait.resume && !wait.task.is_finished())
        {
            reply(wait.id.clone(), Err("INTERRUPTED"));
            wait.detach.send_replace(true);
        }
        {
            let mut p = self.adapter.placement.lock().unwrap();
            p.stopping = true;
            for e in p.entries.values_mut() {
                e.checkpoint_wake = None;
                if !e.selected {
                    e.gate.send_replace(Some(false));
                }
            }
        }
        for s in self.coordinator.active().await {
            if self
                .coordinator
                .interrupt(
                    &s,
                    Reason::Shutdown,
                    InterruptOptions {
                        await_settlement: false,
                    },
                )
                .await
            {
                if let Some(e) = self.adapter.placement.lock().unwrap().entries.get_mut(&s) {
                    e.stop_reason = Some("shutdown");
                }
                self.adapter.persist(&s)?;
            }
        }
        self.adapter.c.mcp_auth.shutdown().await;
        for profile in self.adapter.c.locations.values() {
            profile.mcp_auth.shutdown().await;
        }
        self.adapter.c.model_host.close().await;
        let coordinator = self.coordinator.clone();
        // Stdio cleanup can need two separate 2s process-exit waits after its
        // cancellation notification. Allow escalation to finish before idle.
        tokio::time::timeout_at(
            deadline.min(tokio::time::Instant::now() + Duration::from_secs(5)),
            async {
                for s in coordinator.active().await {
                    coordinator.await_idle(&s).await;
                }
            },
        )
        .await
        .map_err(|_| "STORAGE_FAILED")?;
        for (_, wait) in std::mem::take(&mut self.waits) {
            wait.task.await.map_err(|_| "STORAGE_FAILED")?;
        }
        // A graceful host close can issue reverse calls while releasing plugin
        // instances. Service those calls before acknowledging agent shutdown.
        // Share the original 10s close budget across process settlement and
        // bridge cleanup instead of allowing their individual bounds to add up.
        tokio::time::timeout_at(deadline, async {
            let mut bridge =
                tokio::time::timeout(Duration::from_secs(3), self.adapter.bridge.lock())
                    .await
                    .map_err(|_| "BRIDGE_FAILED")?;
            bridge.shutdown().await
        })
        .await
        .map_err(|_| "BRIDGE_FAILED")??;
        Ok(())
    }
}

pub(super) async fn run_ready(
    c: Arc<Config>,
    db: Arc<Mutex<Connection>>,
    bridge: Bridge,
    mut input: mpsc::UnboundedReceiver<Option<Vec<u8>>>,
    early: Vec<Vec<u8>>,
    transport: bool,
) -> ExitCode {
    let client = match Client::builder()
        .no_proxy()
        .redirect(reqwest::redirect::Policy::none())
        .retry(reqwest::retry::never())
        .build()
    {
        Ok(v) => v,
        Err(_) => return ExitCode::FAILURE,
    };
    emit(json!({"event":"ready","protocol":"m2a/2"}));
    if transport {
        let deadline = Instant::now() + Duration::from_secs(67);
        loop {
            tokio::select! {
                frame=input.recv()=>match frame{Some(Some(frame))if serde_json::from_slice::<Value>(&frame).is_ok_and(|v|v==json!({"transport":"ready"}))=>break,_=>return ExitCode::FAILURE},
                _=tokio::time::sleep(Duration::from_millis(20))=>if super::super::interrupted()||Instant::now()>=deadline{return ExitCode::FAILURE;}
            }
        }
    }
    let mut engine = Engine::new(c, db, bridge, client);
    // Discovery can finish after the connect RPC returns. Service its storage
    // callbacks even when no HTTP request or Session is using the bridge.
    let idle_received = engine.adapter.bridge.lock().await.idle_received.clone();
    if let Some(received) = idle_received {
        let idle_bridge = Arc::downgrade(&engine.adapter.bridge);
        tokio::spawn(async move {
            loop {
                received.notified().await;
                let Some(bridge) = idle_bridge.upgrade() else {
                    return;
                };
                let mut bridge = bridge.lock().await;
                loop {
                    match bridge.receive.try_recv() {
                        Ok(frame) => {
                            if bridge.dispatch_pending(&frame) {
                                continue;
                            }
                            if frame["bridge"] == "m1c" && frame["kind"] == "call" {
                                let reply = bridge.reverse(&frame);
                                if bridge.send(&reply).is_err() {
                                    return;
                                }
                            }
                        }
                        Err(mpsc::error::TryRecvError::Empty) => break,
                        Err(mpsc::error::TryRecvError::Disconnected) => return,
                    }
                }
            }
        });
    }
    engine.adapter.c.mcp_auth.start(engine.adapter.db.clone());
    for profile in engine.adapter.c.locations.values() {
        profile.mcp_auth.start(engine.adapter.db.clone());
    }
    if engine.adapter.c.tui_compat {
        let adapter = engine.adapter.clone();
        tokio::spawn(async move {
            let profile = &adapter.c;
            let selection = if profile.plugins.is_null() {
                json!({"mode":"effect","paths":[]})
            } else {
                profile.plugins.clone()
            };
            let opened = adapter
                .bridge
                .lock()
                .await
                .instance(profile, &selection)
                .await;
            adapter
                .integration_state
                .store(if opened.is_ok() { 1 } else { 2 }, Ordering::SeqCst);
        });
    }

    let saved = match claims(&engine.adapter.db.lock().unwrap()) {
        Ok(v) => v,
        Err(_) => return ExitCode::FAILURE,
    };
    for (session, state) in saved {
        let scope = if state["m3c"] == true {
            match state["scope"].as_str() {
                Some("input") => Some(Scope::Input),
                Some("steer") => Some(Scope::Steer),
                _ => None,
            }
        } else {
            None
        };
        let mut e = entry(state["force"] == true, scope);
        e.checkpoint_wake = match state["pendingScope"].as_str() {
            Some("input") => Some(Scope::Input),
            Some("steer") => Some(Scope::Steer),
            _ => None,
        };
        if !state["drain"].is_null() {
            e.observer = Some(Observer {
                id: state["drain"]["id"].clone(),
                max: state["drain"]["max"].as_u64().unwrap_or(32),
                delivered: state["drain"]["delivered"].as_u64().unwrap_or(0),
            });
        }
        e.recovery = Some(state);
        {
            let mut p = engine.adapter.placement.lock().unwrap();
            p.entries.insert(session.clone(), e);
            p.queue.push_back(session.clone());
        }
        engine
            .coordinator
            .wake(&session, scope.unwrap_or(Scope::Input))
            .await;
    }
    let mut early = VecDeque::from(early);
    loop {
        if engine.tick().await.is_err() {
            let _ = engine.shutdown().await;
            return ExitCode::FAILURE;
        }
        let frame = if let Some(frame) = early.pop_front() {
            Some(Some(frame))
        } else {
            tokio::select! {frame=input.recv()=>frame,_=tokio::time::sleep(Duration::from_millis(5))=>{if super::super::interrupted(){None}else{continue;}}}
        };
        let Some(Some(frame)) = frame else {
            let failed = engine.shutdown().await.is_err();
            return if failed || super::super::interrupted() {
                ExitCode::FAILURE
            } else {
                ExitCode::SUCCESS
            };
        };
        if frame.is_empty() {
            reply(Value::Null, Err("LIMIT_EXCEEDED"));
            continue;
        }
        if engine.tick().await.is_err() {
            let _ = engine.shutdown().await;
            return ExitCode::FAILURE;
        }
        if let Ok(envelope) = instruction_json::parse(&frame) {
            let request = if transport {
                envelope.get("request").unwrap_or(&Json::Null)
            } else {
                &envelope
            };
            let public_id = request.get("id").cloned().unwrap_or(Json::Null);
            let correlation = envelope.get("correlationID").cloned().unwrap_or(Json::Null);
            let ni_command = request.get("op").and_then(Json::text).filter(|op| {
                [
                    "session.instructions.entry.list",
                    "session.instructions.entry.put",
                    "session.instructions.entry.remove",
                    "session.history",
                ]
                .contains(&op.as_str())
            });
            if ni_command.is_some()
                && (!public_id.identifier() || transport && correlation.integer().is_none())
            {
                reply_json(
                    if transport { correlation } else { public_id },
                    Err("INVALID_REQUEST"),
                );
                continue;
            }
            if let Some(op) = ni_command {
                let result = engine.instruction_command(
                    request,
                    &op,
                    transport && envelope.get("_tui") == Some(&Json::Bool(true)),
                );
                let id = if transport { correlation } else { public_id };
                let failed = result == Err("STORAGE_FAILED");
                reply_json(id, result);
                if failed {
                    let _ = engine.shutdown().await;
                    return ExitCode::FAILURE;
                }
                continue;
            }
        }
        let envelope = serde_json::from_slice::<Value>(&frame).unwrap_or(Value::Null);
        if transport && engine.adapter.c.tui_compat && envelope["transport"] == "mcp.result" {
            engine.adapter.c.client_mcp.receive(&envelope);
            continue;
        }
        if transport && engine.adapter.c.tui_compat && envelope["transport"] == "mcp.catalog" {
            if let (Some(directory), Some(tools)) =
                (envelope["directory"].as_str(), envelope["tools"].as_array())
            {
                let profile = &engine.adapter.c;
                if profile.owns_directory(directory) || profile.location(directory).is_some() {
                    profile
                        .attached_mcp
                        .lock()
                        .unwrap()
                        .insert(directory.to_owned(), tools.clone());
                }
            }
            continue;
        }
        if transport && envelope["transport"] == "detach" {
            engine.detach(&envelope["correlationID"]);
            continue;
        }
        let r = if transport {
            &envelope["request"]
        } else {
            &envelope
        };
        let public_id = r["id"].clone();
        let id = if transport {
            envelope["correlationID"].clone()
        } else {
            public_id.clone()
        };
        if !(public_id.as_str().is_some_and(|v| !v.is_empty())
            || super::super::safe_integer(&public_id, false))
            || transport && !super::super::safe_integer(&id, false)
        {
            reply(id, Err("INVALID_REQUEST"));
            continue;
        }
        if r["op"] == "close" {
            let result = engine.shutdown().await;
            reply(id, result.map(|()| Value::Null));
            return if result.is_ok() {
                ExitCode::SUCCESS
            } else {
                ExitCode::FAILURE
            };
        }
        match engine
            .command(
                r,
                id.clone(),
                public_id,
                transport && envelope["_tui"] == true,
            )
            .await
        {
            Ok(Some(value)) => reply(id, Ok(value)),
            Ok(None) => {}
            Err(code) => {
                reply(id, Err(code));
                if code == "STORAGE_FAILED" {
                    let _ = engine.shutdown().await;
                    return ExitCode::FAILURE;
                }
            }
        }
    }
}

fn inbox_control_type(db: &Connection, item: &str) -> Result<Option<String>> {
    db.query_row(
        "SELECT json_extract(event,'$.data.item.type') FROM admission_events WHERE item=?",
        [item],
        |row| row.get(0),
    )
    .optional()
    .map_err(|_| "STORAGE_FAILED")
}
