use opencode_rust::job::{JobRuntime, Recovery, StartInput, Status, Work};
use serde_json::json;
use std::fs;
use std::path::{Path, PathBuf};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

fn env(name: &str) -> String {
    std::env::var(name)
        .unwrap_or_else(|_| panic!("missing required test environment variable: {name}"))
}

fn write_json(path: &Path, value: serde_json::Value) {
    let temp = path.with_extension(format!("{}.tmp", std::process::id()));
    fs::write(
        &temp,
        serde_json::to_vec(&value).expect("serialize test receipt"),
    )
    .expect("write test receipt");
    fs::rename(temp, path).expect("publish test receipt");
}

async fn wait_for_file(path: &Path, deadline: Instant) {
    while !path.exists() {
        assert!(Instant::now() < deadline, "owner gate deadline expired");
        tokio::time::sleep(Duration::from_millis(25)).await;
    }
}

#[tokio::test]
#[ignore = "compiled test-only owner launched by the 4-048 public e2e harness"]
async fn restart_job_owner() {
    let profile = PathBuf::from(env("OPENCODE_M3_PROFILE"));
    let session_id = env("OPENCODE_M3_SESSION_ID");
    let shell_id = env("OPENCODE_M3_SHELL_ID");
    let job_id = env("OPENCODE_M3_JOB_ID");
    let gate = PathBuf::from(env("OPENCODE_M3_GATE_DIR"));
    let mode = env("OPENCODE_M3_RESTART_MODE");
    let runtime = JobRuntime::open(&profile).expect("open public Job profile");

    assert!(matches!(mode.as_str(), "held" | "completed" | "error"));
    let invocation = format!(
        "{}-{}",
        job_id,
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_millis()
    );
    let callback_gate = gate.clone();
    let callback_job = job_id.clone();
    let callback_mode = mode.clone();
    let work: Work = Box::pin(async move {
        write_json(
            &callback_gate.join("entered.json"),
            json!({"pid": std::process::id(), "jobID": callback_job, "invocation": invocation}),
        );
        let deadline = Instant::now() + Duration::from_secs(120);
        wait_for_file(&callback_gate.join("registered.json"), deadline).await;
        let mut heartbeat = 0u64;
        while !callback_gate.join("release.json").exists() && Instant::now() < deadline {
            heartbeat += 1;
            write_json(
                &callback_gate.join("heartbeat.json"),
                json!({"pid": std::process::id(), "jobID": callback_job, "heartbeat": heartbeat}),
            );
            tokio::time::sleep(Duration::from_millis(75)).await;
        }
        assert!(
            callback_gate.join("release.json").exists(),
            "callback release deadline expired"
        );
        if callback_mode == "held" {
            return Err("held callback released by harness".to_owned());
        }
        match callback_mode.as_str() {
            "completed" => Ok("fixture completed".to_owned()),
            "error" => Err("fixture error".to_owned()),
            _ => unreachable!(),
        }
    });

    let started = runtime
        .start(
            StartInput {
                id: job_id.clone(),
                job_type: "shell".to_owned(),
                title: None,
                metadata: None,
                recovery: Some(Recovery::Shell {
                    session_id: session_id.clone(),
                    shell_id: shell_id.clone(),
                    command: "echo done".to_owned(),
                }),
            },
            work,
        )
        .await
        .expect("start public background job");
    let background = runtime
        .background(&started.id)
        .await
        .expect("read public background marker")
        .expect("recoverable background marker");
    let notification_id = background
        .notification_id
        .clone()
        .expect("recoverable job notification ID");
    assert_eq!(background.status, Status::Running);
    write_json(
        &gate.join("registered.json"),
        json!({
            "pid": std::process::id(),
            "jobID": job_id,
            "sessionID": session_id,
            "shellID": shell_id,
            "notificationID": notification_id,
        }),
    );
    write_json(
        &gate.join("background.json"),
        json!({"id": background.id, "notificationID": notification_id, "status": "running"}),
    );

    if mode == "held" {
        let _ = runtime
            .wait(&started.id, None)
            .await
            .expect("wait for held callback until owner termination");
        return;
    }

    let result = runtime
        .wait(&started.id, Some(Duration::from_secs(120)))
        .await
        .expect("wait for terminal callback");
    assert!(!result.timed_out, "callback did not reach terminal state");
    let terminal = result.info.expect("terminal job info");
    let (state, body) = match &terminal.status {
        Status::Completed => (
            "completed",
            terminal.output.as_deref().expect("completed output"),
        ),
        Status::Error => ("error", terminal.error.as_deref().expect("error body")),
        _ => panic!("callback did not reach a committed terminal state"),
    };
    write_json(
        &gate.join("terminal.json"),
        json!({"state": state, "body": body}),
    );
    let durable = runtime
        .get(&started.id)
        .await
        .expect("read durable terminal job")
        .expect("durable terminal job exists");
    assert_eq!(durable.status, terminal.status);
    assert_eq!(durable.output, terminal.output);
    assert_eq!(durable.error, terminal.error);
    write_json(
        &gate.join("durable.json"),
        json!({
            "id": durable.id,
            "status": format!("{:?}", durable.status),
            "output": durable.output,
            "error": durable.error,
        }),
    );
    wait_for_file(
        &gate.join("owner-stop.json"),
        Instant::now() + Duration::from_secs(120),
    )
    .await;
}
