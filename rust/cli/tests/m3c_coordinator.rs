use std::future::Future;
use std::sync::{
    atomic::{AtomicUsize, Ordering},
    Arc, Mutex,
};
use std::time::Duration;

use opencode_rust::session_execution::{Coordinator, DrainRequest, Hooks, Outcome, Reason, Scope};
use tokio::sync::{mpsc, Barrier, Notify};

fn assert_send<T: Send>(_: &T) {}

async fn phase<T>(future: impl Future<Output = T>, name: &str) -> T {
    tokio::time::timeout(Duration::from_secs(5), future)
        .await
        .unwrap_or_else(|_| panic!("timed out during {name}"))
}

fn assert_traits<T: Copy + Clone + std::fmt::Debug + PartialEq + Eq>() {}

fn assert_outcome_traits<T: Clone + std::fmt::Debug + PartialEq + Eq>() {}

#[derive(Clone, Debug, PartialEq, Eq)]
struct PublicError {
    code: &'static str,
    detail: String,
}

#[test]
fn construction_outside_runtime_is_inert_and_public_traits_are_available() {
    let callbacks = Arc::new(AtomicUsize::new(0));
    let hooks = Hooks {
        started: {
            let callbacks = callbacks.clone();
            Arc::new(move |_| {
                let callbacks = callbacks.clone();
                Box::pin(async move {
                    callbacks.fetch_add(1, Ordering::SeqCst);
                })
            })
        },
        drain: {
            let callbacks = callbacks.clone();
            Arc::new(move |_: DrainRequest| {
                let callbacks = callbacks.clone();
                Box::pin(async move {
                    callbacks.fetch_add(1, Ordering::SeqCst);
                    Ok(())
                })
            })
        },
        settled: {
            let callbacks = callbacks.clone();
            Arc::new(move |_, _| {
                let callbacks = callbacks.clone();
                Box::pin(async move {
                    callbacks.fetch_add(1, Ordering::SeqCst);
                })
            })
        },
    };
    let coordinator = Coordinator::<String>::new(hooks.clone());
    let cloned = coordinator.clone();
    drop(cloned);
    drop(coordinator);

    assert_eq!(callbacks.load(Ordering::SeqCst), 0);
    assert_traits::<Scope>();
    assert_traits::<Reason>();
    assert_outcome_traits::<Outcome<String>>();
}

#[tokio::test]
async fn same_key_joiners_share_outcome_and_ownership_through_settlement() {
    let started_entered = Arc::new(Notify::new());
    let started_release = Arc::new(Notify::new());
    let drain_entered = Arc::new(Notify::new());
    let drain_release = Arc::new(Notify::new());
    let settled_entered = Arc::new(Notify::new());
    let settled_release = Arc::new(Notify::new());
    let starts = Arc::new(AtomicUsize::new(0));
    let settlements = Arc::new(AtomicUsize::new(0));
    let requests = Arc::new(Mutex::new(Vec::<(bool, Scope)>::new()));

    let hooks = Hooks {
        started: {
            let entered = started_entered.clone();
            let release = started_release.clone();
            let starts = starts.clone();
            Arc::new(move |_| {
                let entered = entered.clone();
                let release = release.clone();
                let starts = starts.clone();
                Box::pin(async move {
                    starts.fetch_add(1, Ordering::SeqCst);
                    entered.notify_one();
                    release.notified().await;
                })
            })
        },
        drain: {
            let entered = drain_entered.clone();
            let release = drain_release.clone();
            let requests = requests.clone();
            Arc::new(move |request: DrainRequest| {
                let entered = entered.clone();
                let release = release.clone();
                let requests = requests.clone();
                Box::pin(async move {
                    requests
                        .lock()
                        .unwrap()
                        .push((request.force, request.scope));
                    entered.notify_one();
                    release.notified().await;
                    Ok(())
                })
            })
        },
        settled: {
            let entered = settled_entered.clone();
            let release = settled_release.clone();
            let settlements = settlements.clone();
            Arc::new(move |_, _| {
                let entered = entered.clone();
                let release = release.clone();
                let settlements = settlements.clone();
                Box::pin(async move {
                    settlements.fetch_add(1, Ordering::SeqCst);
                    entered.notify_one();
                    release.notified().await;
                })
            })
        },
    };

    let coordinator = Coordinator::<String>::new(hooks);
    let clone = coordinator.clone();
    fn assert_send_sync<T: Send + Sync>() {}
    assert_send_sync::<Coordinator<String>>();

    let unpolled = coordinator.run("unpolled");
    assert_send(&unpolled);
    drop(unpolled);
    assert!(coordinator.active().await.is_empty());

    let owner_coordinator = coordinator.clone();
    let owner = tokio::spawn(async move { owner_coordinator.run("same").await });
    phase(started_entered.notified(), "same-key startup entry").await;
    assert!(clone.is_active("same").await);
    assert!(clone.active().await.contains("same"));

    let mut joiner = Box::pin(clone.run("same"));
    assert_send(&joiner);
    assert!(tokio::time::timeout(Duration::from_millis(10), &mut joiner)
        .await
        .is_err());
    drop(owner);

    started_release.notify_one();
    phase(drain_entered.notified(), "same-key drain entry").await;
    assert_eq!(*requests.lock().unwrap(), vec![(true, Scope::Input)]);
    assert!(!clone.is_active("different").await);

    drain_release.notify_one();
    phase(settled_entered.notified(), "same-key settlement entry").await;
    assert!(clone.is_active("same").await);
    assert_eq!(starts.load(Ordering::SeqCst), 1);
    assert_eq!(settlements.load(Ordering::SeqCst), 1);
    settled_release.notify_one();

    assert_eq!(
        phase(joiner, "same-key joiner outcome").await,
        Outcome::Succeeded
    );
    assert!(clone.active().await.is_empty());
}

