//! Durable orchestration of one logical model Step.
use crate::session_execution::CancelSignal;
use std::future::Future;
use std::pin::Pin;

pub type CallbackFuture<'a, T> = Pin<Box<dyn Future<Output = T> + Send + 'a>>;
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ModelRef {
    pub id: String,
    pub provider_id: String,
    pub variant: Option<String>,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Scope {
    pub session_id: String,
    pub agent: String,
    pub model: ModelRef,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct SessionError {
    pub r#type: String,
    pub message: String,
    pub status: Option<u16>,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Rebuild {
    Full,
    RotateAndFull,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum PrepareMode {
    Normal,
    Full,
    RotateAndFull,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum FailureKind {
    Provider {
        retryable: bool,
        interrupted_stream: bool,
        rejection: Option<Rebuild>,
    },
    ContextOverflow,
    Terminal,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Failure {
    pub code: String,
    pub error: SessionError,
    pub kind: FailureKind,
    pub retry_after_ms: Option<u64>,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum AttemptResult {
    Completed {
        needs_continuation: bool,
    },
    Failed {
        failure: Failure,
        output_started: bool,
        tools_interrupted: bool,
    },
}
#[derive(Clone, Debug, PartialEq)]
pub enum Decision {
    Stop,
    Retry { delay_ms: f64 },
}
#[derive(Clone, Debug, PartialEq)]
pub struct RetryInput {
    pub scope: Scope,
    pub error: SessionError,
    pub attempt: u32,
    pub proposed: Decision,
    pub fallback_delay_ms: u64,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct AttemptInput {
    pub scope: Scope,
    pub step: u64,
    pub attempt: u32,
    pub physical_attempt: u64,
    pub assistant_id: String,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Next {
    Retry,
    Continue,
}
#[derive(Clone, Debug, PartialEq)]
pub enum Stage {
    Ready {
        mode: PrepareMode,
    },
    InFlight,
    Deciding {
        failure: Failure,
        output_started: bool,
        retry_attempt: u32,
        proposed: Decision,
        fallback_delay_ms: u64,
    },
    Waiting {
        at_ms: u64,
        delay_ms: u64,
        next: Next,
    },
    Finished {
        needs_continuation: bool,
    },
    Failed {
        failure: Failure,
    },
}
#[derive(Clone, Debug, PartialEq)]
pub struct State {
    pub scope: Scope,
    pub step: u64,
    pub assistant_id: String,
    pub attempts: u32,
    pub physical_attempts: u64,
    pub physical_limit: u64,
    pub scheduled_retries: u32,
    pub full_rebuild_used: bool,
    pub overflow_rebuild_used: bool,
    pub stage: Stage,
}
#[derive(Clone, Debug, PartialEq)]
pub enum Action {
    AttemptStarted {
        input: AttemptInput,
    },
    Rebuild {
        mode: PrepareMode,
    },
    RecoveredOverflow,
    RetryOffered {
        failure: Failure,
        output_started: bool,
        retry_attempt: u32,
        proposed: Decision,
        fallback_delay_ms: u64,
    },
    RecoveryScheduled {
        failure: Failure,
        output_started: bool,
        attempt: u32,
        retry_attempt: u32,
        delay_ms: u64,
        at_ms: u64,
        next: Next,
    },
    AppendContinuation {
        text: String,
        assistant_id: String,
    },
    Completed {
        needs_continuation: bool,
    },
    Failed {
        failure: Failure,
        output_started: bool,
    },
}
#[derive(Clone, Debug, PartialEq)]
pub enum Outcome<E> {
    Completed { needs_continuation: bool },
    Failed(Failure),
    DriverFailed(E),
    Interrupted,
    LimitExceeded,
}
pub trait Driver: Send {
    type Error: Send + 'static;
    fn now_ms(&self) -> u64;
    fn new_assistant_id(&mut self) -> String;
    fn prepare(
        &mut self,
        scope: Scope,
        mode: PrepareMode,
        cancel: CancelSignal,
    ) -> CallbackFuture<'_, Result<(), Self::Error>>;
    fn attempt(
        &mut self,
        input: AttemptInput,
        cancel: CancelSignal,
    ) -> CallbackFuture<'_, Result<AttemptResult, Self::Error>>;
    fn retry(
        &mut self,
        input: RetryInput,
        cancel: CancelSignal,
    ) -> CallbackFuture<'_, Result<Decision, Self::Error>>;
    fn compact(
        &mut self,
        scope: Scope,
        cancel: CancelSignal,
    ) -> CallbackFuture<'_, Result<bool, Self::Error>>;
    fn commit(
        &mut self,
        state: State,
        action: Action,
    ) -> CallbackFuture<'_, Result<(), Self::Error>>;
    fn wait_until(
        &mut self,
        at_ms: u64,
        cancel: CancelSignal,
    ) -> CallbackFuture<'_, Result<(), Self::Error>>;
}
const CONTINUATION: &str = "The previous response was interrupted. Continue from where you left off without repeating completed content.";

pub async fn run_step<D: Driver>(
    mut state: State,
    driver: &mut D,
    cancel: CancelSignal,
) -> Outcome<D::Error> {
    // Commit is deliberately awaited without racing the cancellation signal.
    macro_rules! commit {
        ($action:expr) => {{
            if let Err(error) = driver.commit(state.clone(), $action).await {
                return Outcome::DriverFailed(error);
            }
            if cancel.is_cancelled() {
                return Outcome::Interrupted;
            }
        }};
    }
    macro_rules! callback {
        ($call:expr) => {{
            let result = $call.await;
            if cancel.is_cancelled() {
                return Outcome::Interrupted;
            }
            match result {
                Ok(value) => value,
                Err(error) => return Outcome::DriverFailed(error),
            }
        }};
    }
    loop {
        match state.stage.clone() {
            Stage::Finished { needs_continuation } => {
                return Outcome::Completed { needs_continuation }
            }
            Stage::Failed { failure } => return Outcome::Failed(failure),
            _ => {}
        }
        if cancel.is_cancelled() {
            return Outcome::Interrupted;
        }
        if let Stage::Deciding {
            failure,
            output_started,
            retry_attempt,
            proposed,
            fallback_delay_ms,
        } = state.stage.clone()
        {
            let decision = callback!(driver.retry(
                RetryInput {
                    scope: state.scope.clone(),
                    error: failure.error.clone(),
                    attempt: retry_attempt,
                    proposed,
                    fallback_delay_ms
                },
                cancel.clone()
            ));
            if let Decision::Retry { delay_ms } = decision {
                let delay_ms = if delay_ms.is_finite() && delay_ms >= 0.0 {
                    if delay_ms.ceil() >= u64::MAX as f64 {
                        return Outcome::LimitExceeded;
                    }
                    delay_ms.ceil() as u64
                } else {
                    fallback_delay_ms
                };
                let Some(at_ms) = driver.now_ms().checked_add(delay_ms) else {
                    return Outcome::LimitExceeded;
                };
                let Some(attempt) = state.attempts.checked_add(1) else {
                    return Outcome::LimitExceeded;
                };
                let next = if output_started {
                    Next::Continue
                } else {
                    Next::Retry
                };
                state.stage = Stage::Waiting {
                    at_ms,
                    delay_ms,
                    next: next.clone(),
                };
                commit!(Action::RecoveryScheduled {
                    failure,
                    output_started,
                    attempt,
                    retry_attempt,
                    delay_ms,
                    at_ms,
                    next
                });
                continue;
            }
            state.stage = Stage::Failed {
                failure: failure.clone(),
            };
            commit!(Action::Failed {
                failure: failure.clone(),
                output_started
            });
            return Outcome::Failed(failure);
        }
        if state.physical_attempts >= state.physical_limit {
            return Outcome::LimitExceeded;
        }
        // An abandoned admitted attempt cannot spend another ordinary recovery
        // after all ten decisions. Waiting decisions and immediate rebuilds
        // still retain their separately admitted work.
        if matches!(state.stage, Stage::InFlight) && state.scheduled_retries >= 10 {
            return Outcome::LimitExceeded;
        }
        if let Stage::Waiting { at_ms, next, .. } = state.stage.clone() {
            callback!(driver.wait_until(at_ms, cancel.clone()));
            state.stage = Stage::Ready {
                mode: PrepareMode::Normal,
            };
            if next == Next::Continue {
                state.assistant_id = driver.new_assistant_id();
                commit!(Action::AppendContinuation {
                    text: CONTINUATION.into(),
                    assistant_id: state.assistant_id.clone()
                });
            }
        }
        let mode = match &state.stage {
            Stage::Ready { mode } => mode.clone(),
            _ => PrepareMode::Normal,
        };
        let Some(attempts) = state.attempts.checked_add(1) else {
            return Outcome::LimitExceeded;
        };
        let Some(physical) = state.physical_attempts.checked_add(1) else {
            return Outcome::LimitExceeded;
        };
        callback!(driver.prepare(state.scope.clone(), mode, cancel.clone()));
        state.attempts = attempts;
        state.physical_attempts = physical;
        state.stage = Stage::InFlight;
        let input = AttemptInput {
            scope: state.scope.clone(),
            step: state.step,
            attempt: attempts,
            physical_attempt: physical,
            assistant_id: state.assistant_id.clone(),
        };
        commit!(Action::AttemptStarted {
            input: input.clone()
        });
        let (failure, output_started, tools_interrupted) =
            match callback!(driver.attempt(input, cancel.clone())) {
                AttemptResult::Completed { needs_continuation } => {
                    state.stage = Stage::Finished { needs_continuation };
                    commit!(Action::Completed { needs_continuation });
                    return Outcome::Completed { needs_continuation };
                }
                AttemptResult::Failed {
                    failure,
                    output_started,
                    tools_interrupted,
                } => (failure, output_started, tools_interrupted),
            };
        let mut proposal = false;
        let mut offer = !tools_interrupted;
        match &failure.kind {
            FailureKind::Terminal => offer = false,
            FailureKind::ContextOverflow => {
                offer = false;
                if !output_started
                    && !state.overflow_rebuild_used
                    && !tools_interrupted
                    && callback!(driver.compact(state.scope.clone(), cancel.clone()))
                {
                    state.overflow_rebuild_used = true;
                    state.assistant_id = driver.new_assistant_id();
                    state.stage = Stage::Ready {
                        mode: PrepareMode::Normal,
                    };
                    commit!(Action::RecoveredOverflow);
                    continue;
                }
            }
            FailureKind::Provider {
                retryable,
                interrupted_stream,
                rejection,
            } => {
                if !output_started && !state.full_rebuild_used && !tools_interrupted {
                    if let Some(rebuild) = rejection {
                        let mode = match rebuild {
                            Rebuild::Full => PrepareMode::Full,
                            Rebuild::RotateAndFull => PrepareMode::RotateAndFull,
                        };
                        state.full_rebuild_used = true;
                        state.stage = Stage::Ready { mode: mode.clone() };
                        commit!(Action::Rebuild { mode });
                        continue;
                    }
                }
                proposal = !(rejection.is_some() && state.full_rebuild_used)
                    && (*retryable || output_started && *interrupted_stream);
            }
        }
        if offer && state.scheduled_retries < 10 {
            state.scheduled_retries += 1;
            let base = scheduled_delay(state.scheduled_retries);
            let fallback_delay_ms = base.max(failure.retry_after_ms.unwrap_or(0).min(900000));
            let proposed = if proposal {
                Decision::Retry {
                    delay_ms: fallback_delay_ms as f64,
                }
            } else {
                Decision::Stop
            };
            let retry_attempt = state.scheduled_retries + 1;
            state.stage = Stage::Deciding {
                failure: failure.clone(),
                output_started,
                retry_attempt,
                proposed: proposed.clone(),
                fallback_delay_ms,
            };
            commit!(Action::RetryOffered {
                failure,
                output_started,
                retry_attempt,
                proposed,
                fallback_delay_ms
            });
            continue;
        }
        state.stage = Stage::Failed {
            failure: failure.clone(),
        };
        commit!(Action::Failed {
            failure: failure.clone(),
            output_started
        });
        return Outcome::Failed(failure);
    }
}

pub fn scheduled_delay(attempt: u32) -> u64 {
    let random = std::fs::File::open("/dev/urandom")
        .ok()
        .and_then(|mut file| {
            let mut bytes = [0; 8];
            std::io::Read::read_exact(&mut file, &mut bytes)
                .ok()
                .map(|()| u64::from_ne_bytes(bytes))
        })
        .unwrap_or_else(|| {
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap_or_default()
                .as_millis() as u64
        });
    let base = (2000u64.saturating_mul(1u64 << (attempt - 1).min(10))).min(10000) as f64;
    (base * (0.8 + 0.4 * random as f64 / u64::MAX as f64)).ceil() as u64
}
