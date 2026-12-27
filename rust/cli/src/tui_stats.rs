//! Read-only aggregation of published messages and recorded compaction usage.
use super::*;
use opencode_rust::session_usage;
use std::collections::{BTreeMap, HashSet};
use std::process::Stdio;
use tokio::io::AsyncWriteExt;

pub(super) async fn route(state: &Arc<State>, api: &Api, query: &str) -> Response<Body> {
    match get(state, api, query).await {
        Ok(data) => reply(200, json!({"data":data})),
        Err((400, message)) => reply(400, json!({"_tag":"InvalidRequestError","message":message})),
        Err((status, message)) => failure(status, &message),
    }
}

type StatsResult<T> = Result<T, (u16, String)>;

async fn get(state: &Arc<State>, api: &Api, query: &str) -> StatsResult<Value> {
    let requested = now() as f64;
    let url = reqwest::Url::parse(&format!("http://localhost/?{query}")).unwrap();
    let mut params = BTreeMap::new();
    for (key, value) in url.query_pairs() {
        if !matches!(
            key.as_ref(),
            "from" | "to" | "project" | "timezone" | "tools"
        ) || params.insert(key.to_string(), value.to_string()).is_some()
        {
            return Err((400, "Invalid input".into()));
        }
    }
    let parse_time = |key| -> StatsResult<Option<f64>> {
        params
            .get(key)
            .map(|value| {
                value
                    .parse::<f64>()
                    .ok()
                    .filter(|value| value.is_finite() && value.abs() <= 8_640_000_000_000_000.0)
                    .ok_or_else(|| (400, "Invalid time".into()))
            })
            .transpose()
    };
    let to = parse_time("to")?.unwrap_or(requested);
    let supplied_from = parse_time("from")?;
    if supplied_from.is_some_and(|from| from >= to) {
        return Err((400, "Stats range must end after it starts".into()));
    }
    let timezone = params.get("timezone").map(String::as_str).unwrap_or("UTC");
    let mode = params.get("tools").map(String::as_str).unwrap_or("summary");
    if !matches!(mode, "none" | "summary" | "detail") {
        return Err((400, "Invalid tools".into()));
    }
    let active = api.active.lock().unwrap().clone();
    let snapshot = {
        let db = api.db.lock().unwrap();
        let mut statement = db
            .prepare("SELECT id,data FROM tui_sessions ORDER BY rowid")
            .map_err(storage)?;
        let sessions = statement
            .query_map([], |row| {
                Ok((row.get::<_, String>(0)?, row.get::<_, String>(1)?))
            })
            .map_err(storage)?
            .collect::<Result<Vec<_>, _>>()
            .map_err(storage)?;
        let mut statement = db
            .prepare("SELECT data FROM tui_messages WHERE session=? ORDER BY rowid")
            .map_err(storage)?;
        sessions
            .into_iter()
            .map(|(id, raw)| {
                let session = effective_session(serde_json::from_str(&raw).map_err(storage)?);
                let messages = statement
                    .query_map([&id], |row| row.get::<_, String>(0))
                    .map_err(storage)?
                    .map(|row| {
                        serde_json::from_str::<Value>(&row.map_err(storage)?).map_err(storage)
                    })
                    .collect::<StatsResult<Vec<_>>>()?;
                Ok((id, session, messages))
            })
            .collect::<StatsResult<Vec<_>>>()?
    };
    let mut messages = Vec::new();
    let mut compactions = Vec::new();
    for (id, mut session, mut projected) in snapshot {
        if let Some(span) = active.get(&id) {
            let saved = projected
                .iter()
                .position(|message| message["id"] == span["id"]);
            if saved.is_none_or(|index| projected[index].get("finish").is_none()) {
                let mut content = vec![json!({"type":"text","text":span["text"]})];
                content.extend(span["tools"].as_array().cloned().unwrap_or_default());
                let message = json!({"id":span["id"],"type":"assistant","agent":span["agent"],"model":span["model"],"time":{"created":span["started"]},"content":content});
                if let Some(saved) = saved {
                    projected[saved] = message;
                } else {
                    projected.push(message);
                }
            }
        }
        let native = rpc(state, json!({"op":"session.stats.snapshot","sessionID":id}))
            .await
            .map_err(|status| (status, "Stats storage unavailable".into()))?;
        let placement = rpc(state, json!({"op":"session.history","sessionID":id}))
            .await
            .map_err(|status| (status, "Stats storage unavailable".into()))?;
        if let Some(project) = placement.get("projectID") {
            session["projectID"] = project.clone();
        }
        if params
            .get("project")
            .is_some_and(|project| session["projectID"].as_str() != Some(project.as_str()))
        {
            continue;
        }
        let events = native["events"].as_array().ok_or_else(|| storage(()))?;
        let fork = events
            .iter()
            .find(|event| event["type"] == "session.fork")
            .and_then(|event| event["created"].as_f64());
        compactions.extend(
            events
                .iter()
                .filter(|event| {
                    event["type"] == "session.usage.recorded"
                        && event["data"]["source"] == "compaction"
                })
                .cloned(),
        );
        let completed = projected
            .iter()
            .enumerate()
            .filter(|(_, message)| {
                message["type"] == "assistant"
                    && matches!(message["finish"].as_str(), Some("stop" | "error"))
                    && !message["content"]
                        .as_array()
                        .is_some_and(|content| content.iter().any(|block| block["type"] == "tool"))
            })
            .map(|(index, _)| index)
            .collect::<Vec<_>>();
        let live = active.get(&id).and_then(|span| {
            projected.iter().position(|message| {
                message["id"] == span["id"]
                    && message["type"] == "assistant"
                    && message.get("finish").is_none()
            })
        });
        let mut completed = completed.into_iter().chain(live);
        let mut used = HashSet::new();
        let mut merged = projected;
        let native_messages = native["messages"].as_array().ok_or_else(|| storage(()))?;
        for (index, message) in native_messages
            .iter()
            .enumerate()
            .filter(|(_, message)| message["role"] == "assistant")
        {
            let saved = merged
                .iter()
                .position(|saved| saved["id"] == message["id"] && saved["type"] == "assistant")
                .filter(|index| !used.contains(index))
                .or_else(|| {
                    if message["tool_calls"]
                        .as_array()
                        .is_none_or(|calls| calls.is_empty())
                    {
                        return completed.find(|index| !used.contains(index));
                    }
                    None
                });
            if let Some(saved) = saved {
                used.insert(saved);
            }
            let tool = message["tool_calls"]
                .as_array()
                .is_some_and(|calls| !calls.is_empty());
            let mut value = if tool {
                tool_assistant(
                    message,
                    &native_messages[index + 1..],
                    &session,
                    saved.map(|index| &merged[index]),
                )
                .map_err(storage)?
            } else {
                saved.map(|index| merged[index].clone()).unwrap_or_else(|| json!({"id":message["id"],"type":"assistant","time":message["time"],"content":[]}))
            };
            for key in ["model", "agent", "usage", "tokens", "cost"] {
                if matches!(key, "model" | "agent") && !api.catalog.configured() {
                    if let Some(saved) = saved {
                        if let Some(public) = merged[saved].get(key) {
                            value[key] = public.clone();
                            continue;
                        }
                    }
                }
                if let Some(fact) = message.get(key) {
                    value[key] = fact.clone();
                }
            }
            // Plain spans retain authored V2 time. Tool spans use the same
            // legacy/native-time selection as the public history reader.
            if let Some(saved) = saved {
                if !tool {
                    value["time"] = merged[saved]["time"].clone();
                }
                merged[saved] = value;
            } else {
                if !tool {
                    if let Some(time) = message.get("time") {
                        value["time"] = time.clone();
                    }
                }
                merged.push(value);
            }
        }
        for message in merged {
            if !matches!(message["type"].as_str(), Some("user" | "assistant")) {
                continue;
            }
            let Some(created) = message["time"]["created"].as_f64() else {
                return Err(storage(()));
            };
            if fork.is_some_and(|fork| created < fork) {
                continue;
            }
            messages.push((id.clone(), session["parentID"].is_null(), created, message));
        }
    }
    let from = supplied_from.unwrap_or_else(|| {
        messages
            .iter()
            .filter(|(_, _, created, _)| *created < to)
            .map(|(_, _, created, _)| *created)
            .min_by(f64::total_cmp)
            .unwrap_or(to)
    });
    let mut sessions = HashSet::new();
    let mut subagents = HashSet::new();
    let mut prompts = 0;
    let mut steps = 0;
    let mut totals = empty_tokens();
    let mut cost = 0.0;
    let mut models = Vec::<Value>::new();
    let mut tool_totals = tool_counts();
    let mut tools = BTreeMap::<String, (Value, Vec<f64>)>::new();
    let mut times = Vec::new();
    for (id, root, created, message) in messages
        .into_iter()
        .filter(|(_, _, created, _)| *created >= from && *created < to)
    {
        if root {
            sessions.insert(id);
        } else {
            subagents.insert(id);
        }
        if message["type"] == "user" {
            if root {
                prompts += 1;
            }
            continue;
        }
        steps += 1;
        times.push(created);
        let tokens = message
            .get("tokens")
            .cloned()
            .unwrap_or_else(|| session_usage::tokens(&message["usage"]));
        let charged = message
            .get("cost")
            .map(session_usage::number)
            .unwrap_or_else(|| session_usage::reported_cost(&message["usage"]).unwrap_or(0.0));
        add_tokens(&mut totals, &tokens);
        cost += charged;
        if message["model"]["providerID"].is_string() && message["model"]["id"].is_string() {
            let mut model =
                json!({"providerID":message["model"]["providerID"],"id":message["model"]["id"]});
            if let Some(variant) = message["model"].get("variant") {
                model["variant"] = variant.clone();
            }
            let index = models
                .iter()
                .position(|entry| entry["model"] == model)
                .unwrap_or_else(|| {
                    models
                        .push(json!({"model":model,"steps":0,"tokens":empty_tokens(),"cost":0.0}));
                    models.len() - 1
                });
            models[index]["steps"] = json!(models[index]["steps"].as_u64().unwrap_or(0) + 1);
            models[index]["cost"] = json!(session_usage::number(&models[index]["cost"]) + charged);
            add_tokens(&mut models[index]["tokens"], &tokens);
        }
        if mode == "none" {
            continue;
        }
        for tool in message["content"]
            .as_array()
            .into_iter()
            .flatten()
            .filter(|tool| tool["type"] == "tool")
        {
            add_tool(&mut tool_totals, tool["state"]["status"].as_str());
            if mode != "detail" {
                continue;
            }
            let Some(name) = tool["name"].as_str().filter(|name| !name.is_empty()) else {
                continue;
            };
            let (counts, durations) = tools
                .entry(name.into())
                .or_insert_with(|| (tool_counts(), Vec::new()));
            add_tool(counts, tool["state"]["status"].as_str());
            if let (Some(completed), Some(started)) = (
                tool["time"]["completed"].as_f64(),
                tool["time"]["ran"]
                    .as_f64()
                    .or_else(|| tool["time"]["created"].as_f64()),
            ) {
                durations.push(completed - started);
            }
        }
    }
    for event in compactions.iter().filter(|event| {
        event["created"]
            .as_f64()
            .is_some_and(|created| created >= from && created < to)
    }) {
        add_tokens(&mut totals, &event["data"]["tokens"]);
        cost += session_usage::number(&event["data"]["cost"]);
    }
    let mut days = BTreeMap::<String, (u64, i64)>::new();
    for day in calendar(api, timezone, &times).await? {
        let date = day["date"].as_str().ok_or_else(|| storage(()))?;
        let ordinal = day["ordinal"].as_i64().ok_or_else(|| storage(()))?;
        let entry = days.entry(date.into()).or_insert((0, ordinal));
        entry.0 += 1;
    }
    let mut streak = 0;
    let mut current = 0;
    let mut previous = None;
    for (_, ordinal) in days.values() {
        current = if previous == Some(ordinal - 1) {
            current + 1
        } else {
            1
        };
        streak = streak.max(current);
        previous = Some(*ordinal);
    }
    models.sort_by(|a, b| token_total(&b["tokens"]).total_cmp(&token_total(&a["tokens"])));
    let mut tool_info = json!({"mode":mode});
    if mode != "none" {
        tool_info["totals"] = tool_totals;
    }
    if mode == "detail" {
        let mut usage = tools
            .into_iter()
            .map(|(name, (mut counts, mut durations))| {
                counts["name"] = json!(name);
                durations.sort_by(f64::total_cmp);
                if !durations.is_empty() {
                    let middle = durations.len() / 2;
                    counts["durationP50"] = json!(if durations.len() % 2 == 0 {
                        (durations[middle - 1] + durations[middle]) / 2.0
                    } else {
                        durations[middle]
                    });
                }
                counts
            })
            .collect::<Vec<_>>();
        usage.sort_by(|a, b| b["calls"].as_u64().cmp(&a["calls"].as_u64()));
        tool_info["usage"] = json!(usage);
    }
    Ok(
        json!({"range":{"from":millis(from),"to":millis(to)},"sessions":sessions.len(),"subagents":subagents.len(),"prompts":prompts,"steps":steps,"tokens":totals,"cost":cost,"tools":tool_info,"activeDays":days.len(),"streak":streak,"activity":days.into_iter().map(|(date,(steps,_))| json!({"date":date,"steps":steps})).collect::<Vec<_>>(),"models":models}),
    )
}

