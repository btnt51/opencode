use serde_json::Value;

/// JSON strings retain UTF-16 code units, including ECMAScript lone surrogates.
#[derive(Clone, Debug, PartialEq)]
pub(crate) enum Json {
    Null,
    Bool(bool),
    Number(f64),
    String(Vec<u16>),
    Array(Vec<Json>),
    Object(Vec<(Vec<u16>, Json)>),
}
impl Json {
    pub fn string(value: &str) -> Self {
        Self::String(value.encode_utf16().collect())
    }
    pub fn object() -> Self {
        Self::Object(Vec::new())
    }
    pub fn get(&self, key: &str) -> Option<&Self> {
        let Self::Object(fields) = self else {
            return None;
        };
        fields
            .iter()
            .find(|(name, _)| name.iter().copied().eq(key.encode_utf16()))
            .map(|(_, value)| value)
    }
    pub fn set(&mut self, key: &str, value: Self) {
        if let Self::Object(fields) = self {
            if let Some((_, field)) = fields
                .iter_mut()
                .find(|(name, _)| name.iter().copied().eq(key.encode_utf16()))
            {
                *field = value;
                return;
            }
            fields.push((key.encode_utf16().collect(), value));
        }
    }
    pub fn remove(&mut self, key: &str) {
        if let Self::Object(fields) = self {
            fields.retain(|(name, _)| !name.iter().copied().eq(key.encode_utf16()));
        }
    }
    pub fn text(&self) -> Option<String> {
        let Self::String(units) = self else {
            return None;
        };
        String::from_utf16(units).ok()
    }
    pub fn is(&self, text: &str) -> bool {
        matches!(self,Self::String(units) if units.iter().copied().eq(text.encode_utf16()))
    }
    pub fn integer(&self) -> Option<u64> {
        match self {
            Self::Number(value)
                if *value >= 0.0 && value.fract() == 0.0 && *value <= 9007199254740991.0 =>
            {
                Some(*value as u64)
            }
            _ => None,
        }
    }
    pub fn identifier(&self) -> bool {
        matches!(self,Self::String(units) if !units.is_empty())
            || matches!(self,Self::Number(value) if value.fract() == 0.0 && value.abs() <= 9007199254740991.0)
    }
    pub fn from_value(value: &Value) -> Self {
        match value {
            Value::Null => Self::Null,
            Value::Bool(value) => Self::Bool(*value),
            Value::Number(value) => Self::Number(value.as_f64().unwrap()),
            Value::String(value) => Self::string(value),
            Value::Array(values) => Self::Array(values.iter().map(Self::from_value).collect()),
            Value::Object(fields) => Self::Object(
                fields
                    .iter()
                    .map(|(key, value)| (key.encode_utf16().collect(), Self::from_value(value)))
                    .collect(),
            ),
        }
    }
    pub fn value(&self) -> Result<Value, &'static str> {
        serde_json::from_str(&self.compact()).map_err(|_| "INVALID_REQUEST")
    }
    pub fn compact(&self) -> String {
        self.serialize(None, 0, false)
    }
    pub fn canonical(&self) -> String {
        self.serialize(None, 0, true)
    }
    pub fn pretty(&self) -> String {
        self.serialize(Some(2), 0, false)
    }
    /// Normalize only a transient provider copy; durable JSON keeps its code units.
    pub fn well_formed(self) -> Self {
        match self {
            Self::String(units) => Self::String(well_formed_units(units)),
            Self::Array(values) => Self::Array(values.into_iter().map(Self::well_formed).collect()),
            Self::Object(mut fields) => {
                fields.sort_by_key(|(key, _)| index(key).map_or((1, 0), |index| (0, index)));
                let mut normalized: Vec<(Vec<u16>, Self)> = Vec::with_capacity(fields.len());
                for (key, value) in fields {
                    let key = well_formed_units(key);
                    let value = value.well_formed();
                    if let Some((_, prior)) = normalized.iter_mut().find(|(name, _)| *name == key) {
                        *prior = value;
                        continue;
                    }
                    normalized.push((key, value));
                }
                Self::Object(normalized)
            }
            value => value,
        }
    }
    fn serialize(&self, indent: Option<usize>, depth: usize, canonical: bool) -> String {
        match self {
            Self::Null => "null".into(),
            Self::Bool(value) => value.to_string(),
            Self::Number(value) => {
                if *value == 0.0 {
                    "0".into()
                } else {
                    ryu_js::Buffer::new().format(*value).into()
                }
            }
            Self::String(units) => quote(units),
            Self::Array(values) => container(
                "[",
                "]",
                values
                    .iter()
                    .map(|value| value.serialize(indent, depth + 1, canonical))
                    .collect(),
                indent,
                depth,
            ),
            Self::Object(fields) => {
                let mut fields = fields.iter().collect::<Vec<_>>();
                if canonical {
                    fields.sort_by(|left, right| left.0.cmp(&right.0));
                } else {
                    fields.sort_by_key(|(key, _)| index(key).map_or((1, 0), |index| (0, index)));
                }
                container(
                    "{",
                    "}",
                    fields
                        .iter()
                        .map(|(key, value)| {
                            format!(
                                "{}:{}{}",
                                quote(key),
                                if indent.is_some() { " " } else { "" },
                                value.serialize(indent, depth + 1, canonical)
                            )
                        })
                        .collect(),
                    indent,
                    depth,
                )
            }
        }
    }
}
fn well_formed_units(units: Vec<u16>) -> Vec<u16> {
    String::from_utf16_lossy(&units).encode_utf16().collect()
}
fn index(key: &[u16]) -> Option<u32> {
    let text = String::from_utf16(key).ok()?;
    text.parse::<u32>()
        .ok()
        .filter(|index| *index != u32::MAX && index.to_string() == text)
}
fn container(
    open: &str,
    close: &str,
    values: Vec<String>,
    indent: Option<usize>,
    depth: usize,
) -> String {
    if values.is_empty() {
        return format!("{open}{close}");
    }
    match indent {
        None => format!("{}{}{}", open, values.join(","), close),
        Some(indent) => format!(
            "{}\n{}{}\n{}{}",
            open,
            " ".repeat((depth + 1) * indent),
            values.join(&format!(",\n{}", " ".repeat((depth + 1) * indent))),
            " ".repeat(depth * indent),
            close
        ),
    }
}
fn quote(units: &[u16]) -> String {
    let mut output = String::from("\"");
    let mut units = units.iter().copied().peekable();
    while let Some(unit) = units.next() {
        match unit {
            0x22 => output.push_str("\\\""),
            0x5c => output.push_str("\\\\"),
            8 => output.push_str("\\b"),
            9 => output.push_str("\\t"),
            10 => output.push_str("\\n"),
            12 => output.push_str("\\f"),
            13 => output.push_str("\\r"),
            0..=0x1f => output.push_str(&format!("\\u{unit:04x}")),
            0xd800..=0xdbff
                if units
                    .peek()
                    .is_some_and(|next| (0xdc00..=0xdfff).contains(next)) =>
            {
                let next = units.next().unwrap();
                output.push(
                    char::from_u32(
                        0x10000 + ((unit as u32 - 0xd800) << 10) + (next as u32 - 0xdc00),
                    )
                    .unwrap(),
                );
            }
            0xd800..=0xdfff => output.push_str(&format!("\\u{unit:04x}")),
            _ => output.push(char::from_u32(unit as u32).unwrap()),
        }
    }
    output.push('"');
    output
}
pub(crate) fn parse(bytes: &[u8]) -> Result<Json, &'static str> {
    let text = std::str::from_utf8(bytes).map_err(|_| "INVALID_REQUEST")?;
    let mut parser = Parser { text, offset: 0 };
    let value = parser.json()?;
    parser.whitespace();
    if parser.offset != text.len() {
        return Err("INVALID_REQUEST");
    }
    Ok(value)
}
struct Parser<'a> {
    text: &'a str,
    offset: usize,
}
impl Parser<'_> {
    fn whitespace(&mut self) {
        while self.peek().is_some_and(|byte| b" \n\r\t".contains(&byte)) {
            self.offset += 1;
        }
    }
    fn peek(&self) -> Option<u8> {
        self.text.as_bytes().get(self.offset).copied()
    }
    fn take(&mut self, byte: u8) -> Result<(), &'static str> {
        if self.peek() != Some(byte) {
            return Err("INVALID_REQUEST");
        }
        self.offset += 1;
        Ok(())
    }
    fn json(&mut self) -> Result<Json, &'static str> {
        self.whitespace();
        match self.peek() {
            Some(b'n') => {
                self.literal("null")?;
                Ok(Json::Null)
            }
            Some(b't') => {
                self.literal("true")?;
                Ok(Json::Bool(true))
            }
            Some(b'f') => {
                self.literal("false")?;
                Ok(Json::Bool(false))
            }
            Some(b'"') => self.string().map(Json::String),
            Some(b'[') => {
                self.offset += 1;
                self.whitespace();
                let mut values = Vec::new();
                if self.peek() == Some(b']') {
                    self.offset += 1;
                    return Ok(Json::Array(values));
                }
                loop {
                    values.push(self.json()?);
                    self.whitespace();
                    if self.peek() == Some(b']') {
                        self.offset += 1;
                        break;
                    }
                    self.take(b',')?;
                }
                Ok(Json::Array(values))
            }
            Some(b'{') => {
                self.offset += 1;
                self.whitespace();
                let mut fields: Vec<(Vec<u16>, Json)> = Vec::new();
                if self.peek() == Some(b'}') {
                    self.offset += 1;
                    return Ok(Json::Object(fields));
                }
                loop {
                    self.whitespace();
                    let key = self.string()?;
                    self.whitespace();
                    self.take(b':')?;
                    let value = self.json()?;
                    if let Some((_, prior)) = fields.iter_mut().find(|(name, _)| *name == key) {
                        *prior = value;
                    } else {
                        fields.push((key, value));
                    }
                    self.whitespace();
                    if self.peek() == Some(b'}') {
                        self.offset += 1;
                        break;
                    }
                    self.take(b',')?;
                }
                Ok(Json::Object(fields))
            }
            Some(b'-' | b'0'..=b'9') => self.number(),
            _ => Err("INVALID_REQUEST"),
        }
    }
    fn literal(&mut self, literal: &str) -> Result<(), &'static str> {
        if !self.text[self.offset..].starts_with(literal) {
            return Err("INVALID_REQUEST");
        }
        self.offset += literal.len();
        Ok(())
    }
    fn string(&mut self) -> Result<Vec<u16>, &'static str> {
        self.take(b'"')?;
        let mut units = Vec::new();
        loop {
            match self.peek().ok_or("INVALID_REQUEST")? {
                b'"' => {
                    self.offset += 1;
                    return Ok(units);
                }
                0..=31 => return Err("INVALID_REQUEST"),
                b'\\' => {
                    self.offset += 1;
                    let escaped = self.peek().ok_or("INVALID_REQUEST")?;
                    self.offset += 1;
                    units.push(match escaped {
                        b'"' => 34,
                        b'\\' => 92,
                        b'/' => 47,
                        b'b' => 8,
                        b'f' => 12,
                        b'n' => 10,
                        b'r' => 13,
                        b't' => 9,
                        b'u' => {
                            let hex = self
                                .text
                                .as_bytes()
                                .get(self.offset..self.offset + 4)
                                .ok_or("INVALID_REQUEST")?;
                            if !hex.iter().all(u8::is_ascii_hexdigit) {
                                return Err("INVALID_REQUEST");
                            }
                            self.offset += 4;
                            u16::from_str_radix(std::str::from_utf8(hex).unwrap(), 16)
                                .map_err(|_| "INVALID_REQUEST")?
                        }
                        _ => return Err("INVALID_REQUEST"),
                    });
                }
                _ => {
                    let character = self.text[self.offset..]
                        .chars()
                        .next()
                        .ok_or("INVALID_REQUEST")?;
                    let mut buffer = [0; 2];
                    units.extend_from_slice(character.encode_utf16(&mut buffer));
                    self.offset += character.len_utf8();
                }
            }
        }
    }
    fn number(&mut self) -> Result<Json, &'static str> {
        let start = self.offset;
        if self.peek() == Some(b'-') {
            self.offset += 1;
        }
        match self.peek() {
            Some(b'0') => self.offset += 1,
            Some(b'1'..=b'9') => {
                while self.peek().is_some_and(|byte| byte.is_ascii_digit()) {
                    self.offset += 1;
                }
            }
            _ => return Err("INVALID_REQUEST"),
        }
        if self.peek() == Some(b'.') {
            self.offset += 1;
            self.digits()?;
        }
        if matches!(self.peek(), Some(b'e' | b'E')) {
            self.offset += 1;
            if matches!(self.peek(), Some(b'+' | b'-')) {
                self.offset += 1;
            }
            self.digits()?;
        }
        let number = self.text[start..self.offset]
            .parse::<f64>()
            .map_err(|_| "INVALID_REQUEST")?;
        if !number.is_finite() {
            return Err("INVALID_REQUEST");
        }
        Ok(Json::Number(number))
    }
    fn digits(&mut self) -> Result<(), &'static str> {
        let start = self.offset;
        while self.peek().is_some_and(|byte| byte.is_ascii_digit()) {
            self.offset += 1;
        }
        if self.offset == start {
            return Err("INVALID_REQUEST");
        }
        Ok(())
    }
}
