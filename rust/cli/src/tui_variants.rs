use serde_json::{json, Value};

// Port of Variant.resolve/PROTOCOLS in OpenCode 2.3.2 at
// 0cb1d0f04eade50562487292f53f5146cb07734d. Snapshot variants are
// retained; this resolver handles new models and configured reasoning controls.
enum Support {
    Effort(Option<Vec<String>>),
    Toggle,
    Budget { min: f64, max: Option<f64> },
}

pub(super) fn resolve(model: &Value, reasoning: Option<&Value>) -> Vec<Value> {
    let mut support = Vec::new();
    if let Some(reasoning) = reasoning {
        if reasoning["supported"] != true {
            return Vec::new();
        }
        if reasoning["toggle"] == true {
            support.push(Support::Toggle);
        }
        if let Some(effort) = reasoning["effort"].as_array() {
            support.push(Support::Effort(Some(
                effort
                    .iter()
                    .filter_map(Value::as_str)
                    .filter(|value| *value != "default")
                    .map(str::to_owned)
                    .collect(),
            )));
        }
        if let Some(budget) = reasoning.get("budget") {
            support.push(Support::Budget {
                min: budget["min"].as_f64().unwrap_or(0.0),
                max: budget["max"].as_f64(),
            });
        }
    } else {
        support.push(Support::Effort(None));
    }
    let toggle = support
        .iter()
        .find(|item| matches!(item, Support::Toggle))
        .map(|item| protocol(model, item))
        .unwrap_or_default();
    let main = support
        .iter()
        .find(|item| matches!(item, Support::Effort(_)))
        .or_else(|| {
            support
                .iter()
                .find(|item| matches!(item, Support::Budget { .. }))
        })
        .map(|item| protocol(model, item))
        .unwrap_or_else(|| toggle.clone());
    let mut result = Vec::new();
    for variant in toggle
        .into_iter()
        .filter(|item| item["id"] == "none")
        .chain(main)
    {
        if !result
            .iter()
            .any(|item: &Value| item["id"] == variant["id"])
        {
            result.push(variant);
        }
    }
    result
}

