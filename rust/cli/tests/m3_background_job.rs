use opencode_rust::job::{JobError, JobRuntime, Recovery, StartInput, Status, Work};
use serde_json::json;
use std::collections::BTreeMap;
use std::error::Error;
use std::fs;
use std::future::Future;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;
use std::task::{Context, Poll, Wake, Waker};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

#[tokio::test]
async fn process_local_job_waits_for_work_and_records_its_output() -> Result<(), Box<dyn Error>> {
    let temp = TempProfile::new()?;
    let runtime = JobRuntime::open(&temp.profile)?;
    let artifact = temp.root.join("owned-resource.txt");
    let (release, gate) = tokio::sync::oneshot::channel();
    let work: Work = Box::pin(async move {
        gate.await.map_err(|_| "work gate closed".to_string())?;
        fs::write(&artifact, "done").map_err(|error| error.to_string())?;
        Ok("done".to_string())
    });
    let input = StartInput {
        id: format!("process-local-{}", unique_suffix()),
        job_type: "test".into(),
        title: Some("bounded process-local work".into()),
        metadata: Some(BTreeMap::from([("durable".into(), json!(false))])),
        recovery: None,
    };

    let started = runtime.start(input.clone(), work).await?;
    assert_eq!(started.status, Status::Running);
    assert_eq!(
        runtime.get(&input.id).await?.expect("started job").status,
        Status::Running
    );
    let observed = runtime.wait(&input.id, Some(Duration::ZERO)).await?;
    assert!(observed.timed_out);
    assert_eq!(observed.info.expect("running job").status, Status::Running);

    release.send(()).expect("work still waiting at gate");
    let result = runtime.wait(&input.id, None).await?;
    assert!(!result.timed_out);
    let completed = result.info.expect("completed job");
    assert_eq!(completed.status, Status::Completed);
    assert_eq!(completed.output.as_deref(), Some("done"));
    assert_eq!(
        fs::read_to_string(temp.root.join("owned-resource.txt"))?,
        "done"
    );
    Ok(())
}