#[tokio::test]
async fn interrupt_is_acknowledged_before_cleanup_and_settlement() {
    let drain_entered = Arc::new(Notify::new());
    let drain_release = Arc::new(Notify::new());
    let settled_entered = Arc::new(Notify::new());
    let settled_release = Arc::new(Notify::new());
    let hooks = Hooks {
        started: Arc::new(|_| Box::pin(async {})),
        drain: {
            let entered = drain_entered.clone();
            let release = drain_release.clone();
            Arc::new(move |request: DrainRequest| {
                let entered = entered.clone();
                let release = release.clone();
                Box::pin(async move {
                    entered.notify_one();
                    request.cancel.cancelled().await;
                    release.notified().await;
                    Ok(())
                })
            })
        },
        settled: {
            let entered = settled_entered.clone();
            let release = settled_release.clone();
            Arc::new(move |_, _| {
                let entered = entered.clone();
                let release = release.clone();
                Box::pin(async move {
                    entered.notify_one();
                    release.notified().await;
                })
            })
        },
    };
    let coordinator = Coordinator::<String>::new(hooks);
    let running_coordinator = coordinator.clone();
    let running = tokio::spawn(async move { running_coordinator.run("cancel").await });
    phase(drain_entered.notified(), "interrupt drain entry").await;

    assert!(
        coordinator
            .interrupt(
                "cancel",
                Reason::User,
                opencode_rust::session_execution::InterruptOptions {
                    await_settlement: false,
                },
            )
            .await
    );
    assert!(coordinator.is_active("cancel").await);
    drain_release.notify_one();
    phase(settled_entered.notified(), "interrupt settlement entry").await;
    let mut settlement_interrupt = tokio::spawn({
        let coordinator = coordinator.clone();
        async move {
            coordinator
                .interrupt(
                    "cancel",
                    Reason::Inactivity,
                    opencode_rust::session_execution::InterruptOptions {
                        await_settlement: true,
                    },
                )
                .await
        }
    });
    assert!(
        tokio::time::timeout(Duration::from_millis(10), &mut settlement_interrupt)
            .await
            .is_err()
    );
    settled_release.notify_one();
    assert!(!phase(settlement_interrupt, "settlement interrupt result")
        .await
        .unwrap());
    assert_eq!(
        phase(running, "interrupted owner outcome").await.unwrap(),
        Outcome::Interrupted(Reason::User)
    );
}

#[tokio::test]
async fn aborting_a_polled_waiter_does_not_cancel_owned_work_and_await_idle_starts_nothing() {
    let starts = Arc::new(AtomicUsize::new(0));
    let drain_entered = Arc::new(Notify::new());
    let drain_release = Arc::new(Notify::new());
    let settled_entered = Arc::new(Notify::new());
    let settled_release = Arc::new(Notify::new());
    let cancellation_after_cleanup = Arc::new(Mutex::new(None));
    let signal = Arc::new(Mutex::new(None));
    let hooks = Hooks {
        started: {
            let starts = starts.clone();
            Arc::new(move |_| {
                let starts = starts.clone();
                Box::pin(async move {
                    starts.fetch_add(1, Ordering::SeqCst);
                })
            })
        },
        drain: {
            let entered = drain_entered.clone();
            let release = drain_release.clone();
            let cancelled = cancellation_after_cleanup.clone();
            let signal = signal.clone();
            Arc::new(move |request: DrainRequest| {
                let entered = entered.clone();
                let release = release.clone();
                let cancelled = cancelled.clone();
                let signal = signal.clone();
                Box::pin(async move {
                    *signal.lock().unwrap() = Some(request.cancel.clone());
                    entered.notify_one();
                    release.notified().await;
                    *cancelled.lock().unwrap() = Some(request.cancel.is_cancelled());
                    Ok(())
                })
            })
        },
        settled: {
            let entered = settled_entered.clone();
            let release = settled_release.clone();
            Arc::new(move |_, _| {
                let entered = entered.clone();
                let release = release.clone();
                Box::pin(async move {
                    entered.notify_one();
                    release.notified().await;
                })
            })
        },
    };
    let coordinator = Coordinator::<String>::new(hooks);

    phase(coordinator.await_idle("idle-only"), "idle-only wait").await;
    assert!(coordinator.active().await.is_empty());
    assert_eq!(starts.load(Ordering::SeqCst), 0);

    let run_coordinator = coordinator.clone();
    let waiter = tokio::spawn(async move { run_coordinator.run("owned").await });
    phase(drain_entered.notified(), "owned drain entry").await;
    let retained = signal.lock().unwrap().clone().unwrap();
    let mut cancelled_wait = Box::pin(retained.cancelled());
    assert!(
        tokio::time::timeout(Duration::from_millis(10), &mut cancelled_wait)
            .await
            .is_err()
    );
    drop(cancelled_wait);
    assert!(!retained.is_cancelled());

    let unpolled_wake = coordinator.wake("owned", Scope::Steer);
    drop(unpolled_wake);
    let unpolled_interrupt = coordinator.interrupt(
        "owned",
        Reason::User,
        opencode_rust::session_execution::InterruptOptions {
            await_settlement: false,
        },
    );
    drop(unpolled_interrupt);
    assert!(!retained.is_cancelled());
    assert!(coordinator.is_active("owned").await);
    waiter.abort();
    assert!(waiter.await.unwrap_err().is_cancelled());
    assert!(coordinator.is_active("owned").await);

    drain_release.notify_one();
    phase(settled_entered.notified(), "owned settlement entry").await;
    assert_eq!(*cancellation_after_cleanup.lock().unwrap(), Some(false));
    assert!(!retained.is_cancelled());
    assert!(coordinator.is_active("owned").await);
    settled_release.notify_one();
    phase(
        coordinator.await_idle("owned"),
        "owned wait after settlement",
    )
    .await;

    assert!(coordinator.active().await.is_empty());
    assert_eq!(starts.load(Ordering::SeqCst), 1);
    drop(coordinator);
    assert!(!retained.is_cancelled());
    let mut after_drop = Box::pin(retained.cancelled());
    assert!(
        tokio::time::timeout(Duration::from_millis(10), &mut after_drop)
            .await
            .is_err()
    );
}

