use opencode_rust::session_store::{PromotionScope, SessionError, SessionStore};
use std::path::Path;

#[test]
#[ignore = "requires M3_CONTROL_DB populated by the public HTTP fixture"]
fn selector_obeys_steer_barriers_queue_scope_and_is_non_consuming() {
    let db = std::env::var("M3_CONTROL_DB").expect("public fixture DB path");
    let store = SessionStore::open(Path::new(&db)).expect("open HTTP-created profile");
    let expected: serde_json::Value = serde_json::from_str(
        &std::env::var("M3_SELECTOR_EXPECTED").expect("public inbox snapshots"),
    )
    .expect("decode public inbox snapshots");

    assert!(matches!(
        store
            .for_session("missing-session")
            .next_promotable(PromotionScope::Steer),
        Err(SessionError::NotFound)
    ));

    for session in ["selector-c-first", "selector-c-middle", "selector-c-last"] {
        let selected = store
            .for_session(session)
            .next_promotable(PromotionScope::Steer)
            .expect("select steer item")
            .expect("expected pending item");
        assert_eq!(selected, expected[session], "session {session}");
        let repeated = store
            .for_session(session)
            .next_promotable(PromotionScope::Steer)
            .expect("repeat steer selection")
            .expect("selection is non-consuming");
        assert_eq!(repeated, selected, "session {session}");
    }

    let move_front = store
        .for_session("selector-move-barrier")
        .next_promotable(PromotionScope::Steer)
        .expect("move barrier selection");
    if std::env::var("M3_SELECTOR_PHASE").as_deref() == Ok("after-user-cancel") {
        let move_item = move_front.expect("move is the first remaining steer and is a barrier");
        assert_eq!(move_item, expected["selector-move-after"]);
        assert_eq!(move_item["type"], "move");
    } else {
        let selected = move_front.expect("user before move is promotable");
        assert_eq!(selected, expected["selector-move-before"]);
        let repeated = store
            .for_session("selector-move-barrier")
            .next_promotable(PromotionScope::Steer)
            .expect("repeat steer selection")
            .expect("selection is non-consuming");
        assert_eq!(repeated, selected);
    }

    let queued_input = store
        .for_session("selector-queue")
        .next_promotable(PromotionScope::Input)
        .expect("select queued input")
        .expect("queued item exists");
    assert_eq!(queued_input, expected["selector-queue"]);
    assert!(store
        .for_session("selector-queue")
        .next_promotable(PromotionScope::Steer)
        .expect("queue items are not steers")
        .is_none());
}

#[test]
#[ignore = "requires a legacy-enqueued input in M3_CONTROL_DB"]
fn upgraded_legacy_input_is_selected_as_the_full_pending_item() {
    let db = std::env::var("M3_CONTROL_DB").expect("upgraded profile DB path");
    let session = std::env::var("M3_LEGACY_SESSION").expect("legacy Session ID");
    let prompt_session =
        std::env::var("M3_LEGACY_PROMPT_SESSION").expect("historical prompt Session ID");
    let expected: serde_json::Value =
        serde_json::from_str(&std::env::var("M3_LEGACY_EXPECTED").expect("public V2 inbox item"))
            .expect("decode public inbox item");
    let prompt_expected: serde_json::Value = serde_json::from_str(
        &std::env::var("M3_LEGACY_PROMPT_EXPECTED").expect("retained V2 prompt receipt"),
    )
    .expect("decode retained V2 prompt receipt");
    let store = SessionStore::open(Path::new(&db)).expect("open upgraded public profile");

    let selected = store
        .for_session(&session)
        .next_promotable(PromotionScope::Input)
        .expect("select legacy input")
        .expect("legacy input remains pending");
    assert_eq!(selected, expected);
    let repeated = store
        .for_session(&session)
        .next_promotable(PromotionScope::Input)
        .expect("repeat input selection")
        .expect("selection is non-consuming");
    assert_eq!(repeated, selected);

    let prompt_selected = store
        .for_session(&prompt_session)
        .next_promotable(PromotionScope::Input)
        .expect("select historical V2 prompt")
        .expect("V2 prompt remains pending");
    assert_eq!(prompt_selected, prompt_expected);
    let prompt_repeated = store
        .for_session(&prompt_session)
        .next_promotable(PromotionScope::Input)
        .expect("repeat historical V2 prompt selection")
        .expect("selection is non-consuming");
    assert_eq!(prompt_repeated, prompt_selected);
}
