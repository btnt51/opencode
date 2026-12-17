//! Private credential persistence; never dispatched through public Agent operations.
use super::{Connection, Result};
use rusqlite::{params, OptionalExtension};
use serde_json::{json, Value};

fn secure(db: &Connection) -> Result<()> {
    #[cfg(target_os = "linux")]
    {
        use std::os::unix::fs::MetadataExt;
        let named = std::path::Path::new(db.path().ok_or("STORAGE_FAILED")?);
        let metadata = std::fs::symlink_metadata(named).map_err(|_| "STORAGE_FAILED")?;
        if !metadata.is_file() || metadata.file_type().is_symlink() {
            return Err("STORAGE_FAILED");
        }
        let main = std::fs::canonicalize(named).map_err(|_| "STORAGE_FAILED")?;
        let current = std::fs::symlink_metadata(&main).map_err(|_| "STORAGE_FAILED")?;
        if metadata.dev() != current.dev() || metadata.ino() != current.ino() {
            return Err("STORAGE_FAILED");
        }
        let mode: String = db
            .pragma_query_value(None, "journal_mode", |row| row.get(0))
            .map_err(|_| "STORAGE_FAILED")?;
        let suffixes: &[&str] = if mode.eq_ignore_ascii_case("wal") {
            &["-wal", "-shm"]
        } else if ["delete", "truncate", "persist"]
            .iter()
            .any(|value| mode.eq_ignore_ascii_case(value))
        {
            &["-journal"]
        } else {
            &[]
        };
        let mut files = vec![(main.clone(), metadata)];
        for suffix in suffixes {
            let mut path = main.as_os_str().to_owned();
            path.push(suffix);
            let path = std::path::PathBuf::from(path);
            match std::fs::symlink_metadata(&path) {
                Ok(metadata) if metadata.is_file() && !metadata.file_type().is_symlink() => {
                    files.push((path, metadata))
                }
                Ok(_) => return Err("STORAGE_FAILED"),
                Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
                Err(_) => return Err("STORAGE_FAILED"),
            }
        }
        let mut descriptors = vec![None; files.len()];
        // The caller holds the native Connection mutex. SQLite's descriptors
        // remain alive while we inspect and fchmod them; opening/closing another
        // descriptor of these inodes could release SQLite's POSIX locks.
        for entry in std::fs::read_dir("/proc/self/fd").map_err(|_| "STORAGE_FAILED")? {
            let entry = entry.map_err(|_| "STORAGE_FAILED")?;
            let Some(fd) = entry
                .file_name()
                .to_str()
                .and_then(|name| name.parse::<libc::c_int>().ok())
            else {
                continue;
            };
            let Ok(target) = std::fs::read_link(entry.path()) else {
                continue;
            };
            let Some(index) = files.iter().position(|(path, _)| *path == target) else {
                continue;
            };
            let mut stat = std::mem::MaybeUninit::<libc::stat>::uninit();
            // SAFETY: fd is borrowed, not owned; fstat initializes stat on success.
            if unsafe { libc::fstat(fd, stat.as_mut_ptr()) } != 0 {
                continue;
            }
            // SAFETY: the successful fstat above initialized this value.
            let stat = unsafe { stat.assume_init() };
            let flags = unsafe { libc::fcntl(fd, libc::F_GETFL) };
            let expected = &files[index].1;
            if flags < 0
                || flags & libc::O_ACCMODE != libc::O_RDWR
                || stat.st_mode & libc::S_IFMT != libc::S_IFREG
                || stat.st_dev != expected.dev()
                || stat.st_ino != expected.ino()
                || stat.st_uid != unsafe { libc::geteuid() }
            {
                continue;
            }
            descriptors[index] = Some(fd);
        }
        // Validate every named SQLite file before changing any mode. Unopened
        // lookalikes, symlinks and replaced paths never receive chmod.
        if descriptors.iter().any(Option::is_none) {
            return Err("STORAGE_FAILED");
        }
        for ((path, expected), fd) in files.iter().zip(&descriptors) {
            let current = std::fs::symlink_metadata(path).map_err(|_| "STORAGE_FAILED")?;
            if !current.is_file()
                || current.file_type().is_symlink()
                || current.dev() != expected.dev()
                || current.ino() != expected.ino()
            {
                return Err("STORAGE_FAILED");
            }
            let fd = fd.ok_or("STORAGE_FAILED")?;
            // SAFETY: use SQLite's existing borrowed descriptor without closing it.
            if unsafe { libc::fchmod(fd, 0o600) } != 0 {
                return Err("STORAGE_FAILED");
            }
        }
        Ok(())
    }
    #[cfg(not(target_os = "linux"))]
    {
        let _ = db;
        Err("STORAGE_FAILED")
    }
}