#[tokio::test]
async fn retained_signals_stay_uncancelled_after_success_and_typed_failure() {
    for (key, fails) in [("signal-success", false), ("signal-failure", true)] {
        let (signal_tx, mut signal_rx) = mpsc::unbounded_channel();
        let (outcome_tx, mut outcome_rx) = mpsc::unbounded_channel();
        let hooks = Hooks {
            started: Arc::new(|_| Box::pin(async {})),
            drain: {
                let signal_tx = signal_tx.clone();
                Arc::new(move |request: DrainRequest| {
                    let signal_tx = signal_tx.clone();
                    Box::pin(async move {
                        signal_tx.send(request.cancel.clone()).unwrap();
                        if fails {
                            return Err("ordinary failure".to_owned());
                        }
                        Ok(())
                    })
                })
            },
            settled: {
                let outcome_tx = outcome_tx.clone();
                Arc::new(move |_, outcome| {
                    let outcome_tx = outcome_tx.clone();
                    Box::pin(async move {
                        outcome_tx.send(outcome).unwrap();
                    })
                })
            },
        };
        let coordinator = Coordinator::<String>::new(hooks);
        coordinator.wake(key, Scope::Input).await;
        let retained = phase(signal_rx.recv(), "retained signal capture")
            .await
            .unwrap();
        phase(coordinator.await_idle(key), "retained signal period idle").await;
        assert_eq!(
            phase(outcome_rx.recv(), "retained signal period outcome").await,
            Some(if fails {
                Outcome::Failed("ordinary failure".to_owned())
            } else {
                Outcome::Succeeded
            })
        );
        drop(coordinator);

        assert!(!retained.is_cancelled());
        let mut cancelled_wait = Box::pin(retained.cancelled());
        assert!(
            tokio::time::timeout(Duration::from_millis(10), &mut cancelled_wait)
                .await
                .is_err()
        );
        drop(cancelled_wait);
        assert!(!retained.is_cancelled());
    }
}

#[tokio::test]
async fn later_same_key_interruption_only_cancels_its_originating_signal() {
    let calls = Arc::new(AtomicUsize::new(0));
    let cleanup_entered = Arc::new(Notify::new());
    let cleanup_release = Arc::new(Notify::new());
    let (signal_tx, mut signal_rx) = mpsc::unbounded_channel();
    let (outcome_tx, mut outcome_rx) = mpsc::unbounded_channel();
    let hooks = Hooks {
        started: Arc::new(|_| Box::pin(async {})),
        drain: {
            let calls = calls.clone();
            let signal_tx = signal_tx.clone();
            let cleanup_entered = cleanup_entered.clone();
            let cleanup_release = cleanup_release.clone();
            Arc::new(move |request: DrainRequest| {
                let index = calls.fetch_add(1, Ordering::SeqCst);
                let signal_tx = signal_tx.clone();
                let cleanup_entered = cleanup_entered.clone();
                let cleanup_release = cleanup_release.clone();
                Box::pin(async move {
                    signal_tx.send(request.cancel.clone()).unwrap();
                    if index == 1 {
                        request.cancel.cancelled().await;
                        cleanup_entered.notify_one();
                        cleanup_release.notified().await;
                    }
                    Ok(())
                })
            })
        },
        settled: {
            let outcome_tx = outcome_tx.clone();
            Arc::new(move |_, outcome| {
                let outcome_tx = outcome_tx.clone();
                Box::pin(async move {
                    outcome_tx.send(outcome).unwrap();
                })
            })
        },
    };
    let coordinator = Coordinator::<String>::new(hooks);

    coordinator.wake("two-periods", Scope::Input).await;
    let first = phase(signal_rx.recv(), "first period signal capture")
        .await
        .unwrap();
    phase(
        coordinator.await_idle("two-periods"),
        "first same-key period idle",
    )
    .await;
    assert_eq!(
        phase(outcome_rx.recv(), "first period successful outcome").await,
        Some(Outcome::Succeeded)
    );
    assert!(!first.is_cancelled());

    coordinator.wake("two-periods", Scope::Input).await;
    let second = phase(signal_rx.recv(), "second period signal capture")
        .await
        .unwrap();
    let mut old_wait = Box::pin(first.cancelled());
    assert!(
        tokio::time::timeout(Duration::from_millis(10), &mut old_wait)
            .await
            .is_err()
    );
    drop(old_wait);

    assert!(
        coordinator
            .interrupt(
                "two-periods",
                Reason::User,
                opencode_rust::session_execution::InterruptOptions {
                    await_settlement: false,
                },
            )
            .await
    );
    phase(second.cancelled(), "second period cancellation signal").await;
    phase(cleanup_entered.notified(), "second period cleanup entry").await;
    assert!(second.is_cancelled());
    assert!(!first.is_cancelled());
    cleanup_release.notify_one();
    phase(
        coordinator.await_idle("two-periods"),
        "interrupted second period idle",
    )
    .await;
    assert_eq!(
        phase(outcome_rx.recv(), "second period interrupted outcome").await,
        Some(Outcome::Interrupted(Reason::User))
    );
    drop(coordinator);
    assert!(!first.is_cancelled());
    assert!(second.is_cancelled());
    phase(second.cancelled(), "retained second-period cancellation").await;
}

#[tokio::test]
async fn distinct_keys_can_drain_concurrently() {
    let both_drains_entered = Arc::new(Barrier::new(2));
    let keys = Arc::new(Mutex::new(Vec::new()));
    let hooks = Hooks {
        started: Arc::new(|_| Box::pin(async {})),
        drain: {
            let both = both_drains_entered.clone();
            let keys = keys.clone();
            Arc::new(move |request: DrainRequest| {
                let both = both.clone();
                let keys = keys.clone();
                Box::pin(async move {
                    keys.lock().unwrap().push(request.session_id.clone());
                    both.wait().await;
                    Ok(())
                })
            })
        },
        settled: Arc::new(|_, _| Box::pin(async {})),
    };
    let coordinator = Coordinator::<String>::new(hooks);

    let (first, second) = tokio::time::timeout(Duration::from_secs(2), async {
        tokio::join!(coordinator.run("first"), coordinator.run("second"))
    })
    .await
    .expect("different session keys should drain concurrently");

    assert_eq!(first, Outcome::Succeeded);
    assert_eq!(second, Outcome::Succeeded);
    keys.lock().unwrap().sort();
    assert_eq!(*keys.lock().unwrap(), vec!["first", "second"]);
    assert!(coordinator.active().await.is_empty());
}

