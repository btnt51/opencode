use std::collections::{BTreeMap, BTreeSet};
use std::future::Future;
use std::pin::Pin;
use std::sync::{Arc, Mutex};
use tokio::sync::watch;

pub type CallbackFuture<T> = Pin<Box<dyn Future<Output = T> + Send + 'static>>;
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Scope {
    Input,
    Steer,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Reason {
    User,
    Inactivity,
    Shutdown,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Outcome<E> {
    Succeeded,
    Failed(E),
    Interrupted(Reason),
}
pub struct InterruptOptions {
    pub await_settlement: bool,
}
#[derive(Clone)]
pub struct CancelSignal {
    state: watch::Receiver<bool>,
}
impl CancelSignal {
    pub fn channel() -> (watch::Sender<bool>, Self) {
        let (send, state) = watch::channel(false);
        (send, Self { state })
    }
    pub fn is_cancelled(&self) -> bool {
        *self.state.borrow()
    }
    pub async fn cancelled(&self) {
        let mut state = self.state.clone();
        while !*state.borrow_and_update() {
            if state.changed().await.is_err() {
                std::future::pending::<()>().await;
            }
        }
    }
}
pub struct DrainRequest {
    pub session_id: String,
    pub force: bool,
    pub scope: Scope,
    pub cancel: CancelSignal,
}
pub struct Hooks<E> {
    pub started: Arc<dyn Fn(String) -> CallbackFuture<()> + Send + Sync>,
    pub drain: Arc<dyn Fn(DrainRequest) -> CallbackFuture<Result<(), E>> + Send + Sync>,
    pub settled: Arc<dyn Fn(String, Outcome<E>) -> CallbackFuture<()> + Send + Sync>,
}
impl<E> Clone for Hooks<E> {
    fn clone(&self) -> Self {
        Self {
            started: self.started.clone(),
            drain: self.drain.clone(),
            settled: self.settled.clone(),
        }
    }
}
struct Period<E> {
    done: watch::Sender<Option<Outcome<E>>>,
    cancel: watch::Sender<bool>,
    pending: Option<Scope>,
    reason: Option<Reason>,
    settling: bool,
}
struct Shared<E> {
    hooks: Hooks<E>,
    periods: Mutex<BTreeMap<String, Period<E>>>,
}
pub struct Coordinator<E> {
    shared: Arc<Shared<E>>,
}
impl<E> Clone for Coordinator<E> {
    fn clone(&self) -> Self {
        Self {
            shared: self.shared.clone(),
        }
    }
}
impl<E: Clone + Send + Sync + 'static> Coordinator<E> {
    pub fn new(hooks: Hooks<E>) -> Self {
        Self {
            shared: Arc::new(Shared {
                hooks,
                periods: Mutex::new(BTreeMap::new()),
            }),
        }
    }
    fn start(
        &self,
        periods: &mut BTreeMap<String, Period<E>>,
        key: String,
        force: bool,
        scope: Scope,
    ) -> watch::Receiver<Option<Outcome<E>>> {
        let (done, receive) = watch::channel(None);
        let (cancel, signal) = watch::channel(false);
        periods.insert(
            key.clone(),
            Period {
                done,
                cancel,
                pending: None,
                reason: None,
                settling: false,
            },
        );
        let owner = self.clone();
        tokio::spawn(async move {
            owner
                .own(key, force, scope, CancelSignal { state: signal })
                .await;
        });
        receive
    }
    async fn own(self, key: String, mut force: bool, mut scope: Scope, cancel: CancelSignal) {
        (self.shared.hooks.started)(key.clone()).await;
        let outcome = loop {
            let interrupted = {
                let mut periods = self.shared.periods.lock().unwrap();
                let period = periods.get_mut(&key).unwrap();
                if period.reason.is_some() {
                    period.settling = true;
                }
                period.reason
            };
            if let Some(reason) = interrupted {
                break Outcome::Interrupted(reason);
            }
            let result = (self.shared.hooks.drain)(DrainRequest {
                session_id: key.clone(),
                force,
                scope,
                cancel: cancel.clone(),
            })
            .await;
            let next = {
                let mut periods = self.shared.periods.lock().unwrap();
                let period = periods.get_mut(&key).unwrap();
                let outcome = if let Some(reason) = period.reason {
                    Some(Outcome::Interrupted(reason))
                } else if let Err(error) = result {
                    Some(Outcome::Failed(error))
                } else {
                    None
                };
                if let Some(outcome) = outcome {
                    period.settling = true;
                    Err(outcome)
                } else if let Some(next) = period.pending.take() {
                    Ok(next)
                } else {
                    period.settling = true;
                    Err(Outcome::Succeeded)
                }
            };
            match next {
                Ok(next) => {
                    force = false;
                    scope = next;
                    tokio::task::yield_now().await;
                }
                Err(outcome) => break outcome,
            }
        };
        (self.shared.hooks.settled)(key.clone(), outcome.clone()).await;
        let mut periods = self.shared.periods.lock().unwrap();
        let period = periods.remove(&key).unwrap();
        if let Some(scope) = period.pending {
            self.start(&mut periods, key, false, scope);
        }
        period.done.send_replace(Some(outcome));
    }
    pub async fn run(&self, key: &str) -> Outcome<E> {
        loop {
            let (receive, stopping) = {
                let mut periods = self.shared.periods.lock().unwrap();
                match periods.get(key) {
                    Some(period) => (period.done.subscribe(), period.reason.is_some()),
                    None => (
                        self.start(&mut periods, key.to_owned(), true, Scope::Input),
                        false,
                    ),
                }
            };
            let outcome = wait(receive).await;
            if !stopping {
                return outcome;
            }
        }
    }
    pub async fn wake(&self, key: &str, scope: Scope) {
        let mut periods = self.shared.periods.lock().unwrap();
        if let Some(period) = periods.get_mut(key) {
            period.pending = Some(if period.pending == Some(Scope::Input) {
                Scope::Input
            } else {
                scope
            });
            return;
        }
        self.start(&mut periods, key.to_owned(), false, scope);
    }
    pub async fn interrupt(&self, key: &str, reason: Reason, options: InterruptOptions) -> bool {
        let (accepted, receive) = {
            let mut periods = self.shared.periods.lock().unwrap();
            let Some(period) = periods.get_mut(key) else {
                return false;
            };
            let accepted = !period.settling && period.reason.is_none();
            if accepted || period.settling {
                period.pending = None;
            }
            if accepted {
                period.reason = Some(reason);
                period.cancel.send_replace(true);
            }
            (accepted, period.done.subscribe())
        };
        if options.await_settlement {
            wait(receive).await;
        }
        accepted
    }
    pub async fn await_idle(&self, key: &str) {
        loop {
            let receive = self
                .shared
                .periods
                .lock()
                .unwrap()
                .get(key)
                .map(|period| period.done.subscribe());
            let Some(receive) = receive else {
                return;
            };
            wait(receive).await;
        }
    }
    pub async fn active(&self) -> BTreeSet<String> {
        self.shared
            .periods
            .lock()
            .unwrap()
            .keys()
            .cloned()
            .collect()
    }
    pub async fn is_active(&self, key: &str) -> bool {
        self.shared.periods.lock().unwrap().contains_key(key)
    }
}
async fn wait<E: Clone>(mut receive: watch::Receiver<Option<Outcome<E>>>) -> Outcome<E> {
    loop {
        if let Some(outcome) = receive.borrow_and_update().clone() {
            return outcome;
        }
        receive
            .changed()
            .await
            .expect("owned period retains settlement sender");
    }
}
