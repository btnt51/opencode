use std::collections::VecDeque;
use std::sync::Arc;
use tokio::sync::{Mutex, Notify};

use opencode_rust::session_execution::{
    CallbackFuture as ExecutionFuture, Coordinator, DrainRequest, Hooks, InterruptOptions,
    Outcome as PeriodOutcome, Reason,
};
use opencode_rust::session_step::{
    run_step, Action, AttemptInput, AttemptResult, Decision, Driver, Failure, FailureKind,
    ModelRef, Outcome, PrepareMode, RetryInput, Scope, SessionError, Stage, State,
};

struct Script {
    now: u64,
    responses: VecDeque<AttemptResult>,
    events: Vec<String>,
    waits: Vec<u64>,
    commits: Vec<(State, Action)>,
    starts: Vec<AttemptInput>,
    generated_ids: Vec<String>,
    retries: Vec<RetryInput>,
    retry_decisions: VecDeque<Decision>,
    compact_result: bool,
    compact_error: Option<String>,
    hold_attempt_for_cancel: bool,
    hold_retry_for_cancel: bool,
    attempt_error_after_cancel: bool,
    entered: Arc<Notify>,
    prepare_error: Option<String>,
    attempt_error: Option<String>,
    retry_error: Option<String>,
    wait_error: Option<String>,
    commit_error: Option<String>,
    hold_commit: bool,
    commit_entered: Arc<Notify>,
    commit_release: Arc<Notify>,
}

impl Script {
    fn record(&mut self, name: &str) {
        self.events.push(name.to_owned());
    }
}

impl Driver for Script {
    type Error = String;

    fn now_ms(&self) -> u64 {
        self.now
    }
    fn new_assistant_id(&mut self) -> String {
        let id = "assistant-next".to_owned();
        self.generated_ids.push(id.clone());
        id
    }

    fn prepare<'a>(
        &'a mut self,
        _scope: Scope,
        _mode: PrepareMode,
        _cancel: opencode_rust::session_execution::CancelSignal,
    ) -> opencode_rust::session_step::CallbackFuture<'a, Result<(), Self::Error>> {
        self.record("prepare");
        let error = self.prepare_error.clone();
        Box::pin(async move { error.map_or(Ok(()), Err) })
    }

    fn attempt<'a>(
        &'a mut self,
        input: AttemptInput,
        cancel: opencode_rust::session_execution::CancelSignal,
    ) -> opencode_rust::session_step::CallbackFuture<'a, Result<AttemptResult, Self::Error>> {
        self.record("attempt");
        self.starts.push(input);
        let response = self.responses.pop_front().expect("scripted response");
        let hold = self.hold_attempt_for_cancel;
        let fail_after_cancel = self.attempt_error_after_cancel;
        let entered = self.entered.clone();
        let error = self.attempt_error.clone();
        Box::pin(async move {
            entered.notify_one();
            if hold {
                cancel.cancelled().await;
                if fail_after_cancel {
                    return Err("attempt cleanup complete".to_owned());
                }
            }
            if let Some(error) = error {
                return Err(error);
            }
            Ok(response)
        })
    }

    fn retry<'a>(
        &'a mut self,
        input: RetryInput,
        cancel: opencode_rust::session_execution::CancelSignal,
    ) -> opencode_rust::session_step::CallbackFuture<'a, Result<Decision, Self::Error>> {
        self.record("retry");
        self.retries.push(input);
        let error = self.retry_error.clone();
        let decision = self
            .retry_decisions
            .pop_front()
            .unwrap_or(Decision::Retry { delay_ms: 0.0 });
        let hold = self.hold_retry_for_cancel;
        let entered = self.entered.clone();
        Box::pin(async move {
            if hold {
                entered.notify_one();
                cancel.cancelled().await;
                return Err("retry cleanup complete".to_owned());
            }
            error.map_or(Ok(decision), Err)
        })
    }

    fn compact<'a>(
        &'a mut self,
        _scope: Scope,
        _cancel: opencode_rust::session_execution::CancelSignal,
    ) -> opencode_rust::session_step::CallbackFuture<'a, Result<bool, Self::Error>> {
        self.record("compact");
        let result = self.compact_result;
        let error = self.compact_error.clone();
        Box::pin(async move { error.map_or(Ok(result), Err) })
    }

    fn commit<'a>(
        &'a mut self,
        state: State,
        action: Action,
    ) -> opencode_rust::session_step::CallbackFuture<'a, Result<(), Self::Error>> {
        self.events.push(format!("commit:{action:?}"));
        self.commits.push((state, action));
        let error = self.commit_error.clone();
        if self.hold_commit {
            self.hold_commit = false;
            let entered = self.commit_entered.clone();
            let release = self.commit_release.clone();
            return Box::pin(async move {
                entered.notify_one();
                release.notified().await;
                error.map_or(Ok(()), Err)
            });
        }
        Box::pin(async move { error.map_or(Ok(()), Err) })
    }

    fn wait_until<'a>(
        &'a mut self,
        at_ms: u64,
        _cancel: opencode_rust::session_execution::CancelSignal,
    ) -> opencode_rust::session_step::CallbackFuture<'a, Result<(), Self::Error>> {
        self.now = self.now.max(at_ms);
        self.waits.push(at_ms);
        self.record("wait");
        let error = self.wait_error.clone();
        Box::pin(async move { error.map_or(Ok(()), Err) })
    }
}

