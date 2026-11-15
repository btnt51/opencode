# Replicate / Runway / Stability — implementation brief v1.1

Analyst original_plan_contract. Independent tasks
`M0.32.r01.provider-{replicate,runway,stability}.config-coverage`, current acceptance attempt2/14; source evidence1 each.
RS01–06 apply separately. Coordinator docs/data only: this prefix, matching evidence,
three counters/leaves/seven notices. Production/tests NONE. Baseline
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

- **RS01:** All Configs apiKey/auth/baseURL/headers/http, optional configure input `{}`.
  No Settings/LLM model facade. Explicit Auth.Definition or optional string/redacted/config
  apiKey; bind accepted HTTP body/header/query shapes. Request types separate: Replicate
  open unknown-value record; Runway contentModeration.publicFigureThreshold and outputFormat
  open strings; Stability image negative_prompt/style_preset strings, strength/cfg_scale
  numbers; upscale negative_prompt/style_preset strings, creativity number. All optional/open
  keys; exact known-string suggestions never become closed validation.
- **RS02:** Replicate image queued replicate-images/provider replicate/base
  https://api.replicate.com. Official owner/name → /v1/models/<id>/predictions; other IDs
  → /v1/predictions, unchanged deferred version. Token getURL status/result, POST cancelURL.
  Runway video queued runway-video/provider runway/base https://api.dev.runwayml.com/v1.
  video → /video_to_video, otherwise either frame → /image_to_video, otherwise /text_to_video;
  status/result /tasks/<taskID>, DELETE cancel; X-Runway-Version 2024-11-06.
  Stability image inline stability-images/provider stability/base https://api.stability.ai.
  sd3-prefixed IDs → /v2beta/stable-image/generate/sd3, unchanged ID; others retain suffix.
  upscale() queued stability-upscale, fixed creative, /v2beta/stable-image/upscale/creative;
  status/result /v2beta/results/<id>, no declared cancel. Default accept application/json.
- **RS03:** Named Config reads ignore extras; generation/providerOptions/reserved descriptor
  controls not forwarded. Nullish base override; empty base survives construction without
  LLM guard. Replicate/Runway auth/HTTP at selection; Stability deployment at configure,
  shared selectors. Protocol headers < same-key Config headers < model HTTP < request HTTP.
  Conflict cards are source projections, not executed HTTP. Replicate Prefer is caller input.
- **RS04:** Explicit auth wins; lazy option failure fallback respectively
  REPLICATE_API_TOKEN/RUNWAYML_API_SECRET/STABILITY_API_KEY, bearer. Empty/undefined option
  can fall back. Construction does not load credentials.
- **RS05:** Request types, model-dependent validation/body conversion, submit/poll/resume/
  cancel, downloads and retention have finite downstream dispositions, not runtime acceptance.
  No native Core LLM adapter/mapping/plugin located; generic loading does not establish
  invocation of media-only factories. No import-unavailability claim.
- **RS06:** Independent public QA/source review, EVERY diff hunk/seven-file proofs.
  Bounded one-output reads, navigation hints only; first actual failure STOP affected
  attempt, shared setup affects all. Preserve11guards/193parents43/58/92,M030/65,
  matrix968/1/969,prior34/43profiles; target37 only after gates. K only/full r01/M0.32 open.
  No imports/effects/env/credentials/recordings/network/models/apps/tests.

Internal witnesses: provider modules, replicate-images/runway-video/stability-images,
media-model/route-media/auth-options, pinned README media sections/Core registries.
No mandatory runtime gap for the bounded K configuration components.

## Addendum v1.1 — analyst correction

RS01–06 unchanged. Preserve unsuccessful attempt1 and factual source/public results1.
Source evidence1 is reused; acceptance/finalization attempt2. Explicitly bind finalizer
to this task’s private qualification directory and current task/proposal identities before
apply. Repeat affected provenance/preimage/integration/review, no new runtime or framework.
