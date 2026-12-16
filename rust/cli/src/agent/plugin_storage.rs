use super::*;

pub(super) fn initialize(db: &Connection) -> Result<()> {
    db.execute_batch("CREATE TABLE IF NOT EXISTS plugin_storage(plugin_id TEXT NOT NULL,key TEXT NOT NULL,value TEXT NOT NULL,PRIMARY KEY(plugin_id,key));")
        .map_err(|_| "STORAGE_FAILED")
}

pub(super) fn call(db: &Connection, frame: &Value) -> Value {
    match dispatch(db, frame) {
        Ok(result) => {
            json!({"bridge":"m1c","kind":"reply","callID":frame["callID"],"ok":true,"result":result})
        }
        Err(code) => {
            json!({"bridge":"m1c","kind":"reply","callID":frame["callID"],"ok":false,"error":{"code":code,"message":code}})
        }
    }
}

fn dispatch(db: &Connection, frame: &Value) -> Result<Value> {
    let input = frame["input"].as_object().ok_or("INVALID_REQUEST")?;
    let plugin = input
        .get("pluginID")
        .and_then(Value::as_str)
        .filter(|id| !id.is_empty())
        .ok_or("INVALID_REQUEST")?;
    if frame["method"] == "storage.scan" {
        return scan(db, plugin, input);
    }
    let key = input
        .get("key")
        .and_then(Value::as_str)
        .ok_or("INVALID_REQUEST")?;
    match frame["method"].as_str() {
        Some("storage.get") => {
            let value = get(db, plugin, key)?;
            match value {
                Some(value) => Ok(
                    json!({"present":true,"value":serde_json::from_str::<Value>(&value).map_err(|_| "STORAGE_FAILED")?}),
                ),
                None => Ok(json!({"present":false})),
            }
        }
        Some("storage.set") => {
            let value = input.get("value").ok_or("INVALID_REQUEST")?;
            db.execute("INSERT INTO plugin_storage VALUES (?,?,?) ON CONFLICT(plugin_id,key) DO UPDATE SET value=excluded.value",params![plugin,key,value.to_string()])
                .map_err(|_| "STORAGE_FAILED")?;
            Ok(Value::Null)
        }
        Some("storage.remove") => {
            db.execute(
                "DELETE FROM plugin_storage WHERE plugin_id=? AND key=?",
                params![plugin, key],
            )
            .map_err(|_| "STORAGE_FAILED")?;
            Ok(Value::Null)
        }
        _ => Err("INVALID_REQUEST"),
    }
}

fn scan(db: &Connection, plugin: &str, input: &serde_json::Map<String, Value>) -> Result<Value> {
    let prefix = input
        .get("prefix")
        .and_then(Value::as_str)
        .ok_or("INVALID_REQUEST")?;
    let after = input
        .get("after")
        .map(|value| value.as_str().ok_or("INVALID_REQUEST"))
        .transpose()?;
    // The SDK normalizes JavaScript's NaN/infinities before JSON transport.
    let limit = input
        .get("limit")
        .and_then(Value::as_u64)
        .filter(|limit| (1..=1000).contains(limit))
        .ok_or("INVALID_REQUEST")?;
    let mut statement = db
        .prepare(
            "SELECT key,value FROM plugin_storage WHERE plugin_id=?1
         AND (?2 = '' OR substr(CAST(key AS BLOB),1,length(CAST(?2 AS BLOB)))=CAST(?2 AS BLOB))
         AND (?3 IS NULL OR key > ?3 COLLATE BINARY)
         ORDER BY key COLLATE BINARY LIMIT ?4",
        )
        .map_err(|_| "STORAGE_FAILED")?;
    let rows = statement
        .query_map(params![plugin, prefix, after, limit + 1], |row| {
            Ok((row.get::<_, String>(0)?, row.get::<_, String>(1)?))
        })
        .map_err(|_| "STORAGE_FAILED")?;
    let mut entries = rows
        .map(|row| {
            let (key, value) = row.map_err(|_| "STORAGE_FAILED")?;
            let value: Value = serde_json::from_str(&value).map_err(|_| "STORAGE_FAILED")?;
            Ok(json!({"key":key,"value":value}))
        })
        .collect::<Result<Vec<_>>>()?;
    let more = entries.len() > limit as usize;
    entries.truncate(limit as usize);
    let mut result = json!({"entries":entries});
    if more {
        result["next"] = result["entries"]
            .as_array()
            .and_then(|entries| entries.last())
            .and_then(|entry| entry.get("key"))
            .cloned()
            .ok_or("STORAGE_FAILED")?;
    }
    Ok(result)
}

fn get(db: &Connection, plugin: &str, key: &str) -> Result<Option<String>> {
    let value: Option<String> = db
        .query_row(
            "SELECT value FROM plugin_storage WHERE plugin_id=? AND key=?",
            params![plugin, key],
            |row| row.get(0),
        )
        .optional()
        .map_err(|_| "STORAGE_FAILED")?;
    Ok(value)
}

pub(super) fn goal(db: &Connection, session: &str) -> Result<Value> {
    let Some(value) = get(db, "opencode.goal", &format!("session:{session}"))? else {
        return Ok(Value::Null);
    };
    let value: Value = serde_json::from_str(&value).map_err(|_| "STORAGE_FAILED")?;
    let valid = ["id", "objective", "boot"]
        .iter()
        .all(|key| value[*key].is_string())
        && matches!(
            value["status"].as_str(),
            Some("active" | "paused" | "complete")
        )
        && ["rounds", "maxRounds", "updatedAt"]
            .iter()
            .all(|key| value[*key].is_number())
        && value.get("reason").is_none_or(Value::is_string)
        && value.get("stalls").is_none_or(Value::is_number);
    if !valid {
        return Ok(Value::Null);
    }
    let mut state = serde_json::Map::new();
    for key in [
        "id",
        "objective",
        "status",
        "reason",
        "rounds",
        "maxRounds",
        "stalls",
        "boot",
        "updatedAt",
    ] {
        if let Some(value) = value.get(key) {
            state.insert(key.into(), value.clone());
        }
    }
    Ok(Value::Object(state))
}