fn fresh() -> State {
    State {
        scope: Scope {
            session_id: "m3d-session".to_owned(),
            agent: "m2a".to_owned(),
            model: ModelRef {
                id: "m3d-model".to_owned(),
                provider_id: "native".to_owned(),
                variant: None,
            },
        },
        step: 1,
        assistant_id: "assistant-1".to_owned(),
        attempts: 0,
        physical_attempts: 0,
        physical_limit: 128,
        scheduled_retries: 0,
        full_rebuild_used: false,
        overflow_rebuild_used: false,
        stage: Stage::Ready {
            mode: PrepareMode::Normal,
        },
    }
}

fn provider_failure(
    retryable: bool,
    interrupted_stream: bool,
    rejection: Option<opencode_rust::session_step::Rebuild>,
) -> Failure {
    Failure {
        code: "PROVIDER_PROTOCOL".to_owned(),
        error: SessionError {
            r#type: "provider.invalid-output".to_owned(),
            message: "PROVIDER_PROTOCOL".to_owned(),
            status: None,
        },
        kind: FailureKind::Provider {
            retryable,
            interrupted_stream,
            rejection,
        },
        retry_after_ms: None,
    }
}

fn script(responses: impl IntoIterator<Item = AttemptResult>) -> Script {
    Script {
        now: 1_700_000_000_000,
        responses: responses.into_iter().collect(),
        events: Vec::new(),
        waits: Vec::new(),
        commits: Vec::new(),
        starts: Vec::new(),
        generated_ids: Vec::new(),
        retries: Vec::new(),
        retry_decisions: VecDeque::new(),
        compact_result: true,
        compact_error: None,
        hold_attempt_for_cancel: false,
        hold_retry_for_cancel: false,
        attempt_error_after_cancel: true,
        entered: Arc::new(Notify::new()),
        prepare_error: None,
        attempt_error: None,
        retry_error: None,
        wait_error: None,
        commit_error: None,
        hold_commit: false,
        commit_entered: Arc::new(Notify::new()),
        commit_release: Arc::new(Notify::new()),
    }
}

async fn run_case(driver: Arc<Mutex<Script>>, initial: State) -> Outcome<String> {
    let outcome = Arc::new(Mutex::new(None));
    let captured = outcome.clone();
    let hooks = Hooks {
        started: Arc::new(|_| Box::pin(async {})),
        drain: {
            let driver = driver.clone();
            Arc::new(move |request: DrainRequest| {
                let driver = driver.clone();
                let captured = captured.clone();
                let initial = initial.clone();
                Box::pin(async move {
                    let mut driver = driver.lock().await;
                    *captured.lock().await =
                        Some(run_step(initial, &mut *driver, request.cancel).await);
                    Ok(())
                }) as ExecutionFuture<Result<(), String>>
            })
        },
        settled: Arc::new(|_, _| Box::pin(async {})),
    };
    let coordinator = Coordinator::<String>::new(hooks);
    tokio::time::timeout(
        std::time::Duration::from_secs(5),
        coordinator.run("m3d-session"),
    )
    .await
    .expect("public Coordinator case completed within its bound");
    let mut captured = outcome.lock().await;
    captured
        .take()
        .expect("the public Coordinator invokes the accepted drain")
}

#[tokio::test]
async fn ten_scheduled_decisions_are_shared_by_the_step_and_the_next_step_resets() {
    let failure = provider_failure(true, false, None);
    let mut driver = script((0..11).map(|_| AttemptResult::Failed {
        failure: failure.clone(),
        output_started: false,
        tools_interrupted: false,
    }));
    driver.retry_decisions = (0..10).map(|_| Decision::Retry { delay_ms: 0.0 }).collect();
    let driver = Arc::new(Mutex::new(driver));
    let result = run_case(driver.clone(), fresh()).await;
    assert!(matches!(result, Outcome::Failed(_)));
    let snapshot = driver.lock().await;
    assert_eq!(snapshot.starts.len(), 11);
    assert_eq!(
        snapshot
            .starts
            .iter()
            .map(|x| x.attempt)
            .collect::<Vec<_>>(),
        (1..=11).collect::<Vec<_>>()
    );
    assert_eq!(
        snapshot
            .starts
            .iter()
            .map(|x| x.physical_attempt)
            .collect::<Vec<_>>(),
        (1..=11).collect::<Vec<_>>()
    );
    assert_eq!(
        snapshot
            .events
            .iter()
            .filter(|x| x.as_str() == "retry")
            .count(),
        10
    );
    drop(snapshot);
    {
        let mut driver = driver.lock().await;
        driver.responses.push_back(AttemptResult::Completed {
            needs_continuation: false,
        });
    }
    let mut next = fresh();
    next.step = 2;
    next.physical_attempts = 11;
    assert!(matches!(
        run_case(driver.clone(), next).await,
        Outcome::Completed {
            needs_continuation: false
        }
    ));
    let driver = driver.lock().await;
    assert_eq!(driver.retries.len(), 10);
    assert_eq!(driver.starts.last().unwrap().step, 2);
    assert_eq!(driver.starts.last().unwrap().attempt, 1);
    assert_eq!(driver.starts.last().unwrap().physical_attempt, 12);
}

