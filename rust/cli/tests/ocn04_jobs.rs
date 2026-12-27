use opencode_rust::job::{JobRuntime, Recovery, StartInput, Status, Work};
use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::env;
use std::fs;
use std::io::Write;
use std::path::{Path, PathBuf};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

const MAX_WAIT: Duration = Duration::from_secs(170);

#[test]
#[ignore]
fn ocn_job_owner() {
    let profile = PathBuf::from(required_env("OPENCODE_OCN_PROFILE"));
    let gate_dir = PathBuf::from(required_env("OPENCODE_OCN_GATE_DIR"));
    let cases = serde_json::from_str::<Value>(&required_env("OPENCODE_OCN_JOB_CASES"))
        .expect("OPENCODE_OCN_JOB_CASES must be valid JSON")
        .as_array()
        .expect("OPENCODE_OCN_JOB_CASES must be a JSON array")
        .iter()
        .map(|case| OwnerCase {
            session_id: case
                .get("session_id")
                .and_then(Value::as_str)
                .expect("job case must contain string session_id")
                .to_string(),
            job_id: case
                .get("job_id")
                .and_then(Value::as_str)
                .expect("job case must contain string job_id")
                .to_string(),
            shell_id: case
                .get("shell_id")
                .and_then(Value::as_str)
                .expect("job case must contain string shell_id")
                .to_string(),
        })
        .collect::<Vec<_>>();
    assert!(profile.is_absolute());
    assert!(gate_dir.is_absolute());
    assert!(cases.len() >= 2);

    let runtime = JobRuntime::open(&profile).expect("open public JobRuntime");
    let tokio = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()
        .expect("build current-thread runtime");

    tokio.block_on(async {
        let deadline = Instant::now() + MAX_WAIT;
        let started_at = unix_ms();
        let mut started = Vec::new();
        let mut background_notifications = BTreeMap::new();
        let mut failure = None;

        for (index, case) in cases.iter().enumerate() {
            let is_background = index + 1 < cases.len();
            let recovery = is_background.then(|| Recovery::Shell {
                session_id: case.session_id.clone(),
                shell_id: case.shell_id.clone(),
                command: format!("ocn04 fixture {}", case.job_id),
            });
            let result_marker = format!("ocn04-output-{}", case.job_id);
            let artifact = gate_dir.join(format!("artifact-{}.txt", case.job_id));
            let release = gate_dir.join(format!("release-{}", case.job_id));
            let work_gate = release.clone();
            let work_artifact = artifact.clone();
            let work_marker = result_marker.clone();
            let work: Work = Box::pin(async move {
                let deadline = Instant::now() + MAX_WAIT;
                while !work_gate.exists() {
                    if Instant::now() >= deadline {
                        return Err("owner work gate timed out".to_string());
                    }
                    tokio::time::sleep(Duration::from_millis(20)).await;
                }
                let mut artifact = fs::OpenOptions::new()
                    .write(true)
                    .create_new(true)
                    .open(work_artifact)
                    .map_err(|error| error.to_string())?;
                artifact
                    .write_all(work_marker.as_bytes())
                    .map_err(|error| error.to_string())?;
                Ok(work_marker)
            });
            let info = runtime
                .start(
                    StartInput {
                        id: case.job_id.clone(),
                        job_type: "shell".to_string(),
                        title: Some(format!("OCN04 {}", case.job_id)),
                        metadata: Some(BTreeMap::from([(
                            "sessionID".to_string(),
                            json!(case.session_id),
                        )])),
                        recovery,
                    },
                    work,
                )
                .await
                .expect("start public JobRuntime work");
            assert_eq!(info.status, Status::Running);
            started.push(json!({
                "job_id": case.job_id,
                "session_id": case.session_id,
                "status": "running",
                "started_at": started_at,
            }));
        }

        atomic_json(&gate_dir.join("started.json"), &Value::Array(started));
        if let Err(error) = wait_for_path(
            &gate_dir.join("allow-background"),
            deadline.saturating_duration_since(Instant::now()),
        )
        .await
        {
            failure = Some(error);
        }

        for case in cases.iter().take(cases.len() - 1) {
            match runtime.background(&case.job_id).await {
                Ok(Some(info)) => {
                    if info.status != Status::Running {
                        failure = Some(format!("background {} is not running", case.job_id));
                    }
                    let Some(notification_id) = info.notification_id else {
                        failure =
                            Some(format!("background {} has no notification ID", case.job_id));
                        continue;
                    };
                    background_notifications.insert(case.job_id.clone(), notification_id);
                }
                Ok(None) => failure = Some(format!("background {} was not found", case.job_id)),
                Err(error) => failure = Some(format!("background failed: {error}")),
            }
        }
        atomic_json(
            &gate_dir.join("owner.ready.json"),
            &json!({
                "jobs": cases.iter().take(cases.len() - 1).map(|case| json!({
                    "job_id": case.job_id,
                    "notification_id": background_notifications.get(&case.job_id),
                    "status": "running",
                })).collect::<Vec<_>>(),
            }),
        );

        for (index, case) in cases.iter().enumerate() {
            if let Err(error) = wait_for_path(
                &gate_dir.join(format!("release-{}", case.job_id)),
                deadline.saturating_duration_since(Instant::now()),
            )
            .await
            {
                failure = Some(error);
                break;
            }
            let remaining = deadline.saturating_duration_since(Instant::now());
            match runtime.wait(&case.job_id, Some(remaining)).await {
                Ok(result) if !result.timed_out => {
                    if let Some(info) = result.info {
                        if info.status != Status::Completed {
                            failure = Some(format!("job {} did not complete", case.job_id));
                        }
                        if index + 1 < cases.len() {
                            atomic_json(
                                &gate_dir.join(format!("completed-{}.json", case.job_id)),
                                &json!({
                                    "job_id": case.job_id,
                                    "notification_id": background_notifications.get(&case.job_id),
                                    "status": "completed",
                                    "output": info.output,
                                }),
                            );
                        }
                    } else {
                        failure = Some(format!("job {} disappeared while waiting", case.job_id));
                    }
                }
                Ok(_) => failure = Some(format!("job {} timed out", case.job_id)),
                Err(error) => failure = Some(format!("wait failed: {error}")),
            }
        }

        let mut unacknowledged: Vec<_> = background_notifications.keys().cloned().collect();
        while !unacknowledged.is_empty() && Instant::now() < deadline {
            let ready: Vec<_> = unacknowledged
                .iter()
                .filter(|job_id| gate_dir.join(format!("acknowledge-{job_id}")).exists())
                .cloned()
                .collect();
            for job_id in ready {
                let notification_id = &background_notifications[&job_id];
                if let Err(error) = runtime.complete_background(notification_id).await {
                    failure = Some(format!("acknowledgment failed: {error}"));
                } else {
                    atomic_json(
                        &gate_dir.join(format!("acknowledged-{job_id}")),
                        &json!({ "job_id": job_id, "notification_id": notification_id }),
                    );
                    unacknowledged.retain(|pending| pending != &job_id);
                }
            }
            if !unacknowledged.is_empty() {
                tokio::time::sleep(Duration::from_millis(20)).await;
            }
        }
        if !unacknowledged.is_empty() {
            failure = Some("acknowledgment gates timed out".to_string());
        }

        if failure.is_some() {
            for case in &cases {
                let _ = fs::write(gate_dir.join(format!("release-{}", case.job_id)), "cleanup");
            }
            for notification_id in background_notifications.values() {
                let _ = runtime.complete_background(notification_id).await;
            }
        }
        atomic_json(
            &gate_dir.join("owner.done.json"),
            &json!({ "ok": failure.is_none(), "error": failure }),
        );
        assert!(
            failure.is_none(),
            "owner operation failed; see owner.done.json"
        );
    });
}

struct OwnerCase {
    session_id: String,
    job_id: String,
    shell_id: String,
}

fn required_env(name: &str) -> String {
    env::var(name).unwrap_or_else(|_| panic!("missing required environment variable {name}"))
}

fn unix_ms() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .expect("system clock after Unix epoch")
        .as_millis() as u64
}

async fn wait_for_path(path: &Path, timeout: Duration) -> Result<(), String> {
    let deadline = Instant::now() + timeout;
    while !path.exists() {
        if Instant::now() >= deadline {
            return Err(format!("timed out waiting for {}", path.display()));
        }
        tokio::time::sleep(Duration::from_millis(20)).await;
    }
    Ok(())
}

fn atomic_json(path: &Path, value: &Value) {
    let temporary = path.with_extension(format!("{}.tmp", std::process::id()));
    fs::write(
        &temporary,
        serde_json::to_vec(value).expect("serialize owner status"),
    )
    .expect("write owner status");
    fs::rename(temporary, path).expect("publish owner status");
}