#[tokio::test]
async fn cancellation_releases_owned_work_and_replacement_keeps_its_generation(
) -> Result<(), Box<dyn Error>> {
    let temp = TempProfile::new()?;
    let runtime = JobRuntime::open(&temp.profile)?;
    let id = format!("cancel-generation-{}", unique_suffix());
    let old_resources = Arc::new(AtomicUsize::new(0));
    let replacement_resources = Arc::new(AtomicUsize::new(0));
    let callback_calls = Arc::new(AtomicUsize::new(0));
    let callback_saw_resource = Arc::new(AtomicUsize::new(0));
    let (old_release, old_gate) = tokio::sync::oneshot::channel::<String>();
    let old_guard = ResourceGuard::new(old_resources.clone());
    let old_work: Work = Box::pin(async move {
        let _guard = old_guard;
        let output = old_gate.await.map_err(|_| "old gate closed".to_string())?;
        Ok(output)
    });
    let cancel_calls = callback_calls.clone();
    let cancel_resource = old_resources.clone();
    let cancel_saw_resource = callback_saw_resource.clone();
    let started = runtime
        .start_with_cancel(
            StartInput {
                id: id.clone(),
                job_type: "test".into(),
                title: None,
                metadata: None,
                recovery: None,
            },
            old_work,
            Box::pin(async move {
                cancel_calls.fetch_add(1, Ordering::SeqCst);
                cancel_saw_resource.store(cancel_resource.load(Ordering::SeqCst), Ordering::SeqCst);
            }),
        )
        .await?;
    assert_eq!(started.status, Status::Running);
    assert_eq!(old_resources.load(Ordering::SeqCst), 1);

    let waiter_runtime = runtime.clone();
    let waiter_id = id.clone();
    let waiter_replacement_resources = replacement_resources.clone();
    let (replacement_started_tx, replacement_started_rx) = tokio::sync::oneshot::channel();
    let (waiter_ready_tx, waiter_ready_rx) = tokio::sync::oneshot::channel();
    let (replacement_release, replacement_gate) = tokio::sync::oneshot::channel::<()>();
    let waiter = tokio::spawn(async move {
        let mut wait_future = Box::pin(waiter_runtime.wait(&waiter_id, None));
        {
            let waker = Waker::from(Arc::new(NoopWake));
            let mut context = Context::from_waker(&waker);
            assert!(matches!(
                wait_future.as_mut().poll(&mut context),
                Poll::Pending
            ));
        }
        waiter_ready_tx
            .send(())
            .expect("test observes waiter readiness");
        let result = wait_future.await?;
        let cancelled = result
            .info
            .as_ref()
            .expect("waiter observes cancelled work");
        assert_eq!(cancelled.status, Status::Cancelled);
        assert_eq!(cancelled.output, None);

        let replacement_guard = ResourceGuard::new(waiter_replacement_resources);
        let replacement: Work = Box::pin(async move {
            let _guard = replacement_guard;
            replacement_gate
                .await
                .map_err(|_| "replacement gate closed".to_string())?;
            Ok("replacement output".to_string())
        });
        let replacement_started = waiter_runtime
            .start_with_cancel(
                StartInput {
                    id: waiter_id.clone(),
                    job_type: "test".into(),
                    title: None,
                    metadata: None,
                    recovery: None,
                },
                replacement,
                Box::pin(async {}),
            )
            .await?;
        replacement_started_tx
            .send(replacement_started)
            .expect("test still observes replacement");
        Ok::<_, JobError>(result)
    });

    waiter_ready_rx.await?;
    let cancelled = runtime.cancel(&id).await?.expect("known running job");
    assert_eq!(cancelled.status, Status::Cancelled);
    assert_eq!(cancelled.output, None);
    assert_eq!(callback_calls.load(Ordering::SeqCst), 1);
    assert_eq!(callback_saw_resource.load(Ordering::SeqCst), 1);
    assert_eq!(old_resources.load(Ordering::SeqCst), 0);

    let replacement = replacement_started_rx.await?;
    assert_eq!(replacement.id, id);
    assert_eq!(replacement.status, Status::Running);
    assert_eq!(old_resources.load(Ordering::SeqCst), 0);
    assert_eq!(replacement_resources.load(Ordering::SeqCst), 1);
    assert!(old_release.send("obsolete output".into()).is_err());
    let still_running = runtime.wait(&replacement.id, Some(Duration::ZERO)).await?;
    assert!(still_running.timed_out);
    assert_eq!(
        still_running
            .info
            .expect("replacement remains visible")
            .status,
        Status::Running
    );
    assert_eq!(replacement_resources.load(Ordering::SeqCst), 1);

    replacement_release
        .send(())
        .expect("replacement waits at its gate");
    let completed = runtime
        .wait(&replacement.id, None)
        .await?
        .info
        .expect("replacement completes");
    assert_eq!(completed.status, Status::Completed);
    assert_eq!(completed.output.as_deref(), Some("replacement output"));
    assert_eq!(replacement_resources.load(Ordering::SeqCst), 0);
    if let Some(after_terminal_cancel) = runtime.cancel(&replacement.id).await? {
        assert_eq!(after_terminal_cancel.status, Status::Completed);
    }
    assert!(runtime
        .cancel(&format!("unknown-{}", unique_suffix()))
        .await?
        .is_none());
    let _ = waiter.await??;
    Ok(())
}

struct ResourceGuard(Arc<AtomicUsize>);

impl ResourceGuard {
    fn new(live: Arc<AtomicUsize>) -> Self {
        live.fetch_add(1, Ordering::SeqCst);
        Self(live)
    }
}

impl Drop for ResourceGuard {
    fn drop(&mut self) {
        self.0.fetch_sub(1, Ordering::SeqCst);
    }
}