#[tokio::test]
async fn decider_replay_reuses_the_admitted_ordinal_proposal_and_fallback() {
    let mut initial = fresh();
    initial.attempts = 1;
    initial.physical_attempts = 1;
    initial.scheduled_retries = 1;
    initial.stage = Stage::Deciding {
        failure: provider_failure(true, false, None),
        output_started: false,
        retry_attempt: 2,
        proposed: Decision::Retry { delay_ms: 77.0 },
        fallback_delay_ms: 125,
    };
    let mut driver = script([AttemptResult::Completed {
        needs_continuation: false,
    }]);
    driver
        .retry_decisions
        .push_back(Decision::Retry { delay_ms: f64::NAN });
    let driver = Arc::new(Mutex::new(driver));
    let result = run_case(driver.clone(), initial).await;
    assert!(matches!(
        result,
        Outcome::Completed {
            needs_continuation: false
        }
    ));
    let driver = driver.lock().await;
    assert_eq!(driver.starts.len(), 1);
    assert_eq!(driver.retries.len(), 1);
    assert_eq!(driver.retries[0].attempt, 2);
    assert_eq!(driver.retries[0].fallback_delay_ms, 125);
    assert_eq!(
        driver.retries[0].proposed,
        Decision::Retry { delay_ms: 77.0 }
    );
    assert_eq!(driver.starts[0].assistant_id, "assistant-1");
    assert_eq!(driver.starts[0].attempt, 2);
    assert_eq!(driver.starts[0].physical_attempt, 2);
    assert!(driver.generated_ids.is_empty());
    assert!(driver.events.iter().any(|x| x.contains("delay_ms: 125")));
    assert!(!driver.events.iter().any(|x| x.contains("RetryOffered")));
    assert!(
        driver.events.iter().position(|x| x == "retry").unwrap()
            < driver.events.iter().position(|x| x == "wait").unwrap()
    );
}

#[tokio::test]
async fn recovered_elapsed_deadline_resumes_immediately_without_changing_attempt_identity() {
    let mut initial = fresh();
    initial.attempts = 1;
    initial.physical_attempts = 1;
    initial.scheduled_retries = 1;
    initial.stage = Stage::Waiting {
        at_ms: 1_699_999_999_000,
        delay_ms: 2000,
        next: opencode_rust::session_step::Next::Retry,
    };
    let driver = Arc::new(Mutex::new(script([AttemptResult::Completed {
        needs_continuation: false,
    }])));
    assert!(matches!(
        run_case(driver.clone(), initial).await,
        Outcome::Completed { .. }
    ));
    let driver = driver.lock().await;
    assert_eq!(driver.waits, vec![1_699_999_999_000]);
    assert_eq!(driver.starts.len(), 1);
    assert_eq!(driver.starts[0].attempt, 2);
    assert_eq!(driver.starts[0].physical_attempt, 2);
    assert!(driver.retries.is_empty());
}

#[tokio::test]
async fn unrepresentable_absolute_retry_deadline_returns_limit_exceeded() {
    let mut driver = script([AttemptResult::Failed {
        failure: provider_failure(true, false, None),
        output_started: false,
        tools_interrupted: false,
    }]);
    driver.now = u64::MAX - 1;
    driver
        .retry_decisions
        .push_back(Decision::Retry { delay_ms: 2.0 });
    let driver = Arc::new(Mutex::new(driver));
    assert!(matches!(
        run_case(driver.clone(), fresh()).await,
        Outcome::LimitExceeded
    ));
    let driver = driver.lock().await;
    assert_eq!(driver.starts.len(), 1);
    assert!(driver.waits.is_empty());
}

#[tokio::test]
async fn valid_zero_delay_retry_is_a_separate_nonoverflow_case() {
    let mut driver = script([
        AttemptResult::Failed {
            failure: provider_failure(true, false, None),
            output_started: false,
            tools_interrupted: false,
        },
        AttemptResult::Completed {
            needs_continuation: false,
        },
    ]);
    driver
        .retry_decisions
        .push_back(Decision::Retry { delay_ms: 0.0 });
    let driver = Arc::new(Mutex::new(driver));
    assert!(matches!(
        run_case(driver.clone(), fresh()).await,
        Outcome::Completed {
            needs_continuation: false
        }
    ));
    let driver = driver.lock().await;
    assert_eq!(driver.waits.len(), 1);
    assert_eq!(driver.starts.len(), 2);
}