#[tokio::test]
async fn typed_failure_is_shared_and_a_settlement_wake_starts_a_successor() {
    let first_drain_entered = Arc::new(Notify::new());
    let first_drain_release = Arc::new(Notify::new());
    let cleanup_entered = Arc::new(Notify::new());
    let cleanup_release = Arc::new(Notify::new());
    let first_settlement_entered = Arc::new(Notify::new());
    let first_settlement_release = Arc::new(Notify::new());
    let successor_release = Arc::new(Notify::new());
    let starts = Arc::new(AtomicUsize::new(0));
    let drains = Arc::new(AtomicUsize::new(0));
    let settlements = Arc::new(AtomicUsize::new(0));
    let expected = PublicError {
        code: "PROVIDER_PROTOCOL",
        detail: "typed synthetic failure".to_owned(),
    };
    let (settled_tx, mut settled_rx) = mpsc::unbounded_channel::<Outcome<PublicError>>();
    let (successor_tx, mut successor_rx) = mpsc::unbounded_channel::<(bool, Scope)>();
    let hooks = Hooks {
        started: {
            let starts = starts.clone();
            Arc::new(move |_| {
                let starts = starts.clone();
                Box::pin(async move {
                    starts.fetch_add(1, Ordering::SeqCst);
                })
            })
        },
        drain: {
            let drains = drains.clone();
            let entered = first_drain_entered.clone();
            let fail_release = first_drain_release.clone();
            let cleanup_entered = cleanup_entered.clone();
            let cleanup_release = cleanup_release.clone();
            let successor_release = successor_release.clone();
            let successor_tx = successor_tx.clone();
            let expected = expected.clone();
            Arc::new(move |request: DrainRequest| {
                let index = drains.fetch_add(1, Ordering::SeqCst);
                let entered = entered.clone();
                let fail_release = fail_release.clone();
                let cleanup_entered = cleanup_entered.clone();
                let cleanup_release = cleanup_release.clone();
                let successor_release = successor_release.clone();
                let successor_tx = successor_tx.clone();
                let expected = expected.clone();
                Box::pin(async move {
                    if index == 0 {
                        entered.notify_one();
                        fail_release.notified().await;
                        cleanup_entered.notify_one();
                        cleanup_release.notified().await;
                        return Err(expected);
                    }
                    successor_tx.send((request.force, request.scope)).unwrap();
                    successor_release.notified().await;
                    Ok(())
                })
            })
        },
        settled: {
            let entered = first_settlement_entered.clone();
            let release = first_settlement_release.clone();
            let settlements = settlements.clone();
            let settled_tx = settled_tx.clone();
            Arc::new(move |_, outcome| {
                let index = settlements.fetch_add(1, Ordering::SeqCst);
                let entered = entered.clone();
                let release = release.clone();
                let settled_tx = settled_tx.clone();
                Box::pin(async move {
                    settled_tx.send(outcome).unwrap();
                    if index == 0 {
                        entered.notify_one();
                        release.notified().await;
                    }
                })
            })
        },
    };
    let coordinator = Coordinator::<PublicError>::new(hooks);

    let owner_coordinator = coordinator.clone();
    let mut owner = tokio::spawn(async move { owner_coordinator.run("typed").await });
    phase(first_drain_entered.notified(), "typed failure drain entry").await;

    let mut joiner = Box::pin(coordinator.run("typed"));
    assert!(tokio::time::timeout(Duration::from_millis(10), &mut joiner)
        .await
        .is_err());
    first_drain_release.notify_one();
    phase(cleanup_entered.notified(), "typed failure cleanup entry").await;
    coordinator.wake("typed", Scope::Steer).await;
    cleanup_release.notify_one();
    phase(
        first_settlement_entered.notified(),
        "typed failure settlement entry",
    )
    .await;
    assert_eq!(
        phase(settled_rx.recv(), "typed failure settlement outcome").await,
        Some(Outcome::Failed(expected.clone()))
    );

    let idle_coordinator = coordinator.clone();
    let mut idle = tokio::spawn(async move { idle_coordinator.await_idle("typed").await });
    assert!(tokio::time::timeout(Duration::from_millis(10), &mut idle)
        .await
        .is_err());
    first_settlement_release.notify_one();

    let (force, scope) = phase(successor_rx.recv(), "typed failure successor request")
        .await
        .unwrap();
    assert_eq!((force, scope), (false, Scope::Steer));
    assert_eq!(
        tokio::time::timeout(Duration::from_millis(100), &mut owner)
            .await
            .unwrap()
            .unwrap(),
        Outcome::Failed(expected.clone())
    );
    assert_eq!(
        phase(joiner, "typed failure joiner outcome").await,
        Outcome::Failed(expected)
    );
    assert!(tokio::time::timeout(Duration::from_millis(10), &mut idle)
        .await
        .is_err());

    successor_release.notify_one();
    assert_eq!(
        phase(settled_rx.recv(), "successful successor settlement").await,
        Some(Outcome::Succeeded)
    );
    phase(idle, "typed successor idle").await.unwrap();
    assert_eq!(starts.load(Ordering::SeqCst), 2);
    assert_eq!(drains.load(Ordering::SeqCst), 2);
    assert_eq!(settlements.load(Ordering::SeqCst), 2);
    assert!(coordinator.active().await.is_empty());
}