#[tokio::test]
#[ignore = "coordinated with the temporary HTTP server and unchanged client by the Rust e2e test"]
async fn background_job_remains_visible_until_explicit_acknowledgment() -> Result<(), Box<dyn Error>>
{
    let profile = required_path("OPENCODE_M3_PROFILE")?;
    let session_id = required_env("OPENCODE_M3_SESSION_ID")?;
    let shell_id = required_env("OPENCODE_M3_SHELL_ID")?;
    let job_id = required_env("OPENCODE_M3_JOB_ID")?;
    let gate_dir = required_path("OPENCODE_M3_GATE_DIR")?;
    assert!(profile.is_absolute());
    assert!(gate_dir.is_absolute());
    let runtime = JobRuntime::open(&profile)?;
    let release_gate = gate_dir.join("release-work");
    let output_path = gate_dir.join("owned-resource.txt");
    let work_output_path = output_path.clone();
    let work_release_gate = release_gate.clone();
    let work: Work = Box::pin(async move {
        wait_for_gate(&work_release_gate).await?;
        fs::write(&work_output_path, "done").map_err(|error| error.to_string())?;
        Ok("done".to_string())
    });
    let recovery = Recovery::Shell {
        session_id,
        shell_id,
        command: "echo done".into(),
    };
    let started = runtime
        .start(
            StartInput {
                id: job_id.clone(),
                job_type: "shell".into(),
                title: Some("background gate test".into()),
                metadata: None,
                recovery: Some(recovery),
            },
            work,
        )
        .await?;
    assert_eq!(started.status, Status::Running);
    assert!(runtime
        .pending_background()
        .await?
        .iter()
        .all(|item| item.id != job_id));
    write_marker(&gate_dir, "before-background.ready")?;
    wait_for_gate(&gate_dir.join("allow-background")).await?;

    let background = runtime.background(&job_id).await?.expect("background job");
    assert_eq!(background.status, Status::Running);
    let notification_id = background
        .notification_id
        .clone()
        .expect("background notification identity");
    let pending = runtime.pending_background().await?;
    let receipt = pending
        .iter()
        .find(|item| item.id == job_id)
        .expect("durable running background record");
    assert_eq!(receipt.notification_id, notification_id);
    assert_eq!(
        receipt.recovery,
        Recovery::Shell {
            session_id: required_env("OPENCODE_M3_SESSION_ID")?,
            shell_id: required_env("OPENCODE_M3_SHELL_ID")?,
            command: "echo done".into(),
        }
    );
    assert_eq!(receipt.status, Status::Running);
    write_marker(&gate_dir, "owner.ready")?;

    let result = runtime.wait(&job_id, None).await?;
    assert!(!result.timed_out);
    let completed = result.info.expect("completed background job");
    assert_eq!(completed.status, Status::Completed);
    assert_eq!(completed.output.as_deref(), Some("done"));
    assert_eq!(fs::read_to_string(output_path)?, "done");
    write_marker(&gate_dir, "owner.completed")?;

    wait_for_gate(&gate_dir.join("acknowledge")).await?;
    runtime.complete_background(&notification_id).await?;
    assert!(runtime
        .pending_background()
        .await?
        .iter()
        .all(|item| item.notification_id != notification_id));
    write_marker(&gate_dir, "owner.acknowledged")?;
    Ok(())
}