async fn calendar(api: &Api, timezone: &str, times: &[f64]) -> StatsResult<Vec<Value>> {
    // Calendar conversion must not enter the execution dispatcher or share its
    // plugin bridge: a model request can hold that bridge until its stream ends.
    let mut child = tokio::process::Command::new(&api.bun)
        .args([
            "--no-env-file",
            "--no-install",
            "--eval",
            include_str!("tui_stats_calendar.js"),
        ])
        .current_dir("/")
        .env_clear()
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .kill_on_drop(true)
        .spawn()
        .map_err(|_| (503, "Calendar unavailable".into()))?;
    let input = json!({"timezone":timezone,"times":times}).to_string();
    let result = tokio::time::timeout(Duration::from_secs(5), async move {
        let mut stdin = child.stdin.take().ok_or(())?;
        stdin.write_all(input.as_bytes()).await.map_err(|_| ())?;
        drop(stdin);
        let output = child.wait_with_output().await.map_err(|_| ())?;
        if !output.status.success() {
            return Err(());
        }
        serde_json::from_slice::<Value>(&output.stdout).map_err(|_| ())
    })
    .await
    .map_err(|_| (503, "Calendar unavailable".into()))?
    .map_err(|_| (503, "Calendar unavailable".into()))?;
    if result["invalidTimezone"] == true {
        return Err((400, format!("Invalid time zone: {timezone}")));
    }
    result
        .as_array()
        .cloned()
        .filter(|days| days.len() == times.len())
        .ok_or_else(|| storage(()))
}