pub(super) fn initialize(db: &Connection) -> Result<()> {
    db.execute_batch("CREATE TABLE IF NOT EXISTS native_credentials(scope TEXT NOT NULL,id TEXT NOT NULL,integration TEXT NOT NULL,label TEXT NOT NULL,value TEXT NOT NULL,active INTEGER NOT NULL,created INTEGER NOT NULL,PRIMARY KEY(scope,id)); CREATE TABLE IF NOT EXISTS native_mcp_credentials(integration TEXT PRIMARY KEY,record TEXT NOT NULL);").map_err(|_| "STORAGE_FAILED")
}
// MCP records are deliberately separate from every JS instance's credential scope.
pub(super) fn mcp_get(db: &Connection, integration: &str) -> Result<Option<Value>> {
    let raw: Option<String> = db
        .query_row(
            "SELECT record FROM native_mcp_credentials WHERE integration=?",
            [integration],
            |row| row.get(0),
        )
        .optional()
        .map_err(|_| "STORAGE_FAILED")?;
    raw.map(|raw| serde_json::from_str(&raw).map_err(|_| "STORAGE_FAILED"))
        .transpose()
}
pub(super) fn mcp_set(db: &Connection, integration: &str, record: &Value) -> Result<()> {
    secure(db)?;
    db.execute("INSERT INTO native_mcp_credentials VALUES (?,?) ON CONFLICT(integration) DO UPDATE SET record=excluded.record",params![integration,record.to_string()]).map_err(|_| "STORAGE_FAILED")?;
    Ok(())
}
pub(super) fn mcp_remove(db: &Connection, integration: &str, credential: &str) -> Result<bool> {
    let existing = mcp_get(db, integration)?;
    if existing
        .as_ref()
        .is_none_or(|record| record["credential"]["id"] != credential)
    {
        return Ok(false);
    }
    secure(db)?;
    db.execute("DELETE FROM native_mcp_credentials WHERE integration=?1 AND json_extract(record,'$.credential.id')=?2",params![integration,credential]).map(|count| count == 1).map_err(|_| "STORAGE_FAILED")
}
pub(super) fn call(db: &Connection, frame: &Value, scope: &str) -> Value {
    match dispatch(db, frame, scope) {
        Ok(result) => {
            json!({"bridge":"m1c","kind":"reply","callID":frame["callID"],"ok":true,"result":result})
        }
        Err(code) => {
            json!({"bridge":"m1c","kind":"reply","callID":frame["callID"],"ok":false,"error":{"code":code,"message":code}})
        }
    }
}
fn rows(
    db: &Connection,
    scope: &str,
    integration: Option<&str>,
    id: Option<&str>,
) -> Result<Vec<Value>> {
    let mut statement = db.prepare("SELECT id,integration,label,value FROM native_credentials WHERE scope=?1 AND (?2 IS NULL OR integration=?2) AND (?3 IS NULL OR id=?3) ORDER BY active,created,id").map_err(|_| "STORAGE_FAILED")?;
    let values = statement
        .query_map(params![scope, integration, id], |row| {
            Ok((
                row.get::<_, String>(0)?,
                row.get::<_, String>(1)?,
                row.get::<_, String>(2)?,
                row.get::<_, String>(3)?,
            ))
        })
        .map_err(|_| "STORAGE_FAILED")?;
    values
        .map(|row| {
            let (id, integration, label, value) = row.map_err(|_| "STORAGE_FAILED")?;
            let value: Value = serde_json::from_str(&value).map_err(|_| "STORAGE_FAILED")?;
            Ok(json!({"id":id,"integrationID":integration,"label":label,"value":value}))
        })
        .collect()
}
fn text<'a>(input: &'a Value, key: &str) -> Result<&'a str> {
    input[key].as_str().ok_or("INVALID_REQUEST")
}
fn valid(value: &Value) -> bool {
    match value["type"].as_str() {
        Some("key") => value["key"].is_string(),
        Some("oauth") => {
            ["methodID", "access", "refresh"]
                .iter()
                .all(|key| value[*key].is_string())
                && value["expires"].as_u64().is_some()
        }
        _ => false,
    }
}
fn dispatch(db: &Connection, frame: &Value, scope: &str) -> Result<Value> {
    let input = &frame["input"];
    let method = frame["method"].as_str().ok_or("INVALID_REQUEST")?;
    if method == "credential.all" {
        return Ok(json!(rows(db, scope, None, None)?));
    }
    if method == "credential.list" {
        return Ok(json!(rows(
            db,
            scope,
            Some(text(input, "integrationID")?),
            None
        )?));
    }
    let id = text(input, "id")?;
    if method == "credential.get" {
        return Ok(rows(db, scope, None, Some(id))?
            .into_iter()
            .next()
            .unwrap_or(Value::Null));
    }
    db.execute_batch("SAVEPOINT credential_change;")
        .map_err(|_| "STORAGE_FAILED")?;
    let result = (|| {
        let current = rows(db, scope, None, Some(id))?.into_iter().next();
        match method {
            "credential.create" => {
                let integration = text(input, "integrationID")?;
                let label = text(input, "label")?;
                if !valid(&input["value"]) {
                    return Err("INVALID_REQUEST");
                }
                secure(db)?;
                db.execute(
                    "UPDATE native_credentials SET active=0 WHERE scope=? AND integration=?",
                    params![scope, integration],
                )
                .map_err(|_| "STORAGE_FAILED")?;
                db.execute(
                    "INSERT INTO native_credentials VALUES (?,?,?,?,?,1,?)",
                    params![
                        scope,
                        id,
                        integration,
                        label,
                        input["value"].to_string(),
                        super::retry::now()
                    ],
                )
                .map_err(|_| "STORAGE_FAILED")?;
                Ok(
                    json!({"id":id,"integrationID":integration,"label":label,"value":input["value"]}),
                )
            }
            "credential.update" => {
                let Some(current) = current else {
                    return Ok(Value::Null);
                };
                let updates = &input["updates"];
                if updates.get("value").is_some_and(|value| !valid(value))
                    || updates.get("label").is_some_and(|label| !label.is_string())
                {
                    return Err("INVALID_REQUEST");
                }
                secure(db)?;
                db.execute(
                    "UPDATE native_credentials SET label=?1,value=?2 WHERE scope=?3 AND id=?4",
                    params![
                        updates
                            .get("label")
                            .unwrap_or(&current["label"])
                            .as_str()
                            .ok_or("INVALID_REQUEST")?,
                        updates
                            .get("value")
                            .unwrap_or(&current["value"])
                            .to_string(),
                        scope,
                        id
                    ],
                )
                .map_err(|_| "STORAGE_FAILED")?;
                Ok(
                    json!({"integrationID":current["integrationID"],"labelChanged":updates.get("label").is_some_and(|label| label != &current["label"])}),
                )
            }
            "credential.activate" | "credential.remove" => {
                let Some(current) = current else {
                    return Ok(Value::Null);
                };
                secure(db)?;
                let integration = current["integrationID"].as_str().ok_or("STORAGE_FAILED")?;
                let active: Option<String> = db.query_row("SELECT id FROM native_credentials WHERE scope=? AND integration=? ORDER BY active DESC,created DESC,id DESC LIMIT 1",params![scope,integration],|row| row.get(0)).optional().map_err(|_| "STORAGE_FAILED")?;
                let switched = active.as_deref() != Some(id);
                if method == "credential.activate" {
                    if switched {
                        db.execute("UPDATE native_credentials SET active=(id=?3) WHERE scope=?1 AND integration=?2",params![scope,integration,id]).map_err(|_| "STORAGE_FAILED")?;
                    }
                    return Ok(
                        json!({"integrationID":integration,"switched":switched,"credentialID":id}),
                    );
                }
                db.execute(
                    "DELETE FROM native_credentials WHERE scope=? AND id=?",
                    params![scope, id],
                )
                .map_err(|_| "STORAGE_FAILED")?;
                let replacement: Option<String> = db.query_row("SELECT id FROM native_credentials WHERE scope=? AND integration=? ORDER BY created DESC,id DESC LIMIT 1",params![scope,integration],|row| row.get(0)).optional().map_err(|_| "STORAGE_FAILED")?;
                if !switched {
                    db.execute("UPDATE native_credentials SET active=(id=?3) WHERE scope=?1 AND integration=?2",params![scope,integration,replacement]).map_err(|_| "STORAGE_FAILED")?;
                }
                Ok(
                    json!({"integrationID":integration,"switched":!switched,"credentialID":replacement}),
                )
            }
            _ => Err("INVALID_REQUEST"),
        }
    })();
    match result {
        Ok(result) => {
            db.execute_batch("RELEASE credential_change;")
                .map_err(|_| "STORAGE_FAILED")?;
            Ok(result)
        }
        Err(code) => {
            let _ = db.execute_batch("ROLLBACK TO credential_change; RELEASE credential_change;");
            Err(code)
        }
    }
}