#[tokio::test]
async fn successful_wakes_coalesce_to_input_and_recheck_before_settlement() {
    let first_release = Arc::new(Notify::new());
    let second_release = Arc::new(Notify::new());
    let starts = Arc::new(AtomicUsize::new(0));
    let settlements = Arc::new(AtomicUsize::new(0));
    let (requests_tx, mut requests_rx) = mpsc::unbounded_channel::<(bool, Scope)>();
    let hooks = Hooks {
        started: {
            let starts = starts.clone();
            Arc::new(move |_| {
                let starts = starts.clone();
                Box::pin(async move {
                    starts.fetch_add(1, Ordering::SeqCst);
                })
            })
        },
        drain: {
            let first = first_release.clone();
            let second = second_release.clone();
            let requests = requests_tx.clone();
            let calls = Arc::new(AtomicUsize::new(0));
            Arc::new(move |request: DrainRequest| {
                let first = first.clone();
                let second = second.clone();
                let requests = requests.clone();
                let index = calls.fetch_add(1, Ordering::SeqCst);
                Box::pin(async move {
                    requests.send((request.force, request.scope)).unwrap();
                    if index == 0 {
                        first.notified().await;
                        return Ok(());
                    }
                    second.notified().await;
                    Ok(())
                })
            })
        },
        settled: {
            let settlements = settlements.clone();
            Arc::new(move |_, _| {
                let settlements = settlements.clone();
                Box::pin(async move {
                    settlements.fetch_add(1, Ordering::SeqCst);
                })
            })
        },
    };
    let coordinator = Coordinator::<String>::new(hooks);
    let run_coordinator = coordinator.clone();
    let run = tokio::spawn(async move { run_coordinator.run("coalesce").await });

    assert_eq!(
        phase(requests_rx.recv(), "initial coalescing drain request").await,
        Some((true, Scope::Input))
    );
    coordinator.wake("coalesce", Scope::Steer).await;
    coordinator.wake("coalesce", Scope::Input).await;
    first_release.notify_one();

    assert_eq!(
        phase(requests_rx.recv(), "coalesced successor drain request").await,
        Some((false, Scope::Input))
    );
    assert_eq!(starts.load(Ordering::SeqCst), 1);
    assert_eq!(settlements.load(Ordering::SeqCst), 0);
    assert!(coordinator.is_active("coalesce").await);
    second_release.notify_one();

    assert_eq!(
        phase(run, "coalesced owner outcome").await.unwrap(),
        Outcome::Succeeded
    );
    assert_eq!(starts.load(Ordering::SeqCst), 1);
    assert_eq!(settlements.load(Ordering::SeqCst), 1);
    assert!(coordinator.active().await.is_empty());
}

#[tokio::test]
async fn startup_interrupt_clears_old_wakes_and_keeps_fresh_cleanup_wake() {
    let started_entered = Arc::new(Notify::new());
    let started_release = Arc::new(Notify::new());
    let settlement_entered = Arc::new(Notify::new());
    let settlement_release = Arc::new(Notify::new());
    let successor_release = Arc::new(Notify::new());
    let starts = Arc::new(AtomicUsize::new(0));
    let calls = Arc::new(AtomicUsize::new(0));
    let (requests_tx, mut requests_rx) = mpsc::unbounded_channel::<(bool, Scope, bool)>();
    let (settled_tx, mut settled_rx) = mpsc::unbounded_channel::<Outcome<String>>();
    let hooks = Hooks {
        started: {
            let entered = started_entered.clone();
            let release = started_release.clone();
            let starts = starts.clone();
            Arc::new(move |_| {
                let entered = entered.clone();
                let release = release.clone();
                let starts = starts.clone();
                Box::pin(async move {
                    starts.fetch_add(1, Ordering::SeqCst);
                    if starts.load(Ordering::SeqCst) == 1 {
                        entered.notify_one();
                        release.notified().await;
                    }
                })
            })
        },
        drain: {
            let successor = successor_release.clone();
            let calls = calls.clone();
            let requests = requests_tx.clone();
            Arc::new(move |request: DrainRequest| {
                let successor = successor.clone();
                let index = calls.fetch_add(1, Ordering::SeqCst);
                let requests = requests.clone();
                Box::pin(async move {
                    requests
                        .send((request.force, request.scope, request.cancel.is_cancelled()))
                        .unwrap();
                    assert_eq!(index, 0);
                    successor.notified().await;
                    Ok(())
                })
            })
        },
        settled: {
            let entered = settlement_entered.clone();
            let release = settlement_release.clone();
            let settled = settled_tx.clone();
            let settlements = Arc::new(AtomicUsize::new(0));
            Arc::new(move |_, outcome| {
                let index = settlements.fetch_add(1, Ordering::SeqCst);
                let entered = entered.clone();
                let release = release.clone();
                let settled = settled.clone();
                Box::pin(async move {
                    settled.send(outcome).unwrap();
                    if index == 0 {
                        entered.notify_one();
                        release.notified().await;
                    }
                })
            })
        },
    };
    let coordinator = Coordinator::<String>::new(hooks);
    let run_coordinator = coordinator.clone();
    let run = tokio::spawn(async move { run_coordinator.run("startup-interrupt").await });
    phase(started_entered.notified(), "startup callback entry").await;
    coordinator.wake("startup-interrupt", Scope::Input).await;
    assert!(
        coordinator
            .interrupt(
                "startup-interrupt",
                Reason::User,
                opencode_rust::session_execution::InterruptOptions {
                    await_settlement: false,
                },
            )
            .await
    );
    assert!(
        !coordinator
            .interrupt(
                "startup-interrupt",
                Reason::Inactivity,
                opencode_rust::session_execution::InterruptOptions {
                    await_settlement: false,
                },
            )
            .await
    );
    started_release.notify_one();
    phase(
        settlement_entered.notified(),
        "interrupted startup settlement",
    )
    .await;
    assert_eq!(
        phase(settled_rx.recv(), "startup interruption outcome").await,
        Some(Outcome::Interrupted(Reason::User))
    );
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    coordinator.wake("startup-interrupt", Scope::Steer).await;
    let idle_coordinator = coordinator.clone();
    let mut idle =
        tokio::spawn(async move { idle_coordinator.await_idle("startup-interrupt").await });
    assert!(tokio::time::timeout(Duration::from_millis(10), &mut idle)
        .await
        .is_err());
    settlement_release.notify_one();

    assert_eq!(
        phase(requests_rx.recv(), "cleanup wake successor drain").await,
        Some((false, Scope::Steer, false))
    );
    assert_eq!(
        phase(run, "captured startup interruption outcome")
            .await
            .unwrap(),
        Outcome::Interrupted(Reason::User)
    );
    assert_eq!(starts.load(Ordering::SeqCst), 2);
    assert!(tokio::time::timeout(Duration::from_millis(10), &mut idle)
        .await
        .is_err());
    successor_release.notify_one();
    phase(idle, "idle after cleanup successor").await.unwrap();
    assert_eq!(
        phase(settled_rx.recv(), "successor settlement").await,
        Some(Outcome::Succeeded)
    );
    assert_eq!(starts.load(Ordering::SeqCst), 2);
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert!(coordinator.active().await.is_empty());
}

