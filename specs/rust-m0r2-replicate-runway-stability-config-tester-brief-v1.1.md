# Replicate / Runway / Stability — public tester brief v1.1

Independent `M0.32.r01.provider-{replicate,runway,stability}.config-coverage`, each
current acceptance attempt2/14; source evidence1. RS01–06 separately. Plan first, await READY. Public documentary read/hash
only; exact operation allowlist/spans. One bounded output per call; navigation ranges
are hints. Actual truncation/read failure/defect STOP. No scripts/imports/API/environment/
credentials/network execution. Raw source/full plans/catalog/type inventories hash-only.

- **RS01:** All Configs apiKey/auth/baseURL/headers/http; configure() defaults `{}`.
  No Settings/LLM model facade. Exact public credential alternatives and accepted HTTP
  schema pointers required. Optional request options, all with open string keys:
  Replicate arbitrary unknown values; Runway contentModeration.publicFigureThreshold:string
  (auto/low suggestions), outputFormat:string (mp4/prores/png_sequence suggestions);
  Stability image negative_prompt/style_preset:string, strength/cfg_scale:number;
  upscale negative_prompt/style_preset:string, creativity:number. Exact declaration-bound
  style suggestions remain open strings, not new closed validation.
- **RS02:** Expected descriptor cards:

  | Profile/input | Expected route/base/path |
  | --- | --- |
  | Replicate image owner/name | queued replicate-images; https://api.replicate.com; /v1/models/owner/name/predictions |
  | Replicate owner/name:version | same route/base; /v1/predictions; full deferred version unchanged |
  | Runway no video/frames | queued runway-video; https://api.dev.runwayml.com/v1; /text_to_video |
  | Runway either frame, no video | /image_to_video |
  | Runway video, even with frames | /video_to_video |
  | Stability image sd3.5-fixture | inline stability-images; https://api.stability.ai; /v2beta/stable-image/generate/sd3; ID unchanged |
  | Stability image core | /v2beta/stable-image/generate/core |
  | Stability upscale() | queued stability-upscale; fixed creative; /v2beta/stable-image/upscale/creative |

  Providers replicate/runway/stability. No default ID for ID-taking selectors.
  Tokens: Replicate `{id,getURL,cancelURL:string}`, Runway `{taskID:string}`, Stability
  `{id:string}`. Replicate status/result getURL, POST cancelURL; Runway status/result
  /tasks/<taskID>, DELETE cancel; Stability /v2beta/results/<id>, no declared cancel.
  Deferred paths, not lifecycle results.
- **RS03:** Nullish base overrides; empty base survives construction, no LLM guard/request
  success claim. Config generation/providerOptions/provider/id/endpoint extras ignored.
  Runway default X-Runway-Version2024-11-06; Stability accept application/json. Same-key
  Config header overrides, then model HTTP, then request HTTP. Replicate Prefer:wait=60
  caller input, not default. Replicate/Runway normalize HTTP at selection; Stability at
  configure. Request options and validation downstream, not Config defaults.
- **RS04:** Explicit auth wins; lazy option→REPLICATE_API_TOKEN/RUNWAYML_API_SECRET/
  STABILITY_API_KEY failure fallback, bearer. Empty/undefined option can fall back;
  no credential load observed.
- **RS05/06:** No Core LLM adapter established for media-only factories; generic import
  proves neither invocation nor unavailability. Scoped downstream boundary dispositions
  required, no runtime acceptance. Inspect EVERY diff hunk/seven-file preservation proofs.
  Preserve history/11guards/counts43/58/92,M030/65,matrix968/1/969,prior34profiles;
  target37/43 only after independent QA/review. K only, N unobserved; r01/M0.32 open.

## Addendum v1.1 — current acceptance lineage

RS01–06 and source payloads unchanged. Failed attempt1 was not accepted; its factual
public results remain. Current acceptance2 reuses immutable source evidence1. Verify
current lineage, allowed projection identities/hashes and preserved counts/history;
no full source-body/runtime revalidation solely for acceptance2. Follow operation2
allowlist. Internal helpers are outside public tester scope.