#[tokio::test]
#[ignore = "coordinated with the temporary HTTP server and unchanged client by the Rust e2e test"]
async fn cancelled_background_job_remains_visible_until_explicit_acknowledgment(
) -> Result<(), Box<dyn Error>> {
    let profile = required_path("OPENCODE_M3_PROFILE")?;
    let session_id = required_env("OPENCODE_M3_SESSION_ID")?;
    let shell_id = required_env("OPENCODE_M3_SHELL_ID")?;
    let job_id = required_env("OPENCODE_M3_JOB_ID")?;
    let gate_dir = required_path("OPENCODE_M3_GATE_DIR")?;
    assert!(profile.is_absolute());
    assert!(gate_dir.is_absolute());
    let runtime = JobRuntime::open(&profile)?;
    let cleanup_calls = Arc::new(AtomicUsize::new(0));
    let cancel_cleanup_calls = cleanup_calls.clone();
    let work_gate = gate_dir.join("release-work");
    let work: Work = Box::pin(async move {
        wait_for_gate(&work_gate).await?;
        Ok("obsolete output".to_string())
    });
    let started = runtime
        .start_with_cancel(
            StartInput {
                id: job_id.clone(),
                job_type: "shell".into(),
                title: Some("cancelled background gate test".into()),
                metadata: None,
                recovery: Some(Recovery::Shell {
                    session_id: session_id.clone(),
                    shell_id,
                    command: "echo done".into(),
                }),
            },
            work,
            Box::pin(async move {
                cancel_cleanup_calls.fetch_add(1, Ordering::SeqCst);
            }),
        )
        .await?;
    assert_eq!(started.status, Status::Running);
    let background = runtime.background(&job_id).await?.expect("background job");
    let notification_id = background
        .notification_id
        .clone()
        .expect("background notification identity");
    write_marker(&gate_dir, "owner.ready")?;
    wait_for_gate(&gate_dir.join("cancel-job")).await?;

    let cancelled = runtime
        .cancel(&job_id)
        .await?
        .expect("running background job");
    assert_eq!(cancelled.status, Status::Cancelled);
    assert_eq!(cancelled.output, None);
    assert_eq!(cleanup_calls.load(Ordering::SeqCst), 1);
    assert_eq!(
        cancelled.notification_id.as_deref(),
        Some(notification_id.as_str())
    );
    let pending = runtime.pending_background().await?;
    let receipt = pending
        .iter()
        .find(|item| item.id == job_id)
        .expect("cancelled background receipt remains pending");
    assert_eq!(receipt.notification_id, notification_id);
    assert_eq!(receipt.status, Status::Cancelled);
    assert_eq!(receipt.output, None);
    if let Some(repeated_cancel) = runtime.cancel(&job_id).await? {
        assert_eq!(repeated_cancel.status, Status::Cancelled);
        assert_eq!(
            repeated_cancel.notification_id.as_deref(),
            Some(notification_id.as_str())
        );
    }
    assert_eq!(cleanup_calls.load(Ordering::SeqCst), 1);

    let reopened = JobRuntime::open(&profile)?;
    let reopened_pending = reopened.pending_background().await?;
    let reopened_receipt = reopened_pending
        .iter()
        .find(|item| item.id == job_id)
        .expect("cancelled receipt survives opening a second runtime");
    assert_eq!(reopened_receipt.notification_id, notification_id);
    assert_eq!(reopened_receipt.status, Status::Cancelled);
    write_marker(&gate_dir, "owner.cancelled")?;

    wait_for_gate(&gate_dir.join("acknowledge")).await?;
    reopened.complete_background(&notification_id).await?;
    assert!(reopened
        .pending_background()
        .await?
        .iter()
        .all(|item| item.notification_id != notification_id));
    write_marker(&gate_dir, "owner.acknowledged")?;
    Ok(())
}

#[tokio::test]
#[ignore = "coordinated with the temporary HTTP server and storage fault operator by the Rust e2e test"]
async fn background_success_recovers_after_terminal_storage_fault() -> Result<(), Box<dyn Error>> {
    background_fault_case("success").await
}

#[tokio::test]
#[ignore = "coordinated with the temporary HTTP server and storage fault operator by the Rust e2e test"]
async fn background_error_recovers_after_terminal_storage_fault() -> Result<(), Box<dyn Error>> {
    background_fault_case("error").await
}