#[tokio::test]
async fn accepted_interrupt_awaits_its_period_settlement_without_following_successor() {
    let calls = Arc::new(AtomicUsize::new(0));
    let cleanup_entered = Arc::new(Notify::new());
    let cleanup_release = Arc::new(Notify::new());
    let settlement_entered = Arc::new(Notify::new());
    let settlement_release = Arc::new(Notify::new());
    let successor_release = Arc::new(Notify::new());
    let (signal_tx, mut signal_rx) = mpsc::unbounded_channel();
    let (requests_tx, mut requests_rx) = mpsc::unbounded_channel();
    let (outcomes_tx, mut outcomes_rx) = mpsc::unbounded_channel();
    let hooks = Hooks {
        started: Arc::new(|_| Box::pin(async {})),
        drain: {
            let calls = calls.clone();
            let cleanup_entered = cleanup_entered.clone();
            let cleanup_release = cleanup_release.clone();
            let successor_release = successor_release.clone();
            let signal_tx = signal_tx.clone();
            let requests_tx = requests_tx.clone();
            Arc::new(move |request: DrainRequest| {
                let index = calls.fetch_add(1, Ordering::SeqCst);
                let cleanup_entered = cleanup_entered.clone();
                let cleanup_release = cleanup_release.clone();
                let successor_release = successor_release.clone();
                let signal_tx = signal_tx.clone();
                let requests_tx = requests_tx.clone();
                Box::pin(async move {
                    requests_tx.send((request.force, request.scope)).unwrap();
                    if index == 0 {
                        signal_tx.send(request.cancel.clone()).unwrap();
                        request.cancel.cancelled().await;
                        cleanup_entered.notify_one();
                        cleanup_release.notified().await;
                        return Ok(());
                    }
                    successor_release.notified().await;
                    Ok(())
                })
            })
        },
        settled: {
            let settlement_entered = settlement_entered.clone();
            let settlement_release = settlement_release.clone();
            let outcomes_tx = outcomes_tx.clone();
            let settlements = Arc::new(AtomicUsize::new(0));
            Arc::new(move |_, outcome| {
                let index = settlements.fetch_add(1, Ordering::SeqCst);
                let settlement_entered = settlement_entered.clone();
                let settlement_release = settlement_release.clone();
                let outcomes_tx = outcomes_tx.clone();
                Box::pin(async move {
                    outcomes_tx.send(outcome).unwrap();
                    if index == 0 {
                        settlement_entered.notify_one();
                        settlement_release.notified().await;
                    }
                })
            })
        },
    };
    let coordinator = Coordinator::<String>::new(hooks);
    let run_coordinator = coordinator.clone();
    let run = tokio::spawn(async move { run_coordinator.run("captured-settlement").await });
    assert_eq!(
        phase(requests_rx.recv(), "captured period initial request").await,
        Some((true, Scope::Input))
    );
    let signal = phase(signal_rx.recv(), "captured period signal")
        .await
        .unwrap();
    coordinator.wake("captured-settlement", Scope::Input).await;

    let interrupt_coordinator = coordinator.clone();
    let mut interrupt = tokio::spawn(async move {
        interrupt_coordinator
            .interrupt(
                "captured-settlement",
                Reason::User,
                opencode_rust::session_execution::InterruptOptions {
                    await_settlement: true,
                },
            )
            .await
    });
    phase(signal.cancelled(), "first accepted interrupt signal").await;
    phase(cleanup_entered.notified(), "captured period cleanup entry").await;
    assert!(signal.is_cancelled());

    coordinator.wake("captured-settlement", Scope::Steer).await;
    let idle_coordinator = coordinator.clone();
    let mut idle =
        tokio::spawn(async move { idle_coordinator.await_idle("captured-settlement").await });
    cleanup_release.notify_one();
    phase(
        settlement_entered.notified(),
        "captured period settlement entry",
    )
    .await;
    assert!(
        tokio::time::timeout(Duration::from_millis(10), &mut interrupt)
            .await
            .is_err()
    );
    assert!(tokio::time::timeout(Duration::from_millis(10), &mut idle)
        .await
        .is_err());
    settlement_release.notify_one();

    assert_eq!(
        phase(requests_rx.recv(), "fresh cleanup successor request").await,
        Some((false, Scope::Steer))
    );
    assert!(phase(interrupt, "captured interrupt settlement result")
        .await
        .unwrap());
    assert_eq!(
        phase(outcomes_rx.recv(), "captured period outcome").await,
        Some(Outcome::Interrupted(Reason::User))
    );
    assert_eq!(
        phase(run, "captured run outcome").await.unwrap(),
        Outcome::Interrupted(Reason::User)
    );
    assert!(coordinator.is_active("captured-settlement").await);
    assert!(tokio::time::timeout(Duration::from_millis(10), &mut idle)
        .await
        .is_err());
    successor_release.notify_one();
    assert_eq!(
        phase(outcomes_rx.recv(), "successor period outcome").await,
        Some(Outcome::Succeeded)
    );
    phase(idle, "idle after captured successor").await.unwrap();
    assert!(signal.is_cancelled());
    assert!(coordinator.active().await.is_empty());
}