#[tokio::test]
async fn false_proposal_is_offered_and_veto_does_not_attempt_again() {
    let failure = provider_failure(false, false, None);
    let mut driver = script([AttemptResult::Failed {
        failure: failure.clone(),
        output_started: false,
        tools_interrupted: false,
    }]);
    driver.retry_decisions.push_back(Decision::Stop);
    let driver = Arc::new(Mutex::new(driver));
    let result = run_case(driver.clone(), fresh()).await;
    assert!(matches!(result, Outcome::Failed(_)));
    let driver = driver.lock().await;
    assert_eq!(driver.starts.len(), 1);
    assert_eq!(driver.retries.len(), 1);
    assert_eq!(driver.retries[0].proposed, Decision::Stop);
    assert!(driver.retries[0].fallback_delay_ms > 0);
    let offered = driver
        .events
        .iter()
        .find(|x| x.contains("RetryOffered"))
        .expect("durable retry decision admission");
    assert!(offered.contains("retry_attempt: 2"));
    assert!(offered.contains("fallback_delay_ms:"));
    let attempt_commit = driver
        .events
        .iter()
        .position(|x| x.contains("commit:AttemptStarted"))
        .unwrap();
    let attempt = driver.events.iter().position(|x| x == "attempt").unwrap();
    let offered_commit = driver
        .events
        .iter()
        .position(|x| x.contains("commit:RetryOffered"))
        .unwrap();
    let retry = driver.events.iter().position(|x| x == "retry").unwrap();
    assert!(attempt_commit < attempt && attempt < offered_commit && offered_commit < retry);
    let admitted = driver
        .commits
        .iter()
        .find(|(_, action)| matches!(action, Action::RetryOffered { .. }))
        .unwrap();
    assert_eq!(admitted.0.scheduled_retries, 1);
    assert!(matches!(
        &admitted.0.stage,
        Stage::Deciding {
            retry_attempt: 2,
            proposed: Decision::Stop,
            ..
        }
    ));
    assert!(matches!(
        &admitted.1,
        Action::RetryOffered {
            retry_attempt: 2,
            proposed: Decision::Stop,
            ..
        }
    ));
}

#[tokio::test]
async fn accepted_output_recovery_appends_the_exact_synthetic_text_and_new_assistant_id() {
    let failure = provider_failure(false, true, None);
    let mut driver = script([
        AttemptResult::Failed {
            failure,
            output_started: true,
            tools_interrupted: false,
        },
        AttemptResult::Completed {
            needs_continuation: false,
        },
    ]);
    driver
        .retry_decisions
        .push_back(Decision::Retry { delay_ms: 0.5 });
    let driver = Arc::new(Mutex::new(driver));
    assert!(matches!(
        run_case(driver.clone(), fresh()).await,
        Outcome::Completed {
            needs_continuation: false
        }
    ));
    let driver = driver.lock().await;
    assert_eq!(driver.starts.len(), 2);
    assert_eq!(driver.starts[0].assistant_id, "assistant-1");
    assert_eq!(driver.starts[1].assistant_id, "assistant-next");
    assert_eq!(driver.generated_ids, vec!["assistant-next"]);
    assert_eq!(driver.starts[0].step, driver.starts[1].step);
    assert!(driver.events.iter().any(|x| x.contains("delay_ms: 1")));
    assert!(driver.events.iter().any(|x| x.contains("next: Continue")));
    assert!(driver.events.iter().any(|x| x.contains("The previous response was interrupted. Continue from where you left off without repeating completed content.")));
    let offered = driver
        .events
        .iter()
        .position(|x| x.contains("commit:RetryOffered"))
        .unwrap();
    let retry = driver.events.iter().position(|x| x == "retry").unwrap();
    let scheduled = driver
        .events
        .iter()
        .position(|x| x.contains("commit:RecoveryScheduled"))
        .unwrap();
    let wait = driver.events.iter().position(|x| x == "wait").unwrap();
    let appended = driver
        .events
        .iter()
        .position(|x| x.contains("AppendContinuation"))
        .unwrap();
    let attempt = driver.events.iter().rposition(|x| x == "attempt").unwrap();
    assert!(
        offered < retry
            && retry < scheduled
            && scheduled < wait
            && wait < appended
            && appended < attempt
    );
    let checkpoint = driver
        .commits
        .iter()
        .find(|(_, action)| matches!(action, Action::RecoveryScheduled { .. }))
        .unwrap();
    assert!(matches!(
        &checkpoint.1,
        Action::RecoveryScheduled {
            output_started: true,
            attempt: 2,
            retry_attempt: 2,
            next: opencode_rust::session_step::Next::Continue,
            ..
        }
    ));
}

#[tokio::test]
async fn interrupted_tools_and_terminal_failures_bypass_retry_hook() {
    let driver = script([AttemptResult::Failed {
        failure: provider_failure(true, true, None),
        output_started: true,
        tools_interrupted: true,
    }]);
    let driver = Arc::new(Mutex::new(driver));
    assert!(matches!(
        run_case(driver.clone(), fresh()).await,
        Outcome::Failed(_)
    ));
    assert!(driver.lock().await.retries.is_empty());

    let terminal = Failure {
        code: "PROVIDER_PROTOCOL".to_owned(),
        error: SessionError {
            r#type: "provider.invalid-output".to_owned(),
            message: "PROVIDER_PROTOCOL".to_owned(),
            status: None,
        },
        kind: FailureKind::Terminal,
        retry_after_ms: None,
    };
    let driver = script([AttemptResult::Failed {
        failure: terminal,
        output_started: false,
        tools_interrupted: false,
    }]);
    let driver = Arc::new(Mutex::new(driver));
    assert!(matches!(
        run_case(driver.clone(), fresh()).await,
        Outcome::Failed(_)
    ));
    assert!(driver.lock().await.retries.is_empty());
}