fn variants(ids: &[String], spell: impl Fn(&str) -> Value) -> Vec<Value> {
    ids.iter()
        .map(|id| {
            let mut value = spell(id);
            value["id"] = json!(id);
            value
        })
        .collect()
}
fn toggle(off: Value, on: Value) -> Vec<Value> {
    let mut off = off;
    let mut on = on;
    off["id"] = json!("none");
    on["id"] = json!("thinking");
    vec![off, on]
}
fn values(support: &Support, defaults: &[&str]) -> Vec<String> {
    match support {
        Support::Effort(Some(values)) => values.clone(),
        _ => defaults.iter().map(|value| (*value).to_owned()).collect(),
    }
}
fn budgets(
    model: &Value,
    support: &Support,
    ceiling: f64,
    spell: impl Fn(f64) -> Value,
) -> Vec<Value> {
    let Support::Budget { min, max } = support else {
        return Vec::new();
    };
    let maximum = max
        .unwrap_or(ceiling - 1.0)
        .min(model["limit"]["output"].as_f64().unwrap_or(0.0) - 1.0)
        .min(ceiling - 1.0);
    if maximum <= 0.0 {
        return Vec::new();
    }
    let high = ((maximum + 1.0) / 2.0).floor().max(*min).min(maximum);
    [("high", high), ("max", maximum)]
        .into_iter()
        .map(|(id, tokens)| {
            let mut value = spell(tokens);
            value["id"] = json!(id);
            value
        })
        .collect()
}
fn claude(model: &Value) -> (String, u32, u32, bool, bool) {
    static FAMILY: std::sync::LazyLock<regex::Regex> = std::sync::LazyLock::new(|| {
        regex::Regex::new(r"(?i)(?:claude-)?(opus|sonnet|haiku|fable|mythos)-(\d+)(?:[.-](\d+))?")
            .expect("claude family pattern")
    });
    static VERSION: std::sync::LazyLock<regex::Regex> = std::sync::LazyLock::new(|| {
        regex::Regex::new(r"(?i)claude-(\d+)(?:[.-](\d+))?-(opus|sonnet|haiku|fable|mythos)")
            .expect("claude version pattern")
    });
    let id = model["modelID"]
        .as_str()
        .or_else(|| model["id"].as_str())
        .unwrap_or("");
    let (family, major, minor) = if let Some(c) = FAMILY.captures(id) {
        (
            c[1].to_lowercase(),
            c[2].parse().unwrap_or(0),
            c.get(3).and_then(|v| v.as_str().parse().ok()).unwrap_or(0),
        )
    } else if let Some(c) = VERSION.captures(id) {
        (
            c[3].to_lowercase(),
            c[1].parse().unwrap_or(0),
            c.get(2).and_then(|v| v.as_str().parse().ok()).unwrap_or(0),
        )
    } else {
        (String::new(), 0, 0)
    };
    let manual = major == 3 && minor == 7 || major == 4 && minor < 6;
    let always = matches!(family.as_str(), "fable" | "mythos")
        || id.to_lowercase().contains("mythos-preview");
    (family, major, minor, manual, always)
}
fn protocol(model: &Value, support: &Support) -> Vec<Value> {
    let package = model["package"].as_str().unwrap_or("");
    let route = package
        .strip_prefix("@opencode/ai/providers/")
        .unwrap_or(package);
    let id = model["modelID"]
        .as_str()
        .or_else(|| model["id"].as_str())
        .unwrap_or("");
    let lower = id.to_lowercase();
    let effort = matches!(support, Support::Effort(_));
    let defaults = matches!(support, Support::Effort(None));
    let output = model["limit"]["output"].as_f64().unwrap_or(0.0);
    let common = ["low", "medium", "high"];
    let route = match route {
        "cloudflare-ai-gateway" if id.starts_with("openai/") => "openai/responses",
        "cloudflare-ai-gateway" if id.starts_with("anthropic/") => "anthropic",
        "cloudflare-ai-gateway" => "openai/chat",
        "vercel-ai-gateway" | "aisdk:@ai-sdk/gateway" if id.starts_with("openai/gpt-") => {
            "openai/responses"
        }
        "vercel-ai-gateway" | "aisdk:@ai-sdk/gateway" if id.starts_with("spacexai/grok-") => {
            "openai-compatible/responses"
        }
        "vercel-ai-gateway" | "aisdk:@ai-sdk/gateway" | "vercel-ai-gateway/messages"
            if id.starts_with("anthropic/") =>
        {
            "anthropic"
        }
        "vercel-ai-gateway/responses" if id.starts_with("openai/gpt-") => "openai/responses",
        "vercel-ai-gateway/responses" => "openai-compatible/responses",
        "openai-compatible" if model["providerID"] == "nvidia" => "nvidia",
        "aisdk:gitlab-ai-provider" if lower.starts_with("duo-workflow") => "",
        "aisdk:gitlab-ai-provider" if !claude(model).0.is_empty() => "gitlab-anthropic",
        "aisdk:gitlab-ai-provider" if lower.contains("gpt") || lower.contains("codex") => {
            "openai/chat"
        }
        "aisdk:gitlab-ai-provider" => "",
        other => other,
    };
    let response = matches!(
        route,
        "openai"
            | "openai/responses"
            | "azure"
            | "azure/responses"
            | "amazon-bedrock/mantle"
            | "amazon-bedrock/mantle/responses"
            | "alibaba/responses"
            | "meta"
            | "meta/responses"
            | "minimax/responses"
            | "moonshot/responses"
            | "zai-coding-plan/responses"
    );
    let open_response = matches!(
        route,
        "openai-compatible/responses"
            | "openai-compatible-responses"
            | "google-vertex/responses"
            | "xai"
            | "digitalocean/responses"
            | "openrouter/responses"
            | "venice/responses"
    );
    if response || open_response {
        if !effort {
            return Vec::new();
        }
        return variants(
            &values(
                support,
                if response {
                    &["none", "minimal", "low", "medium", "high", "xhigh"]
                } else {
                    &common
                },
            ),
            |value| json!({"settings":{"reasoningEffort":value,"reasoningSummary":"auto","include":["reasoning.encrypted_content"]}}),
        );
    }
    if matches!(
        route,
        "anthropic"
            | "anthropic-compatible"
            | "amazon-bedrock/mantle/messages"
            | "azure/messages"
            | "google-vertex/messages"
            | "google-vertex-messages"
            | "meta/messages"
            | "gitlab-anthropic"
    ) {
        let (family, major, minor, manual, always) = claude(model);
        let gitlab = route == "gitlab-anthropic";
        let opus45 = family == "opus" && major == 4 && minor == 5;
        if effort && manual && (gitlab || !opus45) {
            return protocol(
                model,
                &Support::Budget {
                    min: 1024.0,
                    max: None,
                },
            );
        }
        if matches!(support, Support::Budget { .. }) {
            return budgets(
                model,
                support,
                32000.0,
                |tokens| json!({"settings":{"thinking":{"type":"enabled","budgetTokens":tokens}}}),
            );
        }
        let thinking = if manual {
            let tokens = 16000.0_f64.min(output - 1.0);
            if tokens < 1024.0 {
                return Vec::new();
            }
            json!({"type":"enabled","budgetTokens":tokens})
        } else if gitlab {
            json!({"type":"adaptive","effort":"high"})
        } else {
            json!({"type":"adaptive","display":"summarized"})
        };
        return match support {
            Support::Effort(_) => variants(
                &values(
                    support,
                    if major == 4 && minor == 6 {
                        &["low", "medium", "high", "max"]
                    } else {
                        &["low", "medium", "high", "xhigh", "max"]
                    },
                )
                .into_iter()
                .filter(|value| gitlab || !always || value != "none")
                .collect::<Vec<_>>(),
                |value| {
                    if value == "none" {
                        return json!({"settings":{"thinking":{"type":"disabled"}}});
                    }
                    if gitlab {
                        return json!({"settings":{"thinking":{"type":"adaptive","effort":value}}});
                    }
                    json!({"settings":{"thinking":thinking,"effort":value}})
                },
            ),
            Support::Toggle if !always => toggle(
                json!({"settings":{"thinking":{"type":"disabled"}}}),
                json!({"settings":{"thinking":thinking}}),
            ),
            Support::Budget { .. } => budgets(
                model,
                support,
                32000.0,
                |tokens| json!({"settings":{"thinking":{"type":"enabled","budgetTokens":tokens}}}),
            ),
            _ => Vec::new(),
        };
    }
    if matches!(
        route,
        "google"
            | "google-vertex"
            | "google-vertex/gemini"
            | "google/images"
            | "google-vertex/images"
    ) {
        return match support {
            Support::Effort(_) => variants(
                &values(support, &common),
                |value| json!({"settings":{"thinkingConfig":{"includeThoughts":true,"thinkingLevel":value}}}),
            ),
            Support::Toggle => toggle(
                json!({"settings":{"thinkingConfig":{"includeThoughts":false,"thinkingBudget":0}}}),
                json!({"settings":{"thinkingConfig":{"includeThoughts":true,"thinkingBudget":-1}}}),
            ),
            Support::Budget { .. } => budgets(
                model,
                support,
                output,
                |tokens| json!({"settings":{"thinkingConfig":{"includeThoughts":true,"thinkingBudget":tokens}}}),
            ),
        };
    }
    if matches!(route, "google/interactions" | "google-vertex/interactions") {
        return if effort {
            variants(
                &values(support, &common),
                |value| json!({"settings":{"thinkingLevel":value,"thinkingSummaries":"auto"}}),
            )
        } else {
            Vec::new()
        };
    }
    if route == "openrouter" {
        return match support {
            Support::Effort(_) => variants(
                &values(support, &common),
                |value| json!({"settings":{"reasoning":{"effort":value}}}),
            ),
            Support::Toggle => toggle(
                json!({"settings":{"reasoning":{"enabled":false}}}),
                json!({"settings":{"reasoning":{"enabled":true}}}),
            ),
            Support::Budget { .. } => budgets(
                model,
                support,
                output,
                |tokens| json!({"settings":{"reasoning":{"max_tokens":tokens}}}),
            ),
        };
    }
    if route == "amazon-bedrock" {
        let anthropic = id.contains("anthropic");
        return match support {
            Support::Effort(_) => variants(&values(support, &common), |value| {
                let mut fields = if anthropic {
                    json!({"output_config":{"effort":value}})
                } else if id.contains("openai.gpt-oss") {
                    json!({"reasoning_effort":value})
                } else if id.contains("openai.") || id.contains("xai.") {
                    json!({"reasoning":{"effort":value}})
                } else {
                    json!({"reasoningConfig":{"type":"enabled","maxReasoningEffort":value}})
                };
                if anthropic && !claude(model).3 {
                    fields["thinking"] = json!({"type":"adaptive","display":"summarized"});
                }
                json!({"body":{"additionalModelRequestFields":fields}})
            }),
            Support::Toggle => {
                if anthropic {
                    toggle(
                        json!({"body":{"additionalModelRequestFields":{"thinking":{"type":"disabled"}}}}),
                        json!({"body":{"additionalModelRequestFields":{"thinking":{"type":"adaptive","display":"summarized"}}}}),
                    )
                } else {
                    toggle(
                        json!({"body":{"additionalModelRequestFields":{"reasoningConfig":{"type":"disabled"}}}}),
                        json!({"body":{"additionalModelRequestFields":{"reasoningConfig":{"type":"enabled"}}}}),
                    )
                }
            }
            Support::Budget { .. } => budgets(
                model,
                support,
                if anthropic { 32000.0 } else { output },
                |tokens| {
                    if anthropic {
                        json!({"settings":{"thinking":{"type":"enabled","budgetTokens":tokens}}})
                    } else {
                        json!({"body":{"additionalModelRequestFields":{"reasoningConfig":{"type":"enabled","budgetTokens":tokens}}}})
                    }
                },
            ),
        };
    }
    if route == "aisdk:@jerome-benoit/sap-ai-provider-v2" {
        let sap = |params: Value| json!({"settings":{"modelParams":params}});
        return match support {
            Support::Effort(_) => variants(&values(support, &common), |value| {
                if id.contains("anthropic") {
                    let mut fields = json!({"output_config":{"effort":value}});
                    if !claude(model).3 {
                        fields["thinking"] = json!({"type":"adaptive","display":"summarized"});
                    }
                    return sap(json!({"additionalModelRequestFields":fields}));
                }
                if id.contains("gemini") {
                    return sap(
                        json!({"thinkingConfig":{"includeThoughts":true,"thinkingLevel":value}}),
                    );
                }
                if id.contains("amazon--nova") {
                    return sap(
                        json!({"additionalModelRequestFields":{"output_config":{"effort":value}}}),
                    );
                }
                sap(json!({"reasoning_effort":value}))
            }),
            Support::Toggle => {
                if id.contains("gemini") {
                    return toggle(
                        sap(json!({"thinkingConfig":{"includeThoughts":false,"thinkingBudget":0}})),
                        sap(json!({"thinkingConfig":{"includeThoughts":true,"thinkingBudget":-1}})),
                    );
                }
                if id.contains("cohere") {
                    return toggle(
                        sap(json!({"thinking":{"type":"disabled"}})),
                        sap(json!({"thinking":{"type":"enabled"}})),
                    );
                }
                if id.contains("amazon--nova") || id.contains("anthropic") {
                    return toggle(
                        sap(
                            json!({"additionalModelRequestFields":{"thinking":{"type":"disabled"}}}),
                        ),
                        sap(
                            json!({"additionalModelRequestFields":{"thinking":if id.contains("anthropic") {json!({"type":"adaptive","display":"summarized"})} else {json!({"type":"enabled"})}}}),
                        ),
                    );
                }
                Vec::new()
            }
            Support::Budget { .. } => {
                if id.contains("anthropic") {
                    return budgets(model, support, 32000.0, |tokens| {
                        sap(
                            json!({"additionalModelRequestFields":{"thinking":{"type":"enabled","budget_tokens":tokens}}}),
                        )
                    });
                }
                if id.contains("gemini") {
                    return budgets(model, support, output, |tokens| {
                        sap(
                            json!({"thinkingConfig":{"includeThoughts":true,"thinkingBudget":tokens}}),
                        )
                    });
                }
                if id.contains("cohere") {
                    return budgets(model, support, output, |tokens| {
                        sap(json!({"thinking":{"type":"enabled","token_budget":tokens}}))
                    });
                }
                Vec::new()
            }
        };
    }
    if route == "cohere" {
        return match support {
            Support::Toggle => toggle(
                json!({"settings":{"thinking":{"type":"disabled"}}}),
                json!({"settings":{"thinking":{"type":"enabled"}}}),
            ),
            Support::Budget { .. } => budgets(
                model,
                support,
                output,
                |tokens| json!({"settings":{"thinking":{"type":"enabled","tokenBudget":tokens}}}),
            ),
            _ => Vec::new(),
        };
    }
    if matches!(route, "alibaba" | "alibaba/chat" | "alibaba/messages") {
        let messages = route.ends_with("messages");
        if effort
            && defaults
            && !messages
            && ["-thinking", "qwq", "deepseek-r1", "minimax-m2"]
                .iter()
                .any(|part| lower.contains(part))
        {
            return Vec::new();
        }
        return match support {
            Support::Effort(_) => variants(
                &values(
                    support,
                    if lower.contains("glm") || lower.contains("deepseek") {
                        &["high", "max"]
                    } else {
                        &["low", "medium", "xhigh"]
                    },
                ),
                |value| {
                    if messages {
                        if value == "none" {
                            json!({"settings":{"thinking":{"type":"disabled"}}})
                        } else {
                            json!({"settings":{"thinking":{"type":"enabled"},"effort":value}})
                        }
                    } else if value == "none" {
                        json!({"settings":{"enableThinking":false}})
                    } else {
                        json!({"settings":{"enableThinking":true,"reasoningEffort":value}})
                    }
                },
            ),
            Support::Toggle => {
                if messages {
                    toggle(
                        json!({"settings":{"thinking":{"type":"disabled"}}}),
                        json!({"settings":{"thinking":{"type":"enabled"}}}),
                    )
                } else {
                    toggle(
                        json!({"settings":{"enableThinking":false}}),
                        json!({"settings":{"enableThinking":true}}),
                    )
                }
            }
            Support::Budget { .. } => budgets(model, support, 64000.0, |tokens| {
                if messages {
                    json!({"settings":{"thinking":{"type":"enabled","budgetTokens":tokens}}})
                } else {
                    json!({"settings":{"enableThinking":true,"thinkingBudget":tokens}})
                }
            }),
        };
    }
    if matches!(route, "minimax" | "minimax/messages") {
        static FIXED: std::sync::LazyLock<regex::Regex> = std::sync::LazyLock::new(|| {
            regex::Regex::new(r"(?i)minimax[-.]?m2(?:[.-]|$)").expect("minimax pattern")
        });
        return if !FIXED.is_match(id) && (matches!(support, Support::Toggle) || defaults) {
            toggle(
                json!({"settings":{"thinking":{"type":"disabled"}}}),
                json!({"settings":{"thinking":{"type":"adaptive"}}}),
            )
        } else {
            Vec::new()
        };
    }
    if matches!(route, "moonshot" | "moonshot/chat" | "moonshot/messages") {
        if route.ends_with("messages") {
            return if effort
                && !["kimi-k2", "kimi.k2", "kimik2"]
                    .iter()
                    .any(|part| lower.contains(part))
            {
                variants(
                    &values(support, &["low", "high", "max"]),
                    |value| json!({"settings":{"effort":value}}),
                )
            } else {
                Vec::new()
            };
        }
        if ["k2-thinking", "k2.7-code", "k2-7-code"]
            .iter()
            .any(|part| lower.contains(part))
        {
            return Vec::new();
        }
        let configurable = ["k2.5", "k2-5", "k2.6", "k2-6"]
            .iter()
            .any(|part| lower.contains(part));
        if configurable {
            return if defaults || matches!(support, Support::Toggle) {
                toggle(
                    json!({"settings":{"thinking":{"type":"disabled"}}}),
                    json!({"settings":{"thinking":{"type":"enabled"}}}),
                )
            } else {
                Vec::new()
            };
        }
        return if effort {
            variants(
                &values(support, &["low", "high", "max"]),
                |value| json!({"settings":{"reasoningEffort":value}}),
            )
        } else {
            Vec::new()
        };
    }
    if matches!(
        route,
        "zai"
            | "zai/chat"
            | "zai-coding-plan"
            | "zai-coding-plan/chat"
            | "zai-coding-plan/messages"
    ) {
        static VERSION: std::sync::LazyLock<regex::Regex> = std::sync::LazyLock::new(|| {
            regex::Regex::new(r"glm-?(\d+)(?:(?:[.-]|p)(\d+))?").expect("glm pattern")
        });
        let version = VERSION.captures(&lower);
        let major = version.as_ref().and_then(|c| c[1].parse::<u32>().ok());
        let minor = version
            .as_ref()
            .and_then(|c| c.get(2))
            .and_then(|v| v.as_str().parse::<u32>().ok())
            .unwrap_or(0);
        if route.ends_with("messages") {
            let forced = ["glm-5.3", "glm-5-3", "glm-5p3"]
                .iter()
                .any(|part| lower.contains(part));
            return match support {
                Support::Effort(_) => variants(
                    &values(
                        support,
                        if forced {
                            &["low", "high", "max"]
                        } else {
                            &["high", "max"]
                        },
                    ),
                    |value| json!({"settings":{"thinking":{"type":if matches!(value,"none"|"minimal") {"disabled"} else {"enabled"}},"effort":value}}),
                ),
                Support::Toggle if !forced => toggle(
                    json!({"settings":{"thinking":{"type":"disabled"}}}),
                    json!({"settings":{"thinking":{"type":"enabled"}}}),
                ),
                _ => Vec::new(),
            };
        }
        let latest = route.contains("coding-plan")
            || major.is_none_or(|major| major > 5 || major == 5 && minor >= 3);
        if matches!(support, Support::Toggle)
            || defaults && !latest && !(major == Some(5) && minor == 2)
        {
            return if latest {
                Vec::new()
            } else {
                toggle(
                    json!({"settings":{"thinking":{"type":"disabled"}}}),
                    json!({"settings":{"thinking":{"type":"enabled","clear_thinking":false}}}),
                )
            };
        }
        return if effort {
            variants(
                &values(
                    support,
                    if latest {
                        &["low", "high", "max"]
                    } else {
                        &["high", "max"]
                    },
                ),
                |value| {
                    if matches!(value, "none" | "minimal") {
                        json!({"settings":{"thinking":{"type":"disabled"}}})
                    } else {
                        json!({"settings":{"thinking":{"type":"enabled","clear_thinking":false},"reasoningEffort":value}})
                    }
                },
            )
        } else {
            Vec::new()
        };
    }
    if matches!(
        route,
        "vercel-ai-gateway"
            | "aisdk:@ai-sdk/gateway"
            | "vercel-ai-gateway/messages"
            | "vercel-ai-gateway/chat"
    ) {
        return match support {
            Support::Toggle => toggle(
                json!({"settings":{"thinking":{"type":"disabled"}}}),
                json!({"settings":{"thinking":{"type":"adaptive"}}}),
            ),
            Support::Budget { .. } => budgets(
                model,
                support,
                if id.starts_with("alibaba/") {
                    64000.0
                } else {
                    output
                },
                |tokens| json!({"settings":{"thinking":{"type":"enabled","budgetTokens":tokens}}}),
            ),
            _ => variants(
                &values(support, &common),
                |value| json!({"settings":{"reasoningEffort":value}}),
            ),
        };
    }
    chat(model, support, route)
}