#[tokio::test]
async fn run_during_interrupted_settlement_waits_then_starts_a_fresh_forced_period() {
    let first_drain_entered = Arc::new(Notify::new());
    let first_cleanup_release = Arc::new(Notify::new());
    let first_settlement_entered = Arc::new(Notify::new());
    let first_settlement_release = Arc::new(Notify::new());
    let second_drain_release = Arc::new(Notify::new());
    let starts = Arc::new(AtomicUsize::new(0));
    let drains = Arc::new(AtomicUsize::new(0));
    let (requests_tx, mut requests_rx) = mpsc::unbounded_channel::<(bool, Scope)>();
    let hooks = Hooks {
        started: {
            let starts = starts.clone();
            Arc::new(move |_| {
                let starts = starts.clone();
                Box::pin(async move {
                    starts.fetch_add(1, Ordering::SeqCst);
                })
            })
        },
        drain: {
            let drains = drains.clone();
            let entered = first_drain_entered.clone();
            let first_release = first_cleanup_release.clone();
            let second_release = second_drain_release.clone();
            let requests = requests_tx.clone();
            Arc::new(move |request: DrainRequest| {
                let index = drains.fetch_add(1, Ordering::SeqCst);
                let entered = entered.clone();
                let first_release = first_release.clone();
                let second_release = second_release.clone();
                let requests = requests.clone();
                Box::pin(async move {
                    requests.send((request.force, request.scope)).unwrap();
                    if index == 0 {
                        entered.notify_one();
                        request.cancel.cancelled().await;
                        first_release.notified().await;
                        return Ok(());
                    }
                    second_release.notified().await;
                    Ok(())
                })
            })
        },
        settled: {
            let entered = first_settlement_entered.clone();
            let release = first_settlement_release.clone();
            let settlements = Arc::new(AtomicUsize::new(0));
            Arc::new(move |_, _| {
                let entered = entered.clone();
                let release = release.clone();
                let index = settlements.fetch_add(1, Ordering::SeqCst);
                Box::pin(async move {
                    if index == 0 {
                        entered.notify_one();
                        release.notified().await;
                    }
                })
            })
        },
    };
    let coordinator = Coordinator::<String>::new(hooks);
    let first_coordinator = coordinator.clone();
    let first_run = tokio::spawn(async move { first_coordinator.run("stopping").await });
    assert_eq!(
        phase(requests_rx.recv(), "initial interrupt drain").await,
        Some((true, Scope::Input))
    );
    phase(first_drain_entered.notified(), "interrupt drain entry").await;
    assert!(
        coordinator
            .interrupt(
                "stopping",
                Reason::User,
                opencode_rust::session_execution::InterruptOptions {
                    await_settlement: false,
                },
            )
            .await
    );
    first_cleanup_release.notify_one();
    phase(
        first_settlement_entered.notified(),
        "interrupted period settlement",
    )
    .await;

    let second_coordinator = coordinator.clone();
    let mut second_run = tokio::spawn(async move { second_coordinator.run("stopping").await });
    assert!(
        tokio::time::timeout(Duration::from_millis(10), &mut second_run)
            .await
            .is_err()
    );
    first_settlement_release.notify_one();

    assert_eq!(
        phase(requests_rx.recv(), "fresh forced period drain").await,
        Some((true, Scope::Input))
    );
    assert_eq!(
        phase(first_run, "interrupted original outcome")
            .await
            .unwrap(),
        Outcome::Interrupted(Reason::User)
    );
    second_drain_release.notify_one();
    assert_eq!(
        phase(second_run, "fresh period completion").await.unwrap(),
        Outcome::Succeeded
    );
    assert_eq!(starts.load(Ordering::SeqCst), 2);
    assert_eq!(drains.load(Ordering::SeqCst), 2);
    assert!(coordinator.active().await.is_empty());
}

#[tokio::test]
async fn run_during_failure_settlement_joins_the_same_typed_outcome_without_successor() {
    let drain_release = Arc::new(Notify::new());
    let settlement_entered = Arc::new(Notify::new());
    let settlement_release = Arc::new(Notify::new());
    let starts = Arc::new(AtomicUsize::new(0));
    let drains = Arc::new(AtomicUsize::new(0));
    let settlements = Arc::new(AtomicUsize::new(0));
    let expected = PublicError {
        code: "PROVIDER_FAILED",
        detail: "selected error".to_owned(),
    };
    let hooks = Hooks {
        started: {
            let starts = starts.clone();
            Arc::new(move |_| {
                let starts = starts.clone();
                Box::pin(async move {
                    starts.fetch_add(1, Ordering::SeqCst);
                })
            })
        },
        drain: {
            let release = drain_release.clone();
            let drains = drains.clone();
            let expected = expected.clone();
            Arc::new(move |_| {
                let release = release.clone();
                let drains = drains.clone();
                let expected = expected.clone();
                Box::pin(async move {
                    drains.fetch_add(1, Ordering::SeqCst);
                    release.notified().await;
                    Err(expected)
                })
            })
        },
        settled: {
            let entered = settlement_entered.clone();
            let release = settlement_release.clone();
            let settlements = settlements.clone();
            Arc::new(move |_, outcome| {
                let index = settlements.fetch_add(1, Ordering::SeqCst);
                let entered = entered.clone();
                let release = release.clone();
                Box::pin(async move {
                    assert_eq!(
                        outcome,
                        Outcome::Failed(PublicError {
                            code: "PROVIDER_FAILED",
                            detail: "selected error".to_owned(),
                        })
                    );
                    if index == 0 {
                        entered.notify_one();
                        release.notified().await;
                    }
                })
            })
        },
    };
    let coordinator = Coordinator::<PublicError>::new(hooks);
    let owner_coordinator = coordinator.clone();
    let owner = tokio::spawn(async move { owner_coordinator.run("failure-settlement").await });
    drain_release.notify_one();
    phase(settlement_entered.notified(), "failure settlement entry").await;

    let joiner_coordinator = coordinator.clone();
    let mut joiner =
        tokio::spawn(async move { joiner_coordinator.run("failure-settlement").await });
    assert!(tokio::time::timeout(Duration::from_millis(10), &mut joiner)
        .await
        .is_err());
    assert!(coordinator.is_active("failure-settlement").await);
    settlement_release.notify_one();

    assert_eq!(
        phase(owner, "failed owner result").await.unwrap(),
        Outcome::Failed(expected.clone())
    );
    assert_eq!(
        phase(joiner, "failed joining result").await.unwrap(),
        Outcome::Failed(expected)
    );
    assert_eq!(starts.load(Ordering::SeqCst), 1);
    assert_eq!(drains.load(Ordering::SeqCst), 1);
    assert_eq!(settlements.load(Ordering::SeqCst), 1);
    assert!(coordinator.active().await.is_empty());
}

