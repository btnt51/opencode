//! One-shot generation uses a transient read projection, never Session storage.
use super::{prepared_compaction, Bridge, Config, Json, Result};
use opencode_rust::session_execution::CancelSignal;
use serde_json::{json, Value};
use std::sync::Arc;

pub(super) async fn text(
    c: Arc<Config>,
    bridge: Arc<tokio::sync::Mutex<Bridge>>,
    request: Value,
    identity: String,
    cancel: CancelSignal,
) -> Result<Value> {
    if c.provider_disabled {
        return Err("PROVIDER_DISABLED");
    }
    let model = c
        .base_catalog
        .select(c.base_catalog.default_agent(), Some(&request["model"]))?
        .ok_or("NOT_FOUND")?;
    if model.info.is_null() {
        return Err("NOT_FOUND");
    }
    let prompt = request["prompt"].as_str().ok_or("INVALID_REQUEST")?;
    let mut input = prepared_compaction::input(
        &c,
        &identity,
        vec![Json::from_value(&json!({"role":"user","content":prompt}))],
        &json!([]),
        "primary",
    )?;
    crate::model_selection::prepare_stateless(&model, &mut input)?;
    let messages = match model.info["package"].as_str() {
        Some("@opencode/ai/providers/meta/messages") => Some(("meta", "meta-messages")),
        Some("@opencode/ai/providers/anthropic") => Some(("anthropic", "anthropic-messages")),
        Some("@opencode/ai/providers/alibaba/messages") => Some(("alibaba", "alibaba-messages")),
        Some("@opencode/ai/providers/zai-coding-plan/messages") => {
            Some(("zai-coding-plan", "zai-coding-messages"))
        }
        _ => None,
    };
    let responses = matches!(
        model.info["package"].as_str(),
        Some(
            "@opencode/ai/providers/openai"
                | "@opencode/ai/providers/openai/responses"
                | "@opencode/ai/providers/openai-compatible/responses"
                | "@opencode/ai/providers/openai-compatible-responses"
                | "@opencode/ai/providers/meta"
                | "@opencode/ai/providers/meta/responses"
                | "@opencode/ai/providers/xai"
        )
    );
    if messages.is_some()
        || responses
        || matches!(
            model.info["package"].as_str(),
            Some(
                "@opencode/ai/providers/openai/chat"
                    | "@opencode/ai/providers/alibaba/chat"
                    | "@opencode/ai/providers/groq"
                    | "@opencode/ai/providers/minimax/chat"
                    | "@opencode/ai/providers/moonshot"
                    | "@opencode/ai/providers/moonshot/chat"
                    | "@opencode/ai/providers/zai"
                    | "@opencode/ai/providers/zai/chat"
                    | "@opencode/ai/providers/zai-coding-plan"
                    | "@opencode/ai/providers/zai-coding-plan/chat"
                    | "@opencode/ai/providers/openrouter"
                    | "@opencode/ai/providers/mistral"
            )
        )
    {
        let url = input["baseURL"].as_str().ok_or("PROVIDER_DISABLED")?;
        let key = input["headers"]["authorization"]
            .as_str()
            .and_then(|value| value.strip_prefix("Bearer "));
        let system = input["event"]["system"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(|part| part["text"].as_str())
            .collect::<Vec<_>>()
            .join("\n");
        let mut caller = json!({"model":{"id":input["event"]["model"]["id"],"compatibility":model.info["compatibility"]},"prompt":prompt,"system":system,"generation":input["event"]["options"],"headers":input["headers"]});
        if model.info["package"] == "@opencode/ai/providers/alibaba/chat" {
            caller["model"]["provider"] = json!("alibaba");
            caller["model"]["route"] = json!({"id":"alibaba-chat"});
            caller["providerOptions"] = model.info["settings"].clone();
        }
        if model.info["package"] == "@opencode/ai/providers/groq" {
            caller["model"]["provider"] = json!("groq");
            caller["model"]["route"] = json!({"id":"groq-chat"});
            caller["providerOptions"] = model.info["settings"].clone();
        }
        if model.info["package"] == "@opencode/ai/providers/minimax/chat" {
            caller["model"]["provider"] = json!("minimax");
            caller["model"]["route"] = json!({"id":"minimax-chat"});
            caller["providerOptions"] = model.info["settings"].clone();
        }
        if matches!(
            model.info["package"].as_str(),
            Some("@opencode/ai/providers/moonshot" | "@opencode/ai/providers/moonshot/chat")
        ) {
            caller["model"]["provider"] = json!("moonshotai");
            caller["model"]["route"] = json!({"id":"moonshot-chat"});
            caller["providerOptions"] = model.info["settings"].clone();
        }
        if matches!(
            model.info["package"].as_str(),
            Some(
                "@opencode/ai/providers/zai"
                    | "@opencode/ai/providers/zai/chat"
                    | "@opencode/ai/providers/zai-coding-plan"
                    | "@opencode/ai/providers/zai-coding-plan/chat"
            )
        ) {
            let coding = matches!(
                model.info["package"].as_str(),
                Some(
                    "@opencode/ai/providers/zai-coding-plan"
                        | "@opencode/ai/providers/zai-coding-plan/chat"
                )
            );
            caller["model"]["provider"] = json!(if coding { "zai-coding-plan" } else { "zai" });
            caller["model"]["route"] =
                json!({"id":if coding { "zai-coding-chat" } else { "zai-chat" }});
            caller["providerOptions"] = model.info["settings"].clone();
        }
        if responses {
            let (provider, route) = match model.info["package"].as_str() {
                Some("@opencode/ai/providers/xai") => ("xai", "xai-responses"),
                Some("@opencode/ai/providers/meta" | "@opencode/ai/providers/meta/responses") => {
                    ("meta", "meta-responses")
                }
                Some(
                    "@opencode/ai/providers/openai-compatible/responses"
                    | "@opencode/ai/providers/openai-compatible-responses",
                ) => (
                    model.info["settings"]["provider"]
                        .as_str()
                        .unwrap_or("openai-compatible"),
                    "openai-compatible-responses",
                ),
                _ => ("openai", "openai-responses"),
            };
            caller["model"]["provider"] = json!(provider);
            caller["model"]["route"] = json!({"id":route});
            if route == "openai-compatible-responses" {
                caller["model"]["route"]["providerMetadataKey"] = json!("openresponses");
            }
            let mut options = model.info["settings"].clone();
            if let Some(options) = options.as_object_mut() {
                for key in ["apiKey", "baseURL", "headers", "body"] {
                    options.remove(key);
                }
            }
            caller["providerOptions"] = options;
            if let Some(body) = model.info["settings"].get("body") {
                caller["http"] = json!({"body":body});
            }
        }
        if let Some((provider, route)) = messages {
            caller["model"]["provider"] = json!(provider);
            caller["model"]["route"] = json!({"id":route});
            let mut options = model.info["settings"].clone();
            if let Some(options) = options.as_object_mut() {
                for key in ["apiKey", "baseURL", "headers", "body"] {
                    options.remove(key);
                }
            }
            caller["providerOptions"] = options;
            if let Some(body) = model.info["settings"].get("body") {
                caller["http"] = json!({"body":body});
            }
        }
        if model.info["package"] == "@opencode/ai/providers/openrouter" {
            caller["model"]["provider"] = json!("openrouter");
            caller["model"]["route"] = json!({"id":"openrouter"});
            let mut options = model.info["settings"].clone();
            if let Some(options) = options.as_object_mut() {
                for key in ["apiKey", "baseURL", "headers", "body"] {
                    options.remove(key);
                }
            }
            if let Some(body) = model.info["settings"].get("body") {
                caller["http"] = json!({"body":body});
            }
            caller["providerOptions"] = options;
        }
        if model.info["package"] == "@opencode/ai/providers/mistral" {
            caller["providerOptions"] = model.info["settings"].clone();
        }
        let generate = async {
            if responses {
                opencode_rust::openai_responses::generate(
                    url,
                    key,
                    &caller,
                    std::time::Duration::from_millis(c.timeout),
                )
                .await
            } else if messages.is_some() {
                opencode_rust::anthropic_messages::generate(
                    url,
                    key,
                    &caller,
                    std::time::Duration::from_millis(c.timeout),
                )
                .await
            } else if model.info["package"] == "@opencode/ai/providers/mistral" {
                opencode_rust::mistral_chat::generate(
                    url,
                    key,
                    &caller,
                    std::time::Duration::from_millis(c.timeout),
                )
                .await
            } else {
                opencode_rust::openai_chat::generate(
                    url,
                    key,
                    &caller,
                    std::time::Duration::from_millis(c.timeout),
                )
                .await
            }
        };
        let result = tokio::select! { biased; _ = cancel.cancelled() => return Err("INTERRUPTED"), result = generate => result };
        return result
            .map(|value| json!({"text":value["text"]}))
            .map_err(|error| match error.code.as_str() {
                "LIMIT_EXCEEDED" => "LIMIT_EXCEEDED",
                "PROVIDER_PROTOCOL" => "PROVIDER_PROTOCOL",
                _ => "PROVIDER_FAILED",
            });
    }
    let now = crate::retry::now();
    input["nativeSession"] = json!({"id":identity,"projectID":super::worktree_project(&c.directory)?["id"],"agent":model.agent,"model":model.public,"location":{"directory":c.directory},"time":{"created":now,"updated":now},"cost":0,"tokens":{"input":0,"output":0,"reasoning":0,"cache":{"read":0,"write":0}}});
    input["toolChoice"] = json!("none");
    let mut bridge = tokio::select! { biased; _ = cancel.cancelled() => return Err("INTERRUPTED"), bridge = bridge.lock() => bridge };
    let instance = bridge
        .instance(&c, &json!({"mode":"effect","paths":[]}))
        .await?
        .ok_or("BRIDGE_FAILED")?;
    let result = bridge
        .cancellable_call(
            json!({"op":"model.execute","instance":instance,"input":input,"timeoutMs":c.timeout}),
            cancel.clone(),
            "session.retry.cancel",
        )
        .await?;
    if cancel.is_cancelled() {
        return Err("INTERRUPTED");
    }
    if result["completed"] != true {
        return Err("PROVIDER_FAILED");
    }
    Ok(json!({"text":result["content"].as_str().ok_or("PROVIDER_PROTOCOL")?}))
}