#[tokio::test]
async fn overflow_rebuild_uses_one_new_identity_then_prepares_normally() {
    let overflow = Failure {
        code: "CONTEXT_OVERFLOW".to_owned(),
        error: SessionError {
            r#type: "provider.context-overflow".to_owned(),
            message: "CONTEXT_OVERFLOW".to_owned(),
            status: None,
        },
        kind: FailureKind::ContextOverflow,
        retry_after_ms: None,
    };
    let driver = script([
        AttemptResult::Failed {
            failure: overflow,
            output_started: false,
            tools_interrupted: false,
        },
        AttemptResult::Completed {
            needs_continuation: false,
        },
    ]);
    let driver = Arc::new(Mutex::new(driver));
    let result = run_case(driver.clone(), fresh()).await;
    assert!(matches!(
        result,
        Outcome::Completed {
            needs_continuation: false
        }
    ));
    let driver = driver.lock().await;
    assert_eq!(
        driver
            .events
            .iter()
            .filter(|x| x.as_str() == "compact")
            .count(),
        1
    );
    assert_eq!(driver.retries.len(), 0);
    assert_eq!(driver.starts.len(), 2);
    assert!(driver
        .events
        .iter()
        .any(|x| x.contains("RecoveredOverflow")));
}

#[tokio::test]
async fn overflow_and_scheduled_provider_recovery_use_separate_allowances() {
    let overflow = Failure {
        code: "CONTEXT_OVERFLOW".to_owned(),
        error: SessionError {
            r#type: "provider.context-overflow".to_owned(),
            message: "CONTEXT_OVERFLOW".to_owned(),
            status: None,
        },
        kind: FailureKind::ContextOverflow,
        retry_after_ms: None,
    };
    let driver = script([
        AttemptResult::Failed {
            failure: overflow,
            output_started: false,
            tools_interrupted: false,
        },
        AttemptResult::Failed {
            failure: provider_failure(true, false, None),
            output_started: false,
            tools_interrupted: false,
        },
        AttemptResult::Completed {
            needs_continuation: false,
        },
    ]);
    let driver = Arc::new(Mutex::new(driver));
    assert!(matches!(
        run_case(driver.clone(), fresh()).await,
        Outcome::Completed { .. }
    ));
    let driver = driver.lock().await;
    assert_eq!(driver.starts.len(), 3);
    assert_eq!(driver.retries.len(), 1);
    assert_eq!(
        driver
            .events
            .iter()
            .filter(|x| x.as_str() == "compact")
            .count(),
        1
    );
}

#[tokio::test]
async fn unavailable_and_failed_overflow_recovery_keep_public_outcomes() {
    let overflow = Failure {
        code: "CONTEXT_OVERFLOW".to_owned(),
        error: SessionError {
            r#type: "provider.context-overflow".to_owned(),
            message: "CONTEXT_OVERFLOW".to_owned(),
            status: None,
        },
        kind: FailureKind::ContextOverflow,
        retry_after_ms: None,
    };
    let mut unavailable = script([AttemptResult::Failed {
        failure: overflow.clone(),
        output_started: false,
        tools_interrupted: false,
    }]);
    unavailable.compact_result = false;
    let unavailable = Arc::new(Mutex::new(unavailable));
    assert!(
        matches!(run_case(unavailable.clone(), fresh()).await, Outcome::Failed(Failure { code, .. }) if code == "CONTEXT_OVERFLOW")
    );
    assert!(unavailable.lock().await.retries.is_empty());

    let mut failed = script([AttemptResult::Failed {
        failure: overflow,
        output_started: false,
        tools_interrupted: false,
    }]);
    failed.compact_error = Some("compact-failed".to_owned());
    let failed = Arc::new(Mutex::new(failed));
    assert!(
        matches!(run_case(failed.clone(), fresh()).await, Outcome::DriverFailed(ref error) if error == "compact-failed")
    );
    assert!(failed.lock().await.retries.is_empty());

    let post_output_overflow = Failure {
        code: "CONTEXT_OVERFLOW".to_owned(),
        error: SessionError {
            r#type: "provider.context-overflow".to_owned(),
            message: "CONTEXT_OVERFLOW".to_owned(),
            status: None,
        },
        kind: FailureKind::ContextOverflow,
        retry_after_ms: None,
    };
    let post_output = script([AttemptResult::Failed {
        failure: post_output_overflow,
        output_started: true,
        tools_interrupted: false,
    }]);
    let post_output = Arc::new(Mutex::new(post_output));
    assert!(matches!(
        run_case(post_output.clone(), fresh()).await,
        Outcome::Failed(_)
    ));
    let post_output = post_output.lock().await;
    assert!(post_output.events.iter().all(|x| x != "compact"));
    assert!(post_output.retries.is_empty());
}