#[tokio::test]
async fn false_interrupt_during_success_settlement_clears_wake_without_changing_outcome() {
    let drain_release = Arc::new(Notify::new());
    let settlement_entered = Arc::new(Notify::new());
    let settlement_release = Arc::new(Notify::new());
    let drains = Arc::new(AtomicUsize::new(0));
    let hooks = Hooks {
        started: Arc::new(|_| Box::pin(async {})),
        drain: {
            let release = drain_release.clone();
            let drains = drains.clone();
            Arc::new(move |_| {
                let release = release.clone();
                let drains = drains.clone();
                Box::pin(async move {
                    drains.fetch_add(1, Ordering::SeqCst);
                    release.notified().await;
                    Ok(())
                })
            })
        },
        settled: {
            let entered = settlement_entered.clone();
            let release = settlement_release.clone();
            Arc::new(move |_, _| {
                let entered = entered.clone();
                let release = release.clone();
                Box::pin(async move {
                    entered.notify_one();
                    release.notified().await;
                })
            })
        },
    };
    let coordinator = Coordinator::<String>::new(hooks);
    let run_coordinator = coordinator.clone();
    let run = tokio::spawn(async move { run_coordinator.run("success-settlement").await });
    drain_release.notify_one();
    phase(settlement_entered.notified(), "success settlement entry").await;

    coordinator.wake("success-settlement", Scope::Steer).await;
    let interrupt_coordinator = coordinator.clone();
    let mut interrupt = tokio::spawn(async move {
        interrupt_coordinator
            .interrupt(
                "success-settlement",
                Reason::User,
                opencode_rust::session_execution::InterruptOptions {
                    await_settlement: true,
                },
            )
            .await
    });
    assert!(
        tokio::time::timeout(Duration::from_millis(10), &mut interrupt)
            .await
            .is_err()
    );
    assert!(coordinator.is_active("success-settlement").await);
    settlement_release.notify_one();

    assert!(!phase(interrupt, "settlement interruption result")
        .await
        .unwrap());
    assert_eq!(
        phase(run, "successful settled owner outcome")
            .await
            .unwrap(),
        Outcome::Succeeded
    );
    assert_eq!(drains.load(Ordering::SeqCst), 1);
    assert!(coordinator.active().await.is_empty());
}

#[tokio::test]
async fn accepted_wake_continues_after_all_coordinator_handles_are_dropped() {
    let drain_entered = Arc::new(Notify::new());
    let drain_release = Arc::new(Notify::new());
    let (settled_tx, mut settled_rx) = mpsc::unbounded_channel::<Outcome<String>>();
    let hooks = Hooks {
        started: Arc::new(|_| Box::pin(async {})),
        drain: {
            let entered = drain_entered.clone();
            let release = drain_release.clone();
            Arc::new(move |request: DrainRequest| {
                let entered = entered.clone();
                let release = release.clone();
                Box::pin(async move {
                    entered.notify_one();
                    release.notified().await;
                    assert!(!request.cancel.is_cancelled());
                    Ok(())
                })
            })
        },
        settled: {
            let settled_tx = settled_tx.clone();
            Arc::new(move |_, outcome| {
                let settled_tx = settled_tx.clone();
                Box::pin(async move {
                    settled_tx.send(outcome).unwrap();
                })
            })
        },
    };
    let coordinator = Coordinator::<String>::new(hooks);

    coordinator.wake("detached-owner", Scope::Input).await;
    phase(drain_entered.notified(), "detached drain entry").await;
    drop(coordinator);
    drain_release.notify_one();

    assert_eq!(
        tokio::time::timeout(Duration::from_secs(1), settled_rx.recv())
            .await
            .unwrap(),
        Some(Outcome::Succeeded)
    );
}

#[tokio::test]
async fn settlement_wake_starts_a_successor_while_captured_run_keeps_its_outcome() {
    let first_release = Arc::new(Notify::new());
    let settlement_entered = Arc::new(Notify::new());
    let settlement_release = Arc::new(Notify::new());
    let successor_release = Arc::new(Notify::new());
    let drains = Arc::new(AtomicUsize::new(0));
    let starts = Arc::new(AtomicUsize::new(0));
    let (requests_tx, mut requests_rx) = mpsc::unbounded_channel::<(bool, Scope)>();
    let hooks = Hooks {
        started: {
            let starts = starts.clone();
            Arc::new(move |_| {
                let starts = starts.clone();
                Box::pin(async move {
                    starts.fetch_add(1, Ordering::SeqCst);
                })
            })
        },
        drain: {
            let drains = drains.clone();
            let first = first_release.clone();
            let successor = successor_release.clone();
            let requests = requests_tx.clone();
            Arc::new(move |request: DrainRequest| {
                let index = drains.fetch_add(1, Ordering::SeqCst);
                let first = first.clone();
                let successor = successor.clone();
                let requests = requests.clone();
                Box::pin(async move {
                    requests.send((request.force, request.scope)).unwrap();
                    if index == 0 {
                        first.notified().await;
                        return Ok(());
                    }
                    successor.notified().await;
                    Ok(())
                })
            })
        },
        settled: {
            let entered = settlement_entered.clone();
            let release = settlement_release.clone();
            let settlements = Arc::new(AtomicUsize::new(0));
            Arc::new(move |_, _| {
                let index = settlements.fetch_add(1, Ordering::SeqCst);
                let entered = entered.clone();
                let release = release.clone();
                Box::pin(async move {
                    if index == 0 {
                        entered.notify_one();
                        release.notified().await;
                    }
                })
            })
        },
    };
    let coordinator = Coordinator::<String>::new(hooks);
    let owner_coordinator = coordinator.clone();
    let mut owner = tokio::spawn(async move { owner_coordinator.run("settlement-wake").await });

    assert_eq!(
        phase(requests_rx.recv(), "initial settlement-wake request").await,
        Some((true, Scope::Input))
    );
    first_release.notify_one();
    phase(
        settlement_entered.notified(),
        "settlement-wake settlement entry",
    )
    .await;
    coordinator.wake("settlement-wake", Scope::Input).await;
    let idle_coordinator = coordinator.clone();
    let mut idle =
        tokio::spawn(async move { idle_coordinator.await_idle("settlement-wake").await });
    assert!(tokio::time::timeout(Duration::from_millis(10), &mut idle)
        .await
        .is_err());
    settlement_release.notify_one();

    assert_eq!(
        phase(requests_rx.recv(), "settlement successor request").await,
        Some((false, Scope::Input))
    );
    assert_eq!(
        tokio::time::timeout(Duration::from_millis(100), &mut owner)
            .await
            .unwrap()
            .unwrap(),
        Outcome::Succeeded
    );
    assert!(coordinator.is_active("settlement-wake").await);
    assert_eq!(starts.load(Ordering::SeqCst), 2);
    successor_release.notify_one();
    phase(idle, "settlement successor idle").await.unwrap();
    assert_eq!(drains.load(Ordering::SeqCst), 2);
    assert!(coordinator.active().await.is_empty());
}
