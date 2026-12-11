use super::Result;
use base64::{engine::general_purpose::STANDARD, Engine};
use rusqlite::{params, Connection};
use serde_json::{json, Value};

// The exclusive native owner holds its connection mutex across watermark and
// page reads. Writers (including archive moves and synthetic Jobs) use that same
// owner, so each page observes committed facts in either lane, never half a move.
pub(crate) fn page(
    db: &Connection,
    session: &str,
    after: Option<u64>,
    through: Option<u64>,
    fragment: Option<(u64, u64)>,
) -> Result<Value> {
    let exists: bool = db
        .query_row(
            "SELECT EXISTS(SELECT 1 FROM sessions WHERE id=?)",
            [session],
            |row| row.get(0),
        )
        .map_err(|_| "STORAGE_FAILED")?;
    if !exists {
        return Err("NOT_FOUND");
    }
    let watermark = match through {
        Some(through) => db.query_row(
            "SELECT MAX(seq) FROM (
                SELECT MAX(seq) AS seq FROM admission_events
                WHERE session=?1 AND seq<=?2
                UNION ALL
                SELECT MAX(seq) AS seq FROM inbox_events
                WHERE session=?1 AND kind!='session.usage.recorded' AND seq<=?2
            )",
            params![session, through],
            |row| row.get::<_, Option<u64>>(0),
        ),
        None => db.query_row(
            "SELECT MAX(seq) FROM (
                SELECT MAX(seq) AS seq FROM admission_events WHERE session=?1
                UNION ALL
                SELECT MAX(seq) AS seq FROM inbox_events
                WHERE session=?1 AND kind!='session.usage.recorded'
            )",
            [session],
            |row| row.get::<_, Option<u64>>(0),
        ),
    }
    .map_err(|_| "STORAGE_FAILED")?;
    if let Some((seq, offset)) = fragment {
        if after.is_some_and(|after| seq <= after) || watermark.is_none_or(|through| seq > through)
        {
            return Err("INVALID_REQUEST");
        }
        let (bytes,total): (Vec<u8>,u64) = db.query_row(
            "SELECT substr(CAST(event AS BLOB),?3+1,196608),length(CAST(event AS BLOB)) FROM (SELECT event FROM admission_events WHERE session=?1 AND seq=?2 UNION ALL SELECT event FROM inbox_events WHERE session=?1 AND seq=?2 AND kind!='session.usage.recorded')",
            params![session,seq,offset], |row| Ok((row.get(0)?,row.get(1)?)),
        ).map_err(|_| "STORAGE_FAILED")?;
        return fragment_page(watermark, seq, offset, bytes, total);
    }
    let mut statement = db.prepare("SELECT seq,substr(CAST(event AS BLOB),1,196608),length(CAST(event AS BLOB)) FROM admission_events WHERE session=?1 AND seq>COALESCE(?2,-1) AND seq<=?3 UNION ALL SELECT seq,substr(CAST(event AS BLOB),1,196608),length(CAST(event AS BLOB)) FROM inbox_events WHERE session=?1 AND kind!='session.usage.recorded' AND seq>COALESCE(?2,-1) AND seq<=?3 ORDER BY seq LIMIT 33")
        .map_err(|_| "STORAGE_FAILED")?;
    let rows = statement
        .query_map(params![session, after, watermark], |row| {
            Ok((
                row.get::<_, u64>(0)?,
                row.get::<_, Vec<u8>>(1)?,
                row.get::<_, u64>(2)?,
            ))
        })
        .map_err(|_| "STORAGE_FAILED")?;
    let mut events = Vec::new();
    let mut bytes = 0;
    let mut cursor = after;
    let mut more = false;
    for row in rows {
        let (seq, raw, total) = row.map_err(|_| "STORAGE_FAILED")?;
        if seq > 9_007_199_254_740_991 || cursor.is_some_and(|cursor| seq <= cursor) {
            return Err("STORAGE_FAILED");
        }
        if total > raw.len() as u64 {
            if events.is_empty() {
                return fragment_page(watermark, seq, 0, raw, total);
            }
            more = true;
            break;
        }
        let encoded = STANDARD.encode(raw);
        if events.len() == 32 || !events.is_empty() && bytes + encoded.len() + 64 > 1_572_864 {
            more = true;
            break;
        }
        bytes += encoded.len() + 64;
        cursor = Some(seq);
        events.push(json!({"seq":seq,"body":encoded}));
    }
    Ok(json!({"events":events,"watermark":watermark,"cursor":cursor,"more":more}))
}

fn fragment_page(
    watermark: Option<u64>,
    seq: u64,
    offset: u64,
    bytes: Vec<u8>,
    total: u64,
) -> Result<Value> {
    if bytes.is_empty() || offset >= total || offset + bytes.len() as u64 > total {
        return Err("STORAGE_FAILED");
    }
    let next = offset + bytes.len() as u64;
    Ok(json!({"events":[],"watermark":watermark,"more":true,
        "fragment":{"seq":seq,"start":offset,"offset":next,"last":next==total,"body":STANDARD.encode(bytes)}}))
}

pub(crate) fn latest(db: &Connection, session: &str) -> Result<Option<u64>> {
    let (current, archived) = db.query_row(
        "SELECT (SELECT MAX(seq) FROM admission_events WHERE session=?1),(SELECT MAX(seq) FROM inbox_events WHERE session=?1)",
        [session], |row| Ok((row.get::<_,Option<u64>>(0)?,row.get::<_,Option<u64>>(1)?)),
    ).map_err(|_| "STORAGE_FAILED")?;
    Ok(current.into_iter().chain(archived).max())
}

pub(crate) fn stored(db: &Connection, session: &str, seq: u64) -> Result<Option<Value>> {
    let mut statement = db.prepare("SELECT event FROM admission_events WHERE session=?1 AND seq=?2 UNION ALL SELECT event FROM inbox_events WHERE session=?1 AND seq=?2")
        .map_err(|_| "STORAGE_FAILED")?;
    let mut rows = statement
        .query(params![session, seq])
        .map_err(|_| "STORAGE_FAILED")?;
    let value = rows
        .next()
        .map_err(|_| "STORAGE_FAILED")?
        .map(|row| row.get::<_, String>(0))
        .transpose()
        .map_err(|_| "STORAGE_FAILED")?;
    if rows.next().map_err(|_| "STORAGE_FAILED")?.is_some() {
        return Err("STORAGE_FAILED");
    }
    value
        .map(|raw| serde_json::from_str(&raw).map_err(|_| "STORAGE_FAILED"))
        .transpose()
}