#[tokio::test]
async fn callback_errors_are_preserved_and_failed_commit_stops_before_provider() {
    let mut prepare_driver = script([]);
    prepare_driver.prepare_error = Some("prepare-failed".to_owned());
    let prepare_driver = Arc::new(Mutex::new(prepare_driver));
    assert!(
        matches!(run_case(prepare_driver.clone(), fresh()).await, Outcome::DriverFailed(ref e) if e == "prepare-failed")
    );
    assert!(prepare_driver.lock().await.starts.is_empty());

    let mut commit_driver = script([AttemptResult::Completed {
        needs_continuation: false,
    }]);
    commit_driver.commit_error = Some("commit-failed".to_owned());
    let commit_driver = Arc::new(Mutex::new(commit_driver));
    assert!(
        matches!(run_case(commit_driver.clone(), fresh()).await, Outcome::DriverFailed(ref e) if e == "commit-failed")
    );
    assert!(commit_driver.lock().await.starts.is_empty());

    let mut attempt_driver = script([AttemptResult::Completed {
        needs_continuation: false,
    }]);
    attempt_driver.attempt_error = Some("attempt-failed".to_owned());
    let attempt_driver = Arc::new(Mutex::new(attempt_driver));
    assert!(
        matches!(run_case(attempt_driver.clone(), fresh()).await, Outcome::DriverFailed(ref e) if e == "attempt-failed")
    );
    assert!(attempt_driver.lock().await.retries.is_empty());

    let mut retry_driver = script([AttemptResult::Failed {
        failure: provider_failure(true, false, None),
        output_started: false,
        tools_interrupted: false,
    }]);
    retry_driver.retry_error = Some("retry-failed".to_owned());
    let retry_driver = Arc::new(Mutex::new(retry_driver));
    assert!(
        matches!(run_case(retry_driver.clone(), fresh()).await, Outcome::DriverFailed(ref e) if e == "retry-failed")
    );
    assert_eq!(retry_driver.lock().await.starts.len(), 1);

    let mut wait_driver = script([
        AttemptResult::Failed {
            failure: provider_failure(true, false, None),
            output_started: false,
            tools_interrupted: false,
        },
        AttemptResult::Completed {
            needs_continuation: false,
        },
    ]);
    wait_driver.wait_error = Some("wait-failed".to_owned());
    let wait_driver = Arc::new(Mutex::new(wait_driver));
    assert!(
        matches!(run_case(wait_driver.clone(), fresh()).await, Outcome::DriverFailed(ref e) if e == "wait-failed")
    );
    assert_eq!(wait_driver.lock().await.starts.len(), 1);
}

#[tokio::test]
async fn exhausted_physical_limit_skips_prepare_and_attempt() {
    let mut initial = fresh();
    initial.physical_attempts = initial.physical_limit;
    let driver = Arc::new(Mutex::new(script([])));
    assert!(matches!(
        run_case(driver.clone(), initial).await,
        Outcome::LimitExceeded
    ));
    let driver = driver.lock().await;
    assert!(driver.starts.is_empty());
    assert!(!driver.events.contains(&"prepare".to_owned()));
}

async fn interrupt_during_commit(
    fail_commit: bool,
) -> (Outcome<String>, PeriodOutcome<String>, Arc<Mutex<Script>>) {
    let mut script = script([AttemptResult::Completed {
        needs_continuation: false,
    }]);
    script.hold_commit = true;
    if fail_commit {
        script.commit_error = Some("commit-during-cancel".to_owned());
    }
    let driver = Arc::new(Mutex::new(script));
    let entered = driver.lock().await.commit_entered.clone();
    let release = driver.lock().await.commit_release.clone();
    let captured = Arc::new(Mutex::new(None));
    let output = captured.clone();
    let owned = driver.clone();
    let hooks = Hooks {
        started: Arc::new(|_| Box::pin(async {})),
        drain: Arc::new(move |request: DrainRequest| {
            let owned = owned.clone();
            let output = output.clone();
            Box::pin(async move {
                let mut owned = owned.lock().await;
                *output.lock().await = Some(run_step(fresh(), &mut *owned, request.cancel).await);
                Ok(())
            })
        }),
        settled: Arc::new(|_, _| Box::pin(async {})),
    };
    let coordinator = Coordinator::<String>::new(hooks);
    let running = {
        let coordinator = coordinator.clone();
        tokio::spawn(async move { coordinator.run("m3d-commit-cancel").await })
    };
    tokio::time::timeout(std::time::Duration::from_secs(5), entered.notified())
        .await
        .expect("callback entered within bound");
    assert!(
        coordinator
            .interrupt(
                "m3d-commit-cancel",
                Reason::User,
                InterruptOptions {
                    await_settlement: false
                }
            )
            .await
    );
    release.notify_one();
    let period = tokio::time::timeout(std::time::Duration::from_secs(5), running)
        .await
        .expect("coordinator settled within bound")
        .unwrap();
    let result = captured
        .lock()
        .await
        .take()
        .expect("run_step finished after commit settled");
    (result, period, driver)
}