fn storage<T>(_: T) -> (u16, String) {
    (503, "Stats storage unavailable".into())
}
fn empty_tokens() -> Value {
    json!({"input":0,"output":0,"reasoning":0,"cache":{"read":0,"write":0}})
}
fn add_tokens(target: &mut Value, source: &Value) {
    for key in ["input", "output", "reasoning"] {
        target[key] = json!(
            (session_usage::number(&target[key]) + session_usage::number(&source[key])) as u64
        );
    }
    for key in ["read", "write"] {
        target["cache"][key] = json!(
            (session_usage::number(&target["cache"][key])
                + session_usage::number(&source["cache"][key])) as u64
        );
    }
}
fn token_total(tokens: &Value) -> f64 {
    session_usage::number(&tokens["input"])
        + session_usage::number(&tokens["output"])
        + session_usage::number(&tokens["reasoning"])
        + session_usage::number(&tokens["cache"]["read"])
        + session_usage::number(&tokens["cache"]["write"])
}
fn tool_counts() -> Value {
    json!({"calls":0,"succeeded":0,"failed":0,"unfinished":0})
}
fn add_tool(counts: &mut Value, status: Option<&str>) {
    for key in [
        "calls",
        match status {
            Some("completed") => "succeeded",
            Some("error") => "failed",
            _ => "unfinished",
        },
    ] {
        counts[key] = json!(counts[key].as_u64().unwrap_or(0) + 1);
    }
}

fn millis(value: f64) -> Value {
    if value.fract() == 0.0 {
        return json!(value as i64);
    }
    json!(value)
}
