# Public supplement v1b — attempt2, unchanged expected behavior

Use /usr/bin/python3 with standard json, not jq. Data-only ID extraction is allowed:
```
/usr/bin/python3 -c 'import json; from pathlib import Path; p=json.loads(Path("/home/btnt51/ai/opencode/specs/evidence/rust-m0r3-shared-key-env/inventory-v1.json").read_text()); print(json.dumps({"familyIDs":[x["id"] for x in p["familyRoster"]],"nativeProfileIDs":[x["id"] for x in p["nativeRows"]]+p["excludedNativeIDs"]}))'
```
Compare this projection to facts-v1.json familyIDs/nativeProfileIDs and retained other
IDs. Inspect and output only this approved public ID projection.
Do not install tools or run application/test code. Stop at first failed required step.

All artifacts and expected GC01–06/G01–09 are unchanged generation1 data. Preserve
positive QA1 observations as prior evidence; current QA2 completes the missing public
projection and confirms unchanged artifact hashes. No new Original/runtime operation.
Every ref.path still resolves against /home/btnt51/ai/opencode.
