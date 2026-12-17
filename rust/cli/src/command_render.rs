//! Static command template semantics from the configured and built-in commands.
use regex::{Captures, Regex};
use std::sync::LazyLock;

pub(crate) fn trim(text: &str) -> &str {
    text.trim_matches(|character| {
        matches!(character,
        '\u{0009}'..='\u{000d}' | ' ' | '\u{00a0}' | '\u{1680}' |
        '\u{2000}'..='\u{200a}' | '\u{2028}' | '\u{2029}' | '\u{202f}' |
        '\u{205f}' | '\u{3000}' | '\u{feff}')
    })
}

static ARGUMENTS: LazyLock<Regex> = LazyLock::new(|| {
    let space = r"\x09-\x0D\x20\xA0\x{1680}\x{2000}-\x{200A}\x{2028}\x{2029}\x{202F}\x{205F}\x{3000}\x{FEFF}";
    Regex::new(&format!(
        r#"(?:\[[Ii][Mm][Aa][Gg][Ee][{space}]+[0-9]+\]|"[^"]*"|'[^']*'|[^{space}"']+)"#
    ))
    .expect("static argument pattern")
});
static POSITION: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"\$([1-9][0-9]*)").expect("static position pattern"));
static REPLACE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"\$(?:ARGUMENTS|([1-9][0-9]*))").expect("static replacement pattern")
});
static SHELL: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"!`([^`]+)`").expect("static shell pattern"));

pub(crate) fn render(template: &str, input: &str) -> Option<String> {
    let text = arguments(template, input);
    (!SHELL.is_match(&text)).then_some(text)
}
pub(crate) fn shells(template: &str) -> Vec<(std::ops::Range<usize>, &str)> {
    SHELL
        .captures_iter(template)
        .map(|capture| {
            (
                capture.get(0).unwrap().range(),
                capture.get(1).unwrap().as_str(),
            )
        })
        .collect()
}
pub(crate) fn arguments(template: &str, input: &str) -> String {
    let args = ARGUMENTS
        .find_iter(input)
        .map(|argument| {
            let argument = argument.as_str();
            let argument = argument.strip_prefix(['\'', '"']).unwrap_or(argument);
            argument.strip_suffix(['\'', '"']).unwrap_or(argument)
        })
        .collect::<Vec<_>>();
    let last = POSITION
        .captures_iter(template)
        .map(|capture| capture[1].parse::<usize>().unwrap_or(usize::MAX))
        .max()
        .unwrap_or(0);
    let text = REPLACE.replace_all(template, |capture: &Captures<'_>| {
        if &capture[0] == "$ARGUMENTS" {
            return input.to_owned();
        }
        let position = capture[1].parse::<usize>().unwrap_or(usize::MAX);
        let index = position - 1;
        let Some(argument) = args.get(index) else {
            return String::new();
        };
        if position == last {
            return args[index..].join(" ");
        }
        (*argument).to_owned()
    });
    let text = if last == 0 && !template.contains("$ARGUMENTS") && !trim(input).is_empty() {
        format!("{text}\n\n{input}")
    } else {
        text.into_owned()
    };
    trim(&text).to_owned()
}

pub(crate) fn builtin(template: &str, input: &str, directory: &str) -> String {
    let template = template.replacen("${path}", directory, 1);
    let input = trim(input);
    if template.contains("$ARGUMENTS") {
        return template.replace("$ARGUMENTS", input);
    }
    if input.is_empty() {
        return template;
    }
    format!("{template}\n\n{input}")
}
