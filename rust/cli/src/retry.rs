use regex::Regex;
use reqwest::header::HeaderMap;
use serde_json::Value;
use std::sync::OnceLock;
use std::time::{SystemTime, UNIX_EPOCH};

#[derive(Clone, Copy, PartialEq)]
pub(super) enum Class {
    Context,
    Invalid,
    Policy,
    Quota,
    Auth,
    Rate,
    Internal,
    Unknown,
    Transport,
}
pub(super) struct Failure {
    pub code: &'static str,
    pub class: Class,
    pub headers: HeaderMap,
    pub eligible: bool,
}
impl Failure {
    pub fn terminal(code: &'static str) -> Self {
        Self {
            code,
            class: Class::Invalid,
            headers: HeaderMap::new(),
            eligible: false,
        }
    }
    pub fn new(code: &'static str, class: Class, headers: HeaderMap, eligible: bool) -> Self {
        Self {
            code,
            class,
            headers,
            eligible,
        }
    }
    pub fn retryable(&self) -> bool {
        if !self.eligible || self.class == Class::Context {
            return false;
        }
        match self
            .headers
            .get("x-should-retry")
            .and_then(|v| v.to_str().ok())
        {
            Some("true") => true,
            Some("false") => false,
            _ => matches!(
                self.class,
                Class::Rate | Class::Internal | Class::Unknown | Class::Transport
            ),
        }
    }
}
impl From<&'static str> for Failure {
    fn from(code: &'static str) -> Self {
        Self::terminal(code)
    }
}
fn patterns() -> &'static Vec<Regex> {
    static PATTERNS: OnceLock<Vec<Regex>> = OnceLock::new();
    PATTERNS.get_or_init(|| [
        r"prompt is too long", r"input is too long for requested model", r"exceeds the context window",
        r"exceeds (?:the )?(?:models |model's )?maximum context length(?: of [0-9,]+ tokens?|\s*\([0-9,]+\))",
        r"input token count[^\n]*exceeds the maximum", r"tokens in request more than max tokens allowed",
        r"maximum prompt length is [0-9]+", r"reduce the length of the messages", r"maximum context length is [0-9]+ tokens",
        r"exceeds (?:the )?maximum allowed input length of [0-9,]+ tokens?",
        r"input \([0-9]+ tokens\) is longer than the model(?:s|'s) context length \([0-9]+ tokens\)",
        r"exceeds the limit of [0-9]+", r"exceeds the available context size", r"greater than the context length",
        r"context window exceeds limit", r"exceeded model token limit", r"context[_ ]length[_ ]exceeded",
        r"context length is only [0-9]+ tokens", r"input length[^\n]*exceeds[^\n]*context length",
        r"prompt too long; exceeded (?:max )?context length", r"too large for model with [0-9]+ maximum context length",
        r"prompt has [0-9,]+ tokens?, but the configured context size is [0-9,]+ tokens?", r"model_context_window_exceeded",
        r"range of input length should be", r"too many tokens", r"token limit exceeded", r"request_too_large",
        r"^(?:400|413)\s*(?:status code)?\s*\(no body\)",
        r"rate increased too quickly|rate[-_\s]?limit|too[_\s]?many[_\s]?requests",
        r"insufficient[-_\s]?quota|quota[-_\s]?exceeded|budget exceeded|usage limit",
        r"violating our usage policy|blocked by content filtering policy|content[-_\s]?policy|rejected as a result of our safety system",
        r"(?-u:\b)(?:try again|(?:please |you can )?retry (?:the |this |your )?request|try (?:the |this |your )?request again|(?:currently |temporarily )?at capacity|overloaded|temporarily unavailable|service[-_\s]?unavailable|(?:server|internal)[-_\s]?error|server (?:is )?busy|provider returned (?:an )?error|resource[-_\s]?exhausted|upstream (?:connect|connection|request)|request buffer limit while retrying upstream)(?-u:\b)",
        r"^[^:\n]+: \[(?P<code>(?-u:[a-z0-9_.-]+))\]",
    ].iter().map(|p| Regex::new(&format!("(?i){p}")).expect("static classifier pattern")).collect())
}
pub(super) fn classify(
    status: Option<u16>,
    message: &str,
    raw: &str,
    payload: Option<&Value>,
) -> Class {
    let mut codes = Vec::new();
    let decoded = [
        serde_json::from_str::<Value>(raw).ok(),
        serde_json::from_str::<Value>(message).ok(),
    ];
    for v in payload.into_iter().chain(decoded.iter().flatten()) {
        for path in [
            "/code",
            "/error_type",
            "/error/code",
            "/error/type",
            "/error/status",
            "/error/error_type",
            "/error/innererror/code",
            "/error/metadata/error_type",
            "/response/error/code",
            "/response/error_type",
            "/exception/type",
        ] {
            if let Some(s) = v.pointer(path).and_then(Value::as_str) {
                codes.push(s.to_ascii_lowercase());
            }
        }
        if v["errors"].is_array() {
            if let Some(s) = v["name"].as_str() {
                codes.push(s.to_ascii_lowercase());
            }
        }
    }
    let p = patterns();
    if let Some(capture) = p[32].captures(message) {
        codes.push(capture[1].to_ascii_lowercase());
    }
    let has = |set: &[&str]| codes.iter().any(|c| set.contains(&c.as_str()));
    let text = format!("{message}\n{raw}").to_ascii_lowercase();
    let client = status.is_none_or(|s| (400..500).contains(&s));
    if client
        && (has(&[
            "context_length_exceeded",
            "model_context_window_exceeded",
            "request_too_large",
        ]) || (!text.starts_with("throttling error:")
            && !text.starts_with("service unavailable:")
            && !text.contains("rate limit")
            && !text.contains("too many requests")
            && p[..28].iter().any(|r| r.is_match(&text))))
    {
        return Class::Context;
    }
    if status == Some(413)
        || [
            "request entity too large",
            "payload too large",
            "request too large",
        ]
        .iter()
        .any(|s| text.contains(s))
    {
        return Class::Invalid;
    }
    if has(&[
        "content_filter",
        "content_moderation",
        "responsibleaipolicyviolation",
        "content_policy_violation",
        "image_content_policy_violation",
        "refusal",
    ]) || client && p[30].is_match(message)
    {
        return Class::Policy;
    }
    if status == Some(402)
        || has(&[
            "insufficient_quota",
            "usage_not_included",
            "billing_error",
            "gousagelimiterror",
            "freeusagelimiterror",
            "creditlimitexceeded",
        ])
        || status == Some(429) && p[29].is_match(&text)
    {
        return Class::Quota;
    }
    if matches!(status, Some(401 | 403)) || has(&["authentication_error", "permission_error"]) {
        return Class::Auth;
    }
    if status == Some(429)
        || codes.iter().any(|c| c.contains("rate_limit"))
        || has(&["too_many_requests", "throttlingexception"])
        || p[28].is_match(&text)
    {
        return Class::Rate;
    }
    let invalid = has(&[
        "invalid_prompt",
        "invalid_request_error",
        "validationexception",
    ]);
    if status.is_some_and(|s| s == 408 || s == 409 || s >= 500)
        || status.is_none_or(|s| s < 400)
            && (has(&[
                "api_error",
                "internal_error",
                "internalserverexception",
                "modelstreamerrorexception",
                "overloaded_error",
                "server_error",
                "server_is_overloaded",
                "slow_down",
                "serviceunavailableexception",
            ]) || codes
                .iter()
                .any(|c| c.contains("exhausted") || c.contains("unavailable"))
                || !invalid && p[31].is_match(&text))
    {
        return Class::Internal;
    }
    if invalid || status.is_some_and(|s| (400..500).contains(&s)) {
        return Class::Invalid;
    }
    Class::Unknown
}
pub(super) fn now() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_millis() as u64
}
fn numeric(s: &str) -> Option<f64> {
    let s = s.trim();
    if s.is_empty() {
        return Some(0.0);
    }
    for (prefix, radix) in [("0x", 16), ("0b", 2), ("0o", 8)] {
        if let Some(rest) = s.to_ascii_lowercase().strip_prefix(prefix) {
            if rest.is_empty() {
                return None;
            }
            return rest
                .chars()
                .try_fold(0.0, |value, digit| {
                    digit
                        .to_digit(radix)
                        .map(|digit| value * f64::from(radix) + f64::from(digit))
                })
                .filter(|v| v.is_finite());
        }
    }
    s.parse::<f64>().ok().filter(|v| v.is_finite())
}
pub(super) fn delay(f: &Failure, attempt: u64) -> u64 {
    let random = std::fs::File::open("/dev/urandom")
        .ok()
        .and_then(|mut file| {
            let mut bytes = [0; 8];
            std::io::Read::read_exact(&mut file, &mut bytes)
                .ok()
                .map(|()| u64::from_ne_bytes(bytes))
        })
        .unwrap_or_else(now);
    let base = (2000u64.saturating_mul(1u64 << (attempt - 1).min(10))).min(10000) as f64
        * (0.8 + 0.4 * random as f64 / u64::MAX as f64);
    let hint = if matches!(f.class, Class::Rate | Class::Internal) {
        f.headers
            .get("retry-after-ms")
            .and_then(|v| v.to_str().ok())
            .and_then(numeric)
            .or_else(|| {
                f.headers
                    .get("retry-after")
                    .and_then(|v| v.to_str().ok())
                    .and_then(|s| {
                        numeric(s).map(|n| n * 1000.0).or_else(|| {
                            httpdate::parse_http_date(s).ok().map(|d| {
                                d.duration_since(UNIX_EPOCH).unwrap_or_default().as_millis() as f64
                                    - now() as f64
                            })
                        })
                    })
            })
            .unwrap_or(0.0)
            .clamp(0.0, 900000.0)
    } else {
        0.0
    };
    base.max(hint).ceil() as u64
}
