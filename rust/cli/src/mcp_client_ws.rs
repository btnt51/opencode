//! Location-scoped MCP catalogs supplied by authenticated WebSocket clients.
use super::{Body, State};
use futures_util::{SinkExt, StreamExt};
use http::{Request, Response};
use http_body_util::{BodyExt, Full};
use hyper::body::{Bytes, Incoming};
use hyper::upgrade::Upgraded;
use hyper_util::rt::TokioIo;
use serde_json::{json, Value};
use std::collections::HashMap;
use std::sync::{atomic::Ordering, Arc};
use tokio::sync::{mpsc, oneshot};
use tokio_tungstenite::tungstenite::{
    handshake::server::create_response,
    protocol::{frame::coding::CloseCode, CloseFrame, Role},
    Message,
};
use tokio_tungstenite::WebSocketStream;

type Socket = WebSocketStream<TokioIo<Upgraded>>;

pub(super) async fn upgrade(state: Arc<State>, request: Request<Incoming>) -> Response<Body> {
    if request.method() != http::Method::GET {
        return super::tui_api::failure(405, "Method not allowed");
    }
    let query = reqwest::Url::parse(&format!(
        "http://localhost/?{}",
        request.uri().query().unwrap_or("")
    ))
    .unwrap();
    let name = query
        .query_pairs()
        .find(|(key, _)| key == "name")
        .map(|(_, value)| value.into_owned());
    let directory = query
        .query_pairs()
        .find(|(key, _)| key == "location[directory]")
        .map(|(_, value)| value.into_owned())
        .unwrap_or_else(|| state.directory.clone());
    if name.as_deref().is_none_or(|name| !valid_name(name))
        || query
            .query_pairs()
            .any(|(key, _)| key != "name" && key != "location[directory]")
        || std::fs::canonicalize(&directory)
            .ok()
            .zip(std::fs::canonicalize(&state.directory).ok())
            .is_none_or(|(requested, own)| requested != own)
    {
        return super::tui_api::failure(400, "Unsupported client or location");
    }
    let mut request = request.map(|_| ());
    let Ok(response) = create_response(&request) else {
        return super::tui_api::failure(400, "Invalid WebSocket upgrade");
    };
    let upgraded = hyper::upgrade::on(&mut request);
    tokio::spawn(async move {
        let Ok(upgraded) = upgraded.await else { return };
        let mut socket =
            WebSocketStream::from_raw_socket(TokioIo::new(upgraded), Role::Server, None).await;
        let id = state.sequence.fetch_add(1, Ordering::SeqCst);
        let registration = Registration {
            state: state.clone(),
            id,
        };
        let catalog = async {
            let init = rpc(&mut socket, 1, "initialize", json!({"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"opencode-rust","version":"0.1.0"}})).await?;
            if init["protocolVersion"] != "2025-11-25" { return None }
            send(&mut socket, json!({"jsonrpc":"2.0","method":"notifications/initialized"})).await?;
            let list = rpc(&mut socket, 2, "tools/list", json!({})).await?;
            let name = name.as_deref()?;
            list["tools"].as_array()?.iter().map(|tool| {
                let tool_name = tool["name"].as_str().filter(|name| valid_name(name))?;
                if !tool["inputSchema"].is_object() { return None }
                Some(json!({"type":"function","function":{"name":format!("{name}_{tool_name}"),"description":tool["description"].as_str().unwrap_or(""),"parameters":tool["inputSchema"],"strict":false},"_client":{"connectionID":id,"client":name,"tool":tool_name}}))
            }).collect::<Option<Vec<_>>>()
        }.await;
        let (calls, mut receive) = mpsc::channel::<Command>(16);
        if let Some(catalog) = catalog {
            state.mcp_calls.lock().unwrap().insert(id, calls);
            let mut attached = state.attached_mcp.lock().unwrap();
            attached.insert(id, catalog);
            publish(&state, &attached);
        } else {
            let _ = socket
                .close(Some(CloseFrame {
                    code: CloseCode::Error,
                    reason: "attach failed".into(),
                }))
                .await;
            return;
        }
        let mut next_id = 3u64;
        let mut pending = HashMap::<u64, Call>::new();
        loop {
            tokio::select! {
                call = receive.recv() => {
                    let Some(command) = call else { break };
                    let call = match command {
                        Command::Call(call) => call,
                        Command::Cancel(request_id) => {
                            let id = pending.iter().find(|(_, call)| call.request_id == request_id).map(|(id, _)| *id);
                            if let Some(id) = id {
                                pending.remove(&id);
                                if send(&mut socket, json!({"jsonrpc":"2.0","method":"notifications/cancelled","params":{"requestId":id}})).await.is_none() { break; }
                            }
                            continue;
                        }
                        Command::Shutdown(done) => {
                            let _ = socket.close(Some(CloseFrame { code: CloseCode::Restart, reason: "location shut down".into() })).await;
                            let _ = done.send(());
                            break;
                        }
                    };
                    let id = next_id;
                    next_id += 1;
                    let frame = json!({"jsonrpc":"2.0","id":id,"method":"tools/call","params":{"name":call.tool,"arguments":call.arguments,"_meta":{"ai.opencode/sessionID":call.session,"progressToken":id}}});
                    pending.insert(id, call);
                    if send(&mut socket, frame).await.is_none() { break; }
                }
                frame = socket.next() => {
                    match frame {
                        Some(Ok(Message::Close(_))) => { let _ = socket.flush().await; break; }
                        Some(Ok(Message::Ping(_))) => { if socket.flush().await.is_err() { break; } }
                        Some(Ok(Message::Text(text))) => {
                            let Ok(value) = serde_json::from_str::<Value>(&text) else { break };
                            if value["jsonrpc"] != "2.0" { break; }
                            if let Some(id) = value["id"].as_u64() {
                                if let Some(call) = pending.remove(&id) { let _ = call.reply.send(value); }
                            }
                        }
                        Some(Ok(_)) => {},
                        _ => break,
                    }
                }
            }
        }
        drop(registration);
    });
    response.map(|_| Full::new(Bytes::new()).boxed_unsync())
}

fn valid_name(name: &str) -> bool {
    !name.is_empty()
        && name
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'_' | b'-'))
}

struct Registration {
    state: Arc<State>,
    id: u64,
}
impl Drop for Registration {
    fn drop(&mut self) {
        self.state.mcp_calls.lock().unwrap().remove(&self.id);
        let mut attached = self.state.attached_mcp.lock().unwrap();
        if attached.remove(&self.id).is_some() {
            publish(&self.state, &attached);
        }
    }
}

fn publish(state: &State, attached: &HashMap<u64, Vec<Value>>) {
    let mut entries = attached.iter().collect::<Vec<_>>();
    entries.sort_by_key(|(id, _)| **id);
    let tools = entries
        .into_iter()
        .flat_map(|(_, tools)| tools.iter().cloned())
        .collect::<Vec<_>>();
    let frame = json!({"transport":"mcp.catalog","directory":state.directory,"tools":tools})
        .to_string()
        + "\n";
    // Losing an update must not leave a detached client's catalog available.
    if state.input.try_send(frame.into_bytes()).is_err() {
        state.failed.store(true, Ordering::SeqCst);
        state.stopping.store(true, Ordering::SeqCst);
    }
}

async fn send(socket: &mut Socket, value: Value) -> Option<()> {
    socket
        .send(Message::Text(value.to_string().into()))
        .await
        .ok()
}
async fn rpc(socket: &mut Socket, id: u64, method: &str, params: Value) -> Option<Value> {
    send(
        socket,
        json!({"jsonrpc":"2.0","id":id,"method":method,"params":params}),
    )
    .await?;
    while let Some(frame) = socket.next().await {
        match frame.ok()? {
            Message::Text(text) => {
                let value: Value = serde_json::from_str(&text).ok()?;
                if value["id"] != id {
                    continue;
                }
                if value["jsonrpc"] != "2.0" || value.get("error").is_some() {
                    return None;
                }
                return value.get("result").cloned();
            }
            Message::Ping(_) => socket.flush().await.ok()?,
            Message::Close(_) => {
                socket.flush().await.ok()?;
                return None;
            }
            _ => {}
        }
    }
    None
}

pub(super) enum Command {
    Call(Call),
    Cancel(u64),
    Shutdown(oneshot::Sender<()>),
}

pub(super) struct Call {
    request_id: u64,
    tool: String,
    arguments: Value,
    session: String,
    reply: oneshot::Sender<Value>,
}

pub(super) fn dispatch(state: Arc<State>, frame: Value) {
    let connection = frame["connectionID"].as_u64();
    let sender = connection.and_then(|id| state.mcp_calls.lock().unwrap().get(&id).cloned());
    if frame["transport"] == "mcp.cancel" {
        if frame["directory"] == state.directory {
            if let Some((sender, id)) = sender.zip(frame["requestID"].as_u64()) {
                tokio::spawn(async move {
                    let _ = sender.send(Command::Cancel(id)).await;
                });
            }
        }
        return;
    }
    let (reply, receive) = oneshot::channel();
    let call = match (
        frame["requestID"].as_u64(),
        frame["tool"].as_str(),
        frame["sessionID"].as_str(),
    ) {
        (Some(request_id), Some(tool), Some(session))
            if frame["directory"] == state.directory && frame["arguments"].is_object() =>
        {
            Some(Call {
                request_id,
                tool: tool.to_owned(),
                arguments: frame["arguments"].clone(),
                session: session.to_owned(),
                reply,
            })
        }
        _ => None,
    };
    // Queue before returning to the route loop so a following cancellation
    // cannot overtake the call on this connection.
    let queued = sender
        .zip(call)
        .is_some_and(|(sender, call)| sender.try_send(Command::Call(call)).is_ok());
    tokio::spawn(async move {
        let response = if queued {
            receive
                .await
                .unwrap_or_else(|_| json!({"error":{"message":"Connection closed"}}))
        } else {
            json!({"error":{"message":"Client unavailable"}})
        };
        let reply =
            json!({"transport":"mcp.result","requestID":frame["requestID"],"response":response})
                .to_string()
                + "\n";
        if state.input.try_send(reply.into_bytes()).is_err() {
            state.failed.store(true, Ordering::SeqCst);
            state.stopping.store(true, Ordering::SeqCst);
        }
    });
}

pub(super) async fn shutdown(state: &State) {
    // The native owner is closed already; no catalog update should be written
    // to its terminating stdin when the socket registrations are dropped.
    state.attached_mcp.lock().unwrap().clear();
    let clients = state
        .mcp_calls
        .lock()
        .unwrap()
        .drain()
        .map(|(_, client)| client)
        .collect::<Vec<_>>();
    for client in clients {
        let (done, receive) = oneshot::channel();
        if client.send(Command::Shutdown(done)).await.is_ok() {
            let _ = receive.await;
        }
    }
}
