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
    let key = input
        .get("key")
        .and_then(Value::as_str)
        .ok_or("INVALID_REQUEST")?;
    match frame["method"].as_str() {
        Some("storage.get") => {
            let value: Option<String> = db
                .query_row(
                    "SELECT value FROM plugin_storage WHERE plugin_id=? AND key=?",
                    params![plugin, key],
                    |row| row.get(0),
                )
                .optional()
                .map_err(|_| "STORAGE_FAILED")?;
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
