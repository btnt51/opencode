# Public acceptance brief v1.0 — 1-157 / M0.46.r07

- **IE01**. Verify accepted and pinned M0F04/M0F07 archived runtime, exit and cleanup.
- **IE02**. With baseline A and later chronological B, successful compaction uses a trigger, records started and ended, then uses current B as the baseline of the next provider request. The next request contains the replacement and omits the old chronological B.
- **IE03**. With baseline B and later chronological C, provider 400 causes compaction failure. The next request retains baseline B, prior replacement and exact chronological C.
- **IE04**. Staging then clearing revert preserves A as baseline, with chronological B still present. Both stages refer to the observed target.
- **IE05**. Committing a revert to the same target clears the epoch for a fresh baseline B. The projected initial update carries B and no new frozen text. Copied historical B is still in the next request, and rolled-back prompts are absent. The reopened event readings retain commit and initial-update identities.
- **IE06**. Inspect exact operation bindings, strings or digests, canonical check and independent review. No extrapolation to other compaction providers or restart modes.