async fn background_fault_case(outcome: &str) -> Result<(), Box<dyn Error>> {
    let profile = required_path("OPENCODE_M3_PROFILE")?;
    let session_id = required_env("OPENCODE_M3_SESSION_ID")?;
    let shell_id = required_env("OPENCODE_M3_SHELL_ID")?;
    let job_id = required_env("OPENCODE_M3_JOB_ID")?;
    let gate_dir = required_path("OPENCODE_M3_GATE_DIR")?;
    assert_eq!(required_env("OPENCODE_M3_JOB_OUTCOME")?, outcome);
    let runtime = JobRuntime::open(&profile)?;
    let release_gate = gate_dir.join("release-work");
    let output_path = gate_dir.join("owned-resource.txt");
    let callback_path = gate_dir.join("callback-ran");
    let callback_release_gate = release_gate.clone();
    let callback_output_path = output_path.clone();
    let callback_path_for_work = callback_path.clone();
    let callback_gate_dir = gate_dir.clone();
    let outcome = outcome.to_owned();
    let callback_outcome = outcome.clone();
    let work: Work = Box::pin(async move {
        wait_for_gate(&callback_release_gate).await?;
        fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&callback_path_for_work)
            .map_err(|error| error.to_string())?;
        fs::write(&callback_output_path, &callback_outcome).map_err(|error| error.to_string())?;
        write_marker(&callback_gate_dir, "callback-returned").map_err(|error| error.to_string())?;
        if callback_outcome == "error" {
            return Err("expected error".into());
        }
        Ok("done".to_string())
    });
    let recovery = Recovery::Shell {
        session_id: session_id.clone(),
        shell_id: shell_id.clone(),
        command: "echo done".into(),
    };
    let started = runtime
        .start(
            StartInput {
                id: job_id.clone(),
                job_type: "shell".into(),
                title: Some("terminal storage fault test".into()),
                metadata: None,
                recovery: Some(recovery),
            },
            work,
        )
        .await?;
    assert_eq!(started.status, Status::Running);
    let background = runtime.background(&job_id).await?.expect("background job");
    let notification_id = background
        .notification_id
        .clone()
        .expect("background notification identity");
    write_marker(&gate_dir, "owner.ready")?;

    wait_for_gate(&release_gate).await?;
    assert!(matches!(
        tokio::time::timeout(Duration::from_secs(30), runtime.wait(&job_id, None)).await?,
        Err(JobError::Storage)
    ));
    assert!(matches!(runtime.get(&job_id).await, Err(JobError::Storage)));
    assert!(matches!(
        runtime.complete_background(&notification_id).await,
        Err(JobError::Storage)
    ));
    write_marker(&gate_dir, "owner.storage-faulted")?;

    wait_for_gate(&gate_dir.join("retry-after-off")).await?;
    assert!(matches!(
        runtime.complete_background(&notification_id).await,
        Err(JobError::Storage)
    ));
    write_marker(&gate_dir, "owner.ack-storage-after-off")?;
    wait_for_gate(&gate_dir.join("recover")).await?;

    let (info, result) = if outcome == "success" {
        let info = runtime.get(&job_id).await?.expect("recovered job");
        let result = runtime.wait(&job_id, None).await?;
        (info, result)
    } else {
        let result = runtime.wait(&job_id, None).await?;
        let info = runtime.get(&job_id).await?.expect("recovered job");
        (info, result)
    };
    assert_eq!(info.id, job_id);
    assert_eq!(
        info.notification_id.as_deref(),
        Some(notification_id.as_str())
    );
    assert!(!result.timed_out);
    let completed = result.info.expect("recovered terminal job");
    assert_eq!(completed.id, job_id);
    assert_eq!(
        completed.notification_id.as_deref(),
        Some(notification_id.as_str())
    );
    assert!(fs::read(&callback_path)?.is_empty());
    match outcome.as_str() {
        "success" => {
            assert_eq!(info.status, Status::Completed);
            assert_eq!(info.output.as_deref(), Some("done"));
            assert_eq!(completed.status, Status::Completed);
            assert_eq!(completed.output.as_deref(), Some("done"));
            assert_eq!(fs::read_to_string(output_path)?, "success");
        }
        "error" => {
            assert_eq!(info.status, Status::Error);
            assert_eq!(info.error.as_deref(), Some("expected error"));
            assert_eq!(completed.status, Status::Error);
            assert_eq!(completed.error.as_deref(), Some("expected error"));
            assert_eq!(fs::read_to_string(output_path)?, "error");
        }
        _ => unreachable!("outcome was validated by the named test"),
    }
    write_marker(&gate_dir, "owner.recovered")?;
    wait_for_gate(&gate_dir.join("acknowledge-recovered")).await?;
    runtime.complete_background(&notification_id).await?;
    assert!(runtime
        .pending_background()
        .await?
        .iter()
        .all(|item| item.notification_id != notification_id));
    write_marker(&gate_dir, "owner.acknowledged")?;
    Ok(())
}