#[tokio::test]
async fn successful_commit_observes_cancellation_before_attempt() {
    let (result, period, driver) = interrupt_during_commit(false).await;
    assert!(matches!(result, Outcome::Interrupted));
    assert!(matches!(period, PeriodOutcome::Interrupted(Reason::User)));
    assert!(driver.lock().await.starts.is_empty());
}

#[tokio::test]
async fn failed_commit_error_wins_over_observed_cancellation_and_is_not_dropped() {
    let (result, period, driver) = interrupt_during_commit(true).await;
    assert!(matches!(result, Outcome::DriverFailed(ref error) if error == "commit-during-cancel"));
    assert!(matches!(period, PeriodOutcome::Interrupted(Reason::User)));
    assert!(driver.lock().await.starts.is_empty());
}

#[tokio::test]
async fn immediate_rebuild_is_separate_from_ten_scheduled_recoveries() {
    let rejection = provider_failure(
        false,
        false,
        Some(opencode_rust::session_step::Rebuild::Full),
    );
    let failure = provider_failure(true, false, None);
    let mut driver = script(
        std::iter::once(AttemptResult::Failed {
            failure: rejection,
            output_started: false,
            tools_interrupted: false,
        })
        .chain((0..10).map(|_| AttemptResult::Failed {
            failure: failure.clone(),
            output_started: false,
            tools_interrupted: false,
        }))
        .chain(std::iter::once(AttemptResult::Completed {
            needs_continuation: false,
        })),
    );
    driver.retry_decisions = (0..10).map(|_| Decision::Retry { delay_ms: 0.0 }).collect();
    let driver = Arc::new(Mutex::new(driver));
    let result = run_case(driver.clone(), fresh()).await;
    assert!(matches!(
        result,
        Outcome::Completed {
            needs_continuation: false
        }
    ));
    let driver = driver.lock().await;
    assert_eq!(driver.starts.len(), 12);
    assert_eq!(
        driver
            .events
            .iter()
            .filter(|x| x.as_str() == "retry")
            .count(),
        10
    );
}

#[tokio::test]
async fn rotate_rebuild_and_repeated_rejection_follow_distinct_public_paths() {
    let rotate = provider_failure(
        false,
        false,
        Some(opencode_rust::session_step::Rebuild::RotateAndFull),
    );
    let rotation = script([
        AttemptResult::Failed {
            failure: rotate,
            output_started: false,
            tools_interrupted: false,
        },
        AttemptResult::Completed {
            needs_continuation: false,
        },
    ]);
    let rotation = Arc::new(Mutex::new(rotation));
    assert!(matches!(
        run_case(rotation.clone(), fresh()).await,
        Outcome::Completed { .. }
    ));
    let rotation = rotation.lock().await;
    assert!(rotation.events.iter().any(|x| x.contains("RotateAndFull")));
    assert!(rotation.retries.is_empty());
    drop(rotation);

    let mut repeated = script([
        AttemptResult::Failed {
            failure: provider_failure(
                false,
                false,
                Some(opencode_rust::session_step::Rebuild::Full),
            ),
            output_started: false,
            tools_interrupted: false,
        },
        AttemptResult::Failed {
            failure: provider_failure(true, true, Some(opencode_rust::session_step::Rebuild::Full)),
            output_started: false,
            tools_interrupted: false,
        },
    ]);
    repeated.retry_decisions.push_back(Decision::Stop);
    let repeated = Arc::new(Mutex::new(repeated));
    assert!(matches!(
        run_case(repeated.clone(), fresh()).await,
        Outcome::Failed(_)
    ));
    let repeated = repeated.lock().await;
    assert_eq!(repeated.starts.len(), 2);
    assert_eq!(repeated.retries.len(), 1);
    assert_eq!(repeated.retries[0].proposed, Decision::Stop);
    assert_eq!(
        repeated
            .events
            .iter()
            .filter(|x| x.contains("Rebuild"))
            .count(),
        1
    );
}

