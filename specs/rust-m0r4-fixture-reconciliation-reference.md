# Fixture privacy and dataset completeness

The reconciliation covers the 117 admitted schema states in M0.49.r01. Each schema ID points to one immutable master, its original readback or expected rejection, and the separately accepted order and storage derivatives.

The privacy oracle reconstructs expected rows from the frozen construction contract in memory. It checks the earlier synthetic seed and migration journal records before materialization. It never opens an original SQLite master. The separate candidate generator inventories actual masters using read-only SQLite, preserves all fields in the two accepted derivative recipes and traces each value to synthetic or journal provenance. Empty credential, identity and sharing tables are included where they occur. Four masters also have an empty SQLite-generated `sqlite_sequence`.

The original results remain 101 positive readbacks and 16 expected rejections. The single native order observation belongs to `current:20260923013825_project_time_active`. The storage derivatives were verified through SQLite readback. Each derivative retains its own scope and database construction.

## Reproduction

From the checkout root, generate the two derived JSON files into an empty qualification directory. The manifest records their expected SHA-256 and the immutable public inputs.

```sh
mkdir -p rust/target/qualification/m0r4-fixture-reconciliation
python3 -B specs/evidence/rust-m0r4-fixture-reconciliation/freeze-oracle.py \
  --output rust/target/qualification/m0r4-fixture-reconciliation/oracle.json
python3 -B specs/evidence/rust-m0r4-fixture-reconciliation/build-reconciliation.py \
  --output rust/target/qualification/m0r4-fixture-reconciliation/candidate.json
```

From `rust/e2e`, pass the approved manifest and a fresh output path to the independent checker.

```sh
python3 -B tests/fixture-reconciliation/test_reconciliation.py \
  --manifest ../../specs/evidence/rust-m0r4-fixture-reconciliation/manifest.json \
  --report /tmp/m0r4-fixture-reconciliation.json
```