#[tokio::test]
#[ignore = "coordinated with the temporary HTTP server by the Rust e2e test"]
async fn background_early_ack_does_not_restore_marker_after_completion(
) -> Result<(), Box<dyn Error>> {
    let profile = required_path("OPENCODE_M3_PROFILE")?;
    let session_id = required_env("OPENCODE_M3_SESSION_ID")?;
    let shell_id = required_env("OPENCODE_M3_SHELL_ID")?;
    let job_id = required_env("OPENCODE_M3_JOB_ID")?;
    let gate_dir = required_path("OPENCODE_M3_GATE_DIR")?;
    let runtime = JobRuntime::open(&profile)?;
    let release_gate = gate_dir.join("release-work");
    let callback_gate_dir = gate_dir.clone();
    let work: Work = Box::pin(async move {
        wait_for_gate(&release_gate).await?;
        fs::write(callback_gate_dir.join("owned-resource.txt"), "done")
            .map_err(|error| error.to_string())?;
        fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(callback_gate_dir.join("callback-ran"))
            .map_err(|error| error.to_string())?;
        Ok("done".to_string())
    });
    let started = runtime
        .start(
            StartInput {
                id: job_id.clone(),
                job_type: "shell".into(),
                title: Some("early acknowledgment test".into()),
                metadata: None,
                recovery: Some(Recovery::Shell {
                    session_id,
                    shell_id,
                    command: "echo done".into(),
                }),
            },
            work,
        )
        .await?;
    assert_eq!(started.status, Status::Running);
    let background = runtime.background(&job_id).await?.expect("background job");
    let notification_id = background
        .notification_id
        .clone()
        .expect("background notification identity");
    let mut waiter = Box::pin(runtime.wait(&job_id, None));
    let waker = Waker::from(Arc::new(NoopWake));
    let mut context = Context::from_waker(&waker);
    assert!(matches!(waiter.as_mut().poll(&mut context), Poll::Pending));
    write_marker(&gate_dir, "owner.ready")?;

    wait_for_gate(&gate_dir.join("early-ack")).await?;
    runtime.complete_background(&notification_id).await?;
    assert!(runtime
        .pending_background()
        .await?
        .iter()
        .all(|item| item.notification_id != notification_id));
    write_marker(&gate_dir, "owner.acknowledged-early")?;

    let result = tokio::time::timeout(Duration::from_secs(30), waiter).await??;
    assert!(!result.timed_out);
    let completed = result.info.expect("completed early-ack job");
    assert_eq!(completed.status, Status::Completed);
    assert_eq!(completed.output.as_deref(), Some("done"));
    assert_eq!(
        fs::read_to_string(gate_dir.join("owned-resource.txt"))?,
        "done"
    );
    assert!(fs::read(gate_dir.join("callback-ran"))?.is_empty());
    write_marker(&gate_dir, "owner.completed")?;
    assert!(runtime
        .pending_background()
        .await?
        .iter()
        .all(|item| item.notification_id != notification_id));
    Ok(())
}

async fn wait_for_gate(path: &Path) -> Result<(), String> {
    tokio::time::timeout(Duration::from_secs(30), async {
        while !path.exists() {
            tokio::time::sleep(Duration::from_millis(20)).await;
        }
    })
    .await
    .map_err(|_| "bounded test gate expired".to_string())
}

struct NoopWake;

impl Wake for NoopWake {
    fn wake(self: Arc<Self>) {}
}

fn write_marker(directory: &Path, name: &str) -> std::io::Result<()> {
    fs::write(directory.join(name), [])
}

fn required_env(name: &str) -> Result<String, Box<dyn Error>> {
    Ok(std::env::var(name)?)
}

fn required_path(name: &str) -> Result<PathBuf, Box<dyn Error>> {
    Ok(PathBuf::from(required_env(name)?))
}

fn unique_suffix() -> u128 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .expect("system clock after Unix epoch")
        .as_nanos()
}

struct TempProfile {
    root: PathBuf,
    profile: PathBuf,
}

impl TempProfile {
    fn new() -> std::io::Result<Self> {
        let root = std::env::temp_dir().join(format!(
            "opencode-m3-job-{}-{}",
            std::process::id(),
            unique_suffix()
        ));
        fs::create_dir_all(&root)?;
        let profile = root.join("session.sqlite");
        fs::write(&profile, [])?;
        Ok(Self { root, profile })
    }
}

impl Drop for TempProfile {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.root);
    }
}
