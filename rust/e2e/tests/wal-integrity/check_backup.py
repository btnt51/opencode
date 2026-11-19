#!/usr/bin/env python3
"""Verify the public integrity contract for the qualified WAL backup."""

import argparse
import gzip
import hashlib
import json
import sqlite3
import tempfile
from pathlib import Path


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def identity(path):
    return {"bytes": path.stat().st_size, "sha256": sha256(path)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    binding_path = Path(args.binding).resolve()
    output_path = Path(args.output).resolve()
    result = {"status": "failed", "checks": {}, "queries": {}, "cleanup": {}}
    temporary_root = None
    try:
        binding = json.loads(binding_path.read_text(encoding="utf-8"))
        root = binding_path.parents[3]

        def artifact_path(value):
            path = Path(value)
            return path if path.is_absolute() else root / path

        predecessor = artifact_path(binding["predecessor"]["path"])
        runtime_result = artifact_path(binding["runtimeResult"]["path"])
        gzip_path = artifact_path(binding["artifact"]["gzip"]["path"])
        retained_raw_value = binding.get("retainedRaw")
        retained_raw = Path(retained_raw_value) if retained_raw_value else None

        inputs = [binding_path, predecessor, runtime_result, gzip_path]
        if retained_raw and retained_raw.exists():
            inputs.append(retained_raw)
        before = {str(path): identity(path) for path in inputs}

        for label, path, expected in (
            ("predecessor", predecessor, binding["predecessor"]),
            ("runtimeResult", runtime_result, binding["runtimeResult"]),
            ("gzip", gzip_path, binding["artifact"]["gzip"]),
        ):
            actual = identity(path)
            if actual != {"bytes": expected["bytes"], "sha256": expected["sha256"]}:
                raise ValueError(label + " identity mismatch")
            result["checks"][label] = actual

        if retained_raw and retained_raw.exists():
            expected_raw = {
                "bytes": binding["artifact"]["rawBytes"],
                "sha256": binding["artifact"]["rawSHA256"],
            }
            if identity(retained_raw) != expected_raw:
                raise ValueError("retained raw identity mismatch")
            result["checks"]["retainedRawBefore"] = expected_raw

        temporary_root = tempfile.TemporaryDirectory(prefix="wal-integrity-")
        temp_dir = Path(temporary_root.name)
        raw_copy = temp_dir / "backup.db"
        raw_bytes_expected = binding["artifact"]["rawBytes"]
        with gzip.open(gzip_path, "rb") as compressed:
            raw_bytes = compressed.read(raw_bytes_expected + 1)
        if len(raw_bytes) != raw_bytes_expected:
            raise ValueError("decompressed length mismatch")
        if hashlib.sha256(raw_bytes).hexdigest() != binding["artifact"]["rawSHA256"]:
            raise ValueError("decompressed hash mismatch")
        raw_copy.write_bytes(raw_bytes)
        result["checks"]["decompressed"] = {
            "bytes": len(raw_bytes),
            "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        }

        if raw_bytes[:16] != b"SQLite format 3\x00":
            raise ValueError("SQLite header signature mismatch")
        encoded_page_size = int.from_bytes(raw_bytes[16:18], "big")
        page_size = 65536 if encoded_page_size == 1 else encoded_page_size
        if page_size < 512 or page_size > 65536 or page_size & (page_size - 1):
            raise ValueError("invalid SQLite page size")
        if len(raw_bytes) % page_size:
            raise ValueError("database length is not page aligned")

        database_uri = raw_copy.as_uri() + "?mode=ro&immutable=1"
        connection = sqlite3.connect(database_uri, uri=True)
        try:
            pragma_page_size = connection.execute("PRAGMA page_size").fetchone()[0]
            page_count = connection.execute("PRAGMA page_count").fetchone()[0]
            if pragma_page_size != page_size:
                raise ValueError("SQLite page size disagrees with header")
            if page_count * pragma_page_size != len(raw_bytes):
                raise ValueError("SQLite page count disagrees with file length")
            result["checks"]["geometry"] = {
                "headerPageSize": page_size,
                "pragmaPageSize": pragma_page_size,
                "pageCount": page_count,
                "bytes": len(raw_bytes),
            }

            integrity_rows = connection.execute("PRAGMA integrity_check").fetchall()
            result["queries"]["integrity_check"] = integrity_rows
            if integrity_rows != [("ok",)]:
                raise ValueError("integrity_check did not return exactly ok")
            foreign_key_rows = connection.execute("PRAGMA foreign_key_check").fetchall()
            result["queries"]["foreign_key_check"] = foreign_key_rows
            if foreign_key_rows:
                raise ValueError("foreign_key_check returned rows")

            row_results = []
            for expected_row in binding["rows"]:
                row = connection.execute(
                    "SELECT id, title FROM session_v2 WHERE id = ?", (expected_row[0],)
                ).fetchone()
                actual_row = list(row) if row is not None else None
                row_results.append(actual_row)
                if actual_row != expected_row:
                    raise ValueError("expected session row mismatch")
            result["queries"]["session_lookup"] = {
                "sql": "SELECT id, title FROM session_v2 WHERE id = ?",
                "rows": row_results,
            }
            result["checks"]["sqliteVersion"] = sqlite3.sqlite_version
        finally:
            connection.close()

        sidecars = [Path(str(raw_copy) + suffix) for suffix in ("-wal", "-shm", "-journal")]
        if any(path.exists() for path in sidecars):
            raise ValueError("SQLite sidecar present")
        result["checks"]["sidecarsAbsent"] = True

        temp_identity_before = identity(raw_copy)
        if temp_identity_before != {
            "bytes": raw_bytes_expected,
            "sha256": binding["artifact"]["rawSHA256"],
        }:
            raise ValueError("temporary database identity mismatch")
        if identity(raw_copy) != temp_identity_before:
            raise ValueError("temporary database changed during check")
        result["checks"]["temporaryIdentity"] = temp_identity_before

        after = {str(path): identity(path) for path in inputs}
        if after != before:
            raise ValueError("input identity changed during check")
        result["checks"]["inputIdentitiesStable"] = True
        if retained_raw and retained_raw.exists():
            if identity(retained_raw) != {
                "bytes": binding["artifact"]["rawBytes"],
                "sha256": binding["artifact"]["rawSHA256"],
            }:
                raise ValueError("retained raw identity changed during check")
            result["checks"]["retainedRawAfter"] = True

        result["status"] = "passed"
    except Exception as error:
        # Keep exception details out of the receipt because filesystem errors can include paths.
        result["error"] = "verification failed (" + type(error).__name__ + ")"
    finally:
        if temporary_root is not None:
            temporary_root.cleanup()
            removed = not Path(temporary_root.name).exists()
            result["cleanup"]["temporaryDirectoryRemoved"] = removed
            if not removed:
                result["status"] = "failed"
                result["error"] = "temporary directory cleanup failed"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8")

    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
