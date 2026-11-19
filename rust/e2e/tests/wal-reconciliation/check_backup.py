#!/usr/bin/env python3
"""Check public row, event, and migration relationships in a qualified backup."""

import argparse
import collections
import gzip
import hashlib
import json
import math
import sqlite3
import tempfile
from pathlib import Path


def identity(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return {"bytes": path.stat().st_size, "sha256": digest.hexdigest()}


def rows(connection, table):
    cursor = connection.execute('SELECT * FROM "' + table.replace('"', '""') + '"')
    names = [column[0] for column in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


def table_names(connection):
    return sorted(
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        )
    )


def row_multiset(values):
    return collections.Counter(
        tuple(sorted((key, value) for key, value in row.items())) for row in values
    )


def as_time(value):
    if isinstance(value, str):
        return json.loads(value)
    return value


def time_ms_in_interval(value, interval):
    value = int(value)
    lower = math.floor(interval["submittedAt"] * 1000)
    upper = math.ceil(interval["completedAt"] * 1000)
    return lower <= value <= upper


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    binding_path = Path(args.binding).resolve()
    output_path = Path(args.output).resolve()
    result = {"status": "failed", "checks": {}, "observations": {}, "cleanup": {}}
    phase = "input-binding"
    temporary = None
    connections = []
    try:
        binding = json.loads(binding_path.read_text(encoding="utf-8"))
        root = binding_path.parents[3]

        def artifact_path(value):
            path = Path(value)
            return path if path.is_absolute() else root / path

        master_path = artifact_path(binding["master"]["path"])
        gzip_path = artifact_path(binding["artifact"]["gzip"]["path"])
        bound_inputs = [binding_path, master_path, gzip_path]
        for predecessor in binding["predecessors"]:
            bound_inputs.append(artifact_path(predecessor["path"]))
        bound_inputs.append(artifact_path(binding["runtimeResult"]["path"]))
        before = {str(path): identity(path) for path in bound_inputs}
        for label, path, expected in [
            ("master", master_path, binding["master"]),
            ("gzip", gzip_path, binding["artifact"]["gzip"]),
            *[("predecessor" + str(index), artifact_path(item["path"]), item)
              for index, item in enumerate(binding["predecessors"])],
            ("runtimeResult", artifact_path(binding["runtimeResult"]["path"]), binding["runtimeResult"]),
        ]:
            actual = identity(path)
            if actual != {"bytes": expected["bytes"], "sha256": expected["sha256"]}:
                raise ValueError(label + " identity mismatch")
        result["checks"]["boundInputs"] = len(bound_inputs)

        phase = "decompression"
        temporary = tempfile.TemporaryDirectory(prefix="wal-reconciliation-")
        raw_path = Path(temporary.name) / "backup.db"
        expected_bytes = binding["artifact"]["rawBytes"]
        with gzip.open(gzip_path, "rb") as compressed:
            raw = compressed.read(expected_bytes + 1)
        if len(raw) != expected_bytes or hashlib.sha256(raw).hexdigest() != binding["artifact"]["rawSHA256"]:
            raise ValueError("decompressed artifact identity mismatch")
        raw_path.write_bytes(raw)
        raw_identity = identity(raw_path)
        result["checks"]["decompressed"] = raw_identity

        phase = "table-and-row-reconciliation"
        for path in (master_path, raw_path):
            connections.append(sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True))
        master, backup = connections
        master_tables = table_names(master)
        backup_tables = table_names(backup)
        if len(master_tables) != binding["original"]["tables"] or master_tables != backup_tables:
            raise ValueError("application table set mismatch")
        total_master_rows = 0
        add_counts = collections.Counter()
        added_by_table = {}
        for table in master_tables:
            master_schema = master.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)
            ).fetchone()[0]
            backup_schema = backup.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)
            ).fetchone()[0]
            if master_schema != backup_schema:
                raise ValueError("table definition mismatch")
            old_rows = rows(master, table)
            new_rows = rows(backup, table)
            total_master_rows += len(old_rows)
            old_multiset = row_multiset(old_rows)
            new_multiset = row_multiset(new_rows)
            if any(new_multiset[row] < count for row, count in old_multiset.items()):
                raise ValueError("master row removed or mutated")
            delta = new_multiset - old_multiset
            added = []
            remaining = delta.copy()
            for row in new_rows:
                key = tuple(sorted(row.items()))
                if remaining[key]:
                    added.append(row)
                    remaining[key] -= 1
            added_by_table[table] = added
            add_counts[table] = sum(delta.values())
        if total_master_rows != binding["original"]["rows"]:
            raise ValueError("master row count mismatch")
        expected_counts = binding["addCounts"]
        if {key: add_counts[key] for key in expected_counts} != expected_counts or any(
            count for table, count in add_counts.items() if table not in expected_counts
        ):
            raise ValueError("added row counts mismatch")
        result["checks"]["tableAndRowReconciliation"] = True
        result["observations"]["masterTables"] = len(master_tables)
        result["observations"]["masterRows"] = total_master_rows
        result["observations"]["addedRows"] = dict(sorted(add_counts.items()))

        phase = "original-message-order"
        captured = binding["created"]["id"]
        projected = [
            tuple(row)
            for row in backup.execute(
                "SELECT id, session_id, seq FROM session_message WHERE session_id = ? ORDER BY seq, id",
                ("ses_sf_v2",),
            ).fetchall()
        ]
        expected_order = [tuple(item) for item in binding["original"]["projectedOrder"]]
        if projected != expected_order:
            raise ValueError("original projected order mismatch")
        result["checks"]["originalMessageOrder"] = True
        result["observations"]["originalProjectedOrder"] = [list(item) for item in projected]

        phase = "added-record-relationships"
        projects = added_by_table["project"]
        by_worktree = {row.get("worktree"): row for row in projects}
        global_row = by_worktree.get("/")
        workspace_row = by_worktree.get(binding["created"]["workspace"])
        if not global_row or global_row.get("id") != binding["globalProject"]["id"] or not workspace_row:
            raise ValueError("added projects do not match bound locations")
        if len(projects) != 2:
            raise ValueError("unexpected added project")

        new_sessions = added_by_table["session_v2"]
        capture_session = next((row for row in new_sessions if row.get("id") == captured), None)
        migration = binding["migration"]
        legacy_session = next((row for row in new_sessions if row.get("id") == migration["sessionID"]), None)
        if not capture_session or not legacy_session or len(new_sessions) != 2:
            raise ValueError("added sessions mismatch")
        if capture_session.get("project_id") != workspace_row.get("id"):
            raise ValueError("captured session project mismatch")
        if capture_session.get("directory") != binding["created"]["workspace"]:
            raise ValueError("captured session directory mismatch")
        if capture_session.get("title") != binding["created"]["final"]:
            raise ValueError("captured session title mismatch")
        master_legacy = next(
            (row for row in rows(master, "session") if row.get("id") == migration["sessionID"]),
            None,
        )
        if not master_legacy:
            raise ValueError("legacy session missing from master")
        for column in ("id", "project_id", "parent_id", "directory", "title", "time_created", "time_updated"):
            if legacy_session.get(column) != master_legacy.get(column):
                raise ValueError("migrated session field differs from master")

        messages = added_by_table["session_message"]
        if len(messages) != 1:
            raise ValueError("migrated message count mismatch")
        message = messages[0]
        message_data = as_time(message.get("data"))
        if message.get("id") != migration["messageID"] or message.get("session_id") != migration["sessionID"] or message.get("seq") != 0:
            raise ValueError("migrated message identity mismatch")
        if message.get("type") != "user" or message.get("time_created") != migration["messageCreated"] or message.get("time_updated") != migration["messageUpdated"]:
            raise ValueError("migrated message columns mismatch")
        if not isinstance(message_data, dict) or message_data.get("text") != migration["messageText"]:
            raise ValueError("migrated message payload mismatch")
        if message_data.get("time", {}).get("created") != migration["messageCreated"]:
            raise ValueError("migrated message times mismatch")
        if not legacy_session:
            raise ValueError("migrated message owner missing")

        kv_rows = added_by_table["kv"]
        if len(kv_rows) != 1 or kv_rows[0].get("key") != migration["markerKey"] or as_time(kv_rows[0].get("value")) != migration["markerValue"]:
            raise ValueError("migration marker mismatch")
        sequences = added_by_table["event_sequence"]
        sequence_by_aggregate = {row.get("aggregate_id"): row for row in sequences}
        if (
            len(sequences) != 2
            or sequence_by_aggregate.get(migration["sessionID"], {}).get("seq") != 0
            or sequence_by_aggregate.get(captured, {}).get("seq") != 1
            or any(row.get("owner_id") is not None for row in sequences)
        ):
            raise ValueError("event sequence additions mismatch")

        phase = "capture-event-order-and-projection"
        events = added_by_table["event"]
        capture_events = sorted(
            (row for row in events if row.get("aggregate_id") == captured),
            key=lambda row: (row.get("seq"), row.get("id")),
        )
        legacy_events = [row for row in events if row.get("aggregate_id") == migration["sessionID"]]
        if len(capture_events) != 2 or len(legacy_events) != 0 or len(events) != 2:
            raise ValueError("added event rows mismatch")
        expected_kinds = binding["created"]["eventKinds"]
        observed_ids = []
        event_times = []
        for index, (event, kind) in enumerate(zip(capture_events, expected_kinds)):
            data = as_time(event.get("data"))
            if event.get("seq") != index or event.get("type") != kind or not event.get("id"):
                raise ValueError("capture event order or identity mismatch")
            if data.get("sessionID") != captured:
                raise ValueError("capture event session mismatch")
            if index == 0:
                if data.get("title") != binding["created"]["initial"] or data.get("location", {}).get("directory") != binding["created"]["workspace"] or data.get("projectID") != workspace_row.get("id"):
                    raise ValueError("created event payload mismatch")
            elif data.get("title") != binding["created"]["final"]:
                raise ValueError("renamed event payload mismatch")
            observed_ids.append(event["id"])
            event_times.append(event.get("created"))
        if len(set(observed_ids)) != 2:
            raise ValueError("capture event IDs are not unique")
        intervals = binding["created"]["operationIntervals"]
        if not time_ms_in_interval(event_times[0], intervals["create"]):
            raise ValueError("create event time outside operation")
        if not time_ms_in_interval(event_times[1], intervals["patch"]):
            raise ValueError("rename event time outside operation")
        if capture_session.get("time_created") != event_times[0] or capture_session.get("time_updated") != event_times[1]:
            raise ValueError("projected session times disagree with events")

        foreign_keys = backup.execute("PRAGMA foreign_key_check").fetchall()
        if foreign_keys:
            raise ValueError("foreign key check failed")
        result["checks"].update({"foreignKeys": True})
        result["observations"] = {
            "masterTables": len(master_tables),
            "masterRows": total_master_rows,
            "addedRows": dict(sorted(add_counts.items())),
            "projectIDs": sorted(row["id"] for row in projects),
            "captureSessionID": captured,
            "eventIDs": observed_ids,
            "eventOrder": [row["type"] for row in capture_events],
            "originalProjectedOrder": [list(item) for item in projected],
            "foreignKeyViolations": 0,
        }
        for connection in connections:
            connection.close()
        connections.clear()
        sidecars = [Path(str(raw_path) + suffix) for suffix in ("-wal", "-shm", "-journal")]
        if any(path.exists() for path in sidecars):
            raise ValueError("temporary SQLite sidecar present")
        if identity(raw_path) != raw_identity:
            raise ValueError("decoded database changed during check")
        if {str(path): identity(path) for path in bound_inputs} != before:
            raise ValueError("bound input identity changed during check")
        result["checks"]["inputIdentitiesStable"] = True
        result["checks"]["sidecarsAbsent"] = True
        result["status"] = "passed"
    except Exception as error:
        result["phase"] = phase
        result["error"] = "verification failed (" + type(error).__name__ + ")"
    finally:
        for connection in connections:
            connection.close()
        if temporary is not None:
            temporary.cleanup()
            result["cleanup"]["temporaryDirectoryRemoved"] = not Path(temporary.name).exists()
            if not result["cleanup"]["temporaryDirectoryRemoved"]:
                result["status"] = "failed"
                result["error"] = "temporary directory cleanup failed"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