#[tokio::test]
async fn caller_interruption_is_delivered_to_the_run_step_drain() {
    let outcome = Arc::new(Mutex::new(None));
    let seen = outcome.clone();
    let entered = Arc::new(Notify::new());
    let drain_entered = entered.clone();
    let hooks = Hooks {
        started: Arc::new(|_| Box::pin(async {})),
        drain: Arc::new(move |request: DrainRequest| {
            let seen = seen.clone();
            let drain_entered = drain_entered.clone();
            Box::pin(async move {
                let mut driver = script([AttemptResult::Completed {
                    needs_continuation: false,
                }]);
                driver.hold_attempt_for_cancel = true;
                driver.entered = drain_entered.clone();
                let result = run_step(fresh(), &mut driver, request.cancel).await;
                *seen.lock().await = Some(result);
                Ok(())
            })
        }),
        settled: Arc::new(|_, _| Box::pin(async {})),
    };
    let coordinator = Coordinator::<String>::new(hooks);
    let key = "m3d-cancel";
    let running = {
        let coordinator = coordinator.clone();
        tokio::spawn(async move { coordinator.run(key).await })
    };
    tokio::time::timeout(std::time::Duration::from_secs(5), entered.notified())
        .await
        .expect("callback entered within bound");
    let accepted = coordinator
        .interrupt(
            key,
            Reason::User,
            InterruptOptions {
                await_settlement: true,
            },
        )
        .await;
    assert!(accepted);
    assert!(matches!(
        tokio::time::timeout(std::time::Duration::from_secs(5), running)
            .await
            .expect("coordinator settled within bound")
            .unwrap(),
        PeriodOutcome::Interrupted(Reason::User)
    ));
    assert!(matches!(
        outcome.lock().await.as_ref(),
        Some(Outcome::Interrupted)
    ));
}

#[tokio::test]
async fn cancellation_after_noncommit_ok_also_stops_before_any_followup_action() {
    let entered = Arc::new(Notify::new());
    let outcome = Arc::new(Mutex::new(None));
    let driver = Arc::new(Mutex::new(script([AttemptResult::Completed {
        needs_continuation: false,
    }])));
    {
        let mut driver = driver.lock().await;
        driver.hold_attempt_for_cancel = true;
        driver.attempt_error_after_cancel = false;
        driver.entered = entered.clone();
    }
    let captured = outcome.clone();
    let owned = driver.clone();
    let hooks = Hooks {
        started: Arc::new(|_| Box::pin(async {})),
        drain: Arc::new(move |request: DrainRequest| {
            let captured = captured.clone();
            let owned = owned.clone();
            Box::pin(async move {
                let mut owned = owned.lock().await;
                *captured.lock().await = Some(run_step(fresh(), &mut *owned, request.cancel).await);
                Ok(())
            })
        }),
        settled: Arc::new(|_, _| Box::pin(async {})),
    };
    let coordinator = Coordinator::<String>::new(hooks);
    let running = {
        let coordinator = coordinator.clone();
        tokio::spawn(async move { coordinator.run("m3d-cancel-ok").await })
    };
    tokio::time::timeout(std::time::Duration::from_secs(5), entered.notified())
        .await
        .expect("callback entered within bound");
    assert!(
        coordinator
            .interrupt(
                "m3d-cancel-ok",
                Reason::User,
                InterruptOptions {
                    await_settlement: false
                }
            )
            .await
    );
    assert!(matches!(
        tokio::time::timeout(std::time::Duration::from_secs(5), running)
            .await
            .expect("coordinator settled within bound")
            .unwrap(),
        PeriodOutcome::Interrupted(Reason::User)
    ));
    assert!(matches!(
        outcome.lock().await.as_ref(),
        Some(Outcome::Interrupted)
    ));
    assert_eq!(
        driver.lock().await.events.last().map(String::as_str),
        Some("attempt")
    );
}

#[tokio::test]
async fn cancellation_waits_for_retry_callback_cleanup_and_starts_no_wait_or_attempt() {
    let mut driver = script([AttemptResult::Failed {
        failure: provider_failure(true, false, None),
        output_started: false,
        tools_interrupted: false,
    }]);
    driver.hold_retry_for_cancel = true;
    let driver = Arc::new(Mutex::new(driver));
    let entered = driver.lock().await.entered.clone();
    let captured = Arc::new(Mutex::new(None));
    let output = captured.clone();
    let owned = driver.clone();
    let hooks = Hooks {
        started: Arc::new(|_| Box::pin(async {})),
        drain: Arc::new(move |request: DrainRequest| {
            let output = output.clone();
            let owned = owned.clone();
            Box::pin(async move {
                let mut owned = owned.lock().await;
                *output.lock().await = Some(run_step(fresh(), &mut *owned, request.cancel).await);
                Ok(())
            })
        }),
        settled: Arc::new(|_, _| Box::pin(async {})),
    };
    let coordinator = Coordinator::<String>::new(hooks);
    let running = {
        let coordinator = coordinator.clone();
        tokio::spawn(async move { coordinator.run("m3d-retry-cancel").await })
    };
    tokio::time::timeout(std::time::Duration::from_secs(5), entered.notified())
        .await
        .expect("callback entered within bound");
    assert!(
        coordinator
            .interrupt(
                "m3d-retry-cancel",
                Reason::User,
                InterruptOptions {
                    await_settlement: false
                }
            )
            .await
    );
    assert!(matches!(
        tokio::time::timeout(std::time::Duration::from_secs(5), running)
            .await
            .expect("coordinator settled within bound")
            .unwrap(),
        PeriodOutcome::Interrupted(Reason::User)
    ));
    assert!(matches!(
        captured.lock().await.as_ref(),
        Some(Outcome::Interrupted)
    ));
    let driver = driver.lock().await;
    assert_eq!(driver.events.last().map(String::as_str), Some("retry"));
    assert_eq!(driver.starts.len(), 1);
    assert!(driver.waits.is_empty());
}
