use super::*;

pub(super) async fn route(
    state: &Arc<State>,
    api: &Api,
    method: &str,
    path: &str,
    body: &Value,
) -> Option<Response<Body>> {
    if let Some(id) = path
        .strip_prefix("/api/credential/")
        .filter(|id| !id.is_empty() && !id.contains('/'))
    {
        if method != "DELETE" {
            return Some(failure(404, "Credential route not found"));
        }
        if let Err(status) = rpc(
            state,
            json!({"op":"integration.call","input":{"operation":"remove","credentialID":id}}),
        )
        .await
        {
            return Some(failure(status, "Credential removal unavailable"));
        }
        return Some(
            Response::builder()
                .status(204)
                .body(Full::new(Bytes::new()).boxed_unsync())
                .unwrap(),
        );
    }
    if let Some((name, action)) = path
        .strip_prefix("/api/experimental/mcp/")
        .and_then(|path| path.split_once('/'))
        .filter(|(name, action)| !name.is_empty() && matches!(*action, "connect" | "disconnect"))
    {
        if method != "POST" {
            return Some(failure(404, "MCP route not found"));
        }
        if action == "connect" {
            let servers = match rpc(state, json!({"op":"mcp.list"})).await {
                Ok(servers) => servers,
                Err(status) => return Some(failure(status, "MCP state unavailable")),
            };
            let id = servers
                .as_array()
                .and_then(|servers| servers.iter().find(|server| server["name"] == name))
                .and_then(|server| server["integrationID"].as_str());
            let Some(id) = id else {
                return Some(failure(404, "MCP server not found"));
            };
            if !connectable(api, id) {
                return Some(reply(
                    400,
                    json!({"kind":"integration_policy","message":format!("Blocked by configuration policy: connecting {id} is not allowed")}),
                ));
            }
        }
        if let Err(status) = rpc(
            state,
            json!({"op":"mcp.control","name":name,"action":action}),
        )
        .await
        {
            return Some(failure(status, "MCP operation unavailable"));
        }
        return Some(
            Response::builder()
                .status(204)
                .body(Full::new(Bytes::new()).boxed_unsync())
                .unwrap(),
        );
    }
    if path == "/api/integration/claude-agent"
        || path == "/api/integration/claude-agent/connect/external"
    {
        let input = match (method, path.ends_with("/external")) {
            ("GET", false) => json!({"operation":"get"}),
            ("POST", true)
                if body["methodID"] == "claude-login"
                    && body.get("label").is_none_or(Value::is_string) =>
            {
                if !connectable(api, "claude-agent") {
                    return Some(reply(
                        400,
                        json!({"kind":"integration_policy","message":"Blocked by configuration policy: connecting claude-agent is not allowed"}),
                    ));
                }
                let mut input = json!({"operation":"connect","methodID":"claude-login"});
                if let Some(label) = body.get("label") {
                    input["label"] = label.clone();
                }
                for provider in &api.config.providers {
                    if provider["id"] == "claude-agent" {
                        for key in ["settings", "headers", "body"] {
                            if let Some(value) = provider.get(key) {
                                input[key] = value.clone();
                            }
                        }
                    }
                }
                input
            }
            _ => return Some(failure(400, "Invalid Claude Agent connection")),
        };
        let value = match rpc(state, json!({"op":"claude.call","input":input})).await {
            Ok(value) => value,
            Err(status) => return Some(failure(status, "Claude Agent unavailable")),
        };
        if method == "POST" {
            return Some(
                Response::builder()
                    .status(204)
                    .body(Full::new(Bytes::new()).boxed_unsync())
                    .unwrap(),
            );
        }
        return Some(reply(
            200,
            json!({"location":{"directory":api.directory},"data":value}),
        ));
    }
    let suffix = path.strip_prefix("/api/integration")?;
    if !suffix.is_empty() && !suffix.starts_with('/') {
        return None;
    }
    let parts: Vec<_> = suffix
        .trim_start_matches('/')
        .split('/')
        .filter(|part| !part.is_empty())
        .collect();
    let mut input = match (method, parts.as_slice()) {
        ("GET", []) => json!({"operation":"list"}),
        ("GET", [id]) => json!({"operation":"get","integrationID":id}),
        ("POST", [id, "connect", "oauth"]) => {
            let Some(method_id) = body["methodID"].as_str().filter(|id| !id.is_empty()) else {
                return Some(failure(400, "Invalid OAuth method"));
            };
            if body.get("label").is_some_and(|label| !label.is_string()) {
                return Some(failure(400, "Invalid account label"));
            }
            json!({"operation":"connect","integrationID":id,"methodID":method_id})
        }
        ("GET", [id, "connect", "oauth", attempt]) => {
            json!({"operation":"status","integrationID":id,"attemptID":attempt})
        }
        ("POST", [id, "connect", "oauth", attempt, "complete"]) => {
            let Some(code) = body["code"].as_str() else {
                return Some(failure(400, "OAuth code required"));
            };
            json!({"operation":"complete","integrationID":id,"attemptID":attempt,"code":code})
        }
        _ => return Some(failure(404, "Integration route not found")),
    };
    let operation = input["operation"].as_str().unwrap().to_owned();
    if operation == "connect" {
        let id = input["integrationID"].as_str().unwrap();
        if !connectable(api, id) {
            return Some(reply(
                400,
                json!({"kind":"integration_policy","message":format!("Blocked by configuration policy: connecting {id} is not allowed")}),
            ));
        }
        if let Some(label) = body.get("label") {
            input["label"] = label.clone();
        }
    }
    let integration_id = input["integrationID"].as_str().unwrap_or("").to_owned();
    let mut value = match rpc(state, json!({"op":"integration.call","input":input})).await {
        Ok(value) => value,
        Err(404) if operation == "get" => {
            return Some(reply(
                404,
                json!({"_tag":"IntegrationNotFoundError","integrationID":integration_id,"message":format!("Integration not found: {integration_id}")}),
            ))
        }
        Err(status) => return Some(failure(status, "Integration operation unavailable")),
    };
    if operation == "list" && connectable(api, "claude-agent") {
        if let Ok(claude) = rpc(
            state,
            json!({"op":"claude.call","input":{"operation":"get"}}),
        )
        .await
        {
            if let Some(integrations) = value.as_array_mut() {
                integrations.push(claude);
            }
        }
    }
    if operation == "get" && value["_tag"] == "IntegrationNotFoundError" {
        return Some(reply(404, value));
    }
    if operation == "complete" {
        return Some(
            Response::builder()
                .status(204)
                .body(Full::new(Bytes::new()).boxed_unsync())
                .unwrap(),
        );
    }
    let value = if operation == "list" {
        json!(value
            .as_array()
            .into_iter()
            .flatten()
            .filter(|integration| {
                integration["metadata"]["source"] == "mcp"
                    || integration["id"]
                        .as_str()
                        .is_some_and(|id| connectable(api, id))
            })
            .cloned()
            .collect::<Vec<_>>())
    } else {
        value
    };
    Some(reply(
        200,
        json!({"location":{"directory":api.directory},"data":value}),
    ))
}

fn connectable(api: &Api, id: &str) -> bool {
    // ManagedPolicy.statements reverses documents, then match selects the last
    // rule: earlier documents win, and later rules within that document win.
    let effect = api.config.entries.iter().find_map(|entry| {
        entry["info"]["policies"].as_array().and_then(|policies| {
            policies
                .iter()
                .rev()
                .find(|policy| {
                    if policy["action"] != "integration.connect" {
                        return false;
                    }
                    let Some(pattern) = policy["resource"].as_str() else {
                        return false;
                    };
                    let pattern: String = pattern
                        .chars()
                        .map(|character| match character {
                            '*' => ".*".to_owned(),
                            '?' => ".".to_owned(),
                            _ => regex::escape(&character.to_string()),
                        })
                        .collect();
                    regex::Regex::new(&format!("(?s)^{pattern}$"))
                        .is_ok_and(|pattern| pattern.is_match(id))
                })
                .and_then(|policy| policy["effect"].as_str())
        })
    });
    effect != Some("deny")
}