fn chat(model: &Value, support: &Support, route: &str) -> Vec<Value> {
    let id = model["modelID"].as_str().unwrap_or("").to_lowercase();
    let effort = matches!(support, Support::Effort(_));
    let defaults = matches!(support, Support::Effort(None));
    let common = ["low", "medium", "high"];
    let template = |key: &str, on: bool| json!({"body":{"chat_template_kwargs":{key:on}}});
    if route == "nvidia" {
        if id.contains("deepseek-v4") {
            return match support {
                Support::Toggle => toggle(template("thinking", false), template("thinking", true)),
                Support::Effort(_) => {
                    variants(&values(support, &["none", "high", "max"]), |value| {
                        if value == "none" {
                            template("thinking", false)
                        } else {
                            json!({"body":{"chat_template_kwargs":{"thinking":true,"reasoning_effort":value}}})
                        }
                    })
                }
                _ => Vec::new(),
            };
        }
        if id.contains("kimi-k2.6") || id.contains("kimi-k2-6") {
            return toggle(template("thinking", false), template("thinking", true));
        }
        if id.contains("kimi-k3") {
            return match support {
                Support::Toggle => toggle(template("thinking", false), template("thinking", true)),
                Support::Effort(_) => variants(
                    &values(support, &["low", "high", "max"]),
                    |value| json!({"settings":{"reasoningEffort":value}}),
                ),
                _ => Vec::new(),
            };
        }
        if id.contains("minimax-m3") {
            return toggle(
                json!({"body":{"chat_template_kwargs":{"thinking_mode":"disabled"}}}),
                json!({"body":{"chat_template_kwargs":{"thinking_mode":"enabled"}}}),
            );
        }
        if id.contains("glm") {
            return toggle(
                template("enable_thinking", false),
                json!({"body":{"chat_template_kwargs":{"enable_thinking":true,"clear_thinking":false}}}),
            );
        }
        if matches!(support, Support::Toggle)
            || defaults
                && ["qwen", "gemma", "nemotron"]
                    .iter()
                    .any(|part| id.contains(part))
        {
            return toggle(
                template("enable_thinking", false),
                template("enable_thinking", true),
            );
        }
        if matches!(support, Support::Budget { .. }) {
            return budgets(
                model,
                support,
                model["limit"]["output"].as_f64().unwrap_or(0.0),
                |tokens| json!({"body":{"chat_template_kwargs":{"enable_thinking":true},"reasoning_budget":tokens}}),
            );
        }
    }
    if route == "deepinfra" {
        static FIXED: std::sync::LazyLock<regex::Regex> = std::sync::LazyLock::new(|| {
            regex::Regex::new(r"(?i)kimi[-.]?k2[.-]7-code").expect("kimi pattern")
        });
        if FIXED.is_match(&id) {
            return Vec::new();
        }
    }
    if matches!(support, Support::Toggle) {
        return match route {
            "google-vertex/chat" => {
                let key = if id.contains("deepseek") {
                    "thinking"
                } else {
                    "enable_thinking"
                };
                toggle(template(key, false), template(key, true))
            }
            "deepseek" => toggle(
                json!({"body":{"thinking":{"type":"disabled"}}}),
                json!({"body":{"thinking":{"type":"enabled"}}}),
            ),
            "deepinfra" => toggle(
                json!({"body":{"reasoning":{"enabled":false}}}),
                json!({"body":{"reasoning":{"enabled":true}}}),
            ),
            "venice" | "aisdk:venice-ai-sdk-provider" => toggle(
                json!({"settings":{"reasoning":{"enabled":false}}}),
                json!({"settings":{"reasoning":{"enabled":true}}}),
            ),
            "baseten" => toggle(
                json!({"body":{"chat_template_args":{"enable_thinking":false}}}),
                json!({"body":{"chat_template_args":{"enable_thinking":true}}}),
            ),
            "cloudflare-workers-ai" => toggle(
                json!({"body":{"chat_template_kwargs":{"enable_thinking":false,"thinking":false}}}),
                json!({"body":{"chat_template_kwargs":{"enable_thinking":true,"thinking":true}}}),
            ),
            _ => Vec::new(),
        };
    }
    if !effort {
        return Vec::new();
    }
    let plain = matches!(
        route,
        "openai-compatible"
            | "openai/chat"
            | "azure/chat"
            | "amazon-bedrock/mantle/chat"
            | "google-vertex/chat"
            | "cerebras"
            | "cohere/chat"
            | "digitalocean"
            | "fireworks"
            | "groq"
            | "meta/chat"
            | "minimax/chat"
            | "mistral"
            | "google-vertex/mistral"
            | "togetherai"
            | "venice"
            | "aisdk:venice-ai-sdk-provider"
            | "deepinfra"
            | "nvidia"
    );
    if !plain && !matches!(route, "baseten" | "deepseek" | "cloudflare-workers-ai") {
        return Vec::new();
    }
    variants(
        &values(
            support,
            if route == "deepseek" {
                &["low", "high", "max"]
            } else {
                &common
            },
        ),
        |value| {
            if route == "deepseek" {
                return if value == "none" {
                    json!({"body":{"thinking":{"type":"disabled"}}})
                } else {
                    json!({"settings":{"reasoningEffort":value},"body":{"thinking":{"type":"enabled"}}})
                };
            }
            if route == "cloudflare-workers-ai" && value == "none" {
                return json!({"body":{"chat_template_kwargs":{"enable_thinking":false,"thinking":false}}});
            }
            let mut result = json!({"settings":{"reasoningEffort":value}});
            if route == "baseten"
                && ["glm-5.2", "glm-5-2", "glm-5p2"]
                    .iter()
                    .any(|part| id.contains(part))
            {
                result["body"] = json!({"chat_template_args":{"enable_thinking":value!="none"}});
            }
            if route == "baseten" && id.contains("deepseek-v4-pro-0813") && value != "none" {
                result["body"] = json!({"thinking":{"type":"enabled"}});
            }
            result
        },
    )
}
